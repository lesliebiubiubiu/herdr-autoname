import importlib.machinery
import importlib.util
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "bin" / "herdr-autoname"


def load_module():
    loader = importlib.machinery.SourceFileLoader("herdr_autoname", str(SCRIPT_PATH))
    spec = importlib.util.spec_from_loader("herdr_autoname", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class HerdrAutonameTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = load_module()

    def test_antigravity_working_title(self) -> None:
        name, src, tid = self.mod.derive_task_name(
            {
                "address": "t1a",
                "turn": 1,
                "foreground": {"name": "agy", "cwd": "/tmp/my-app"},
                "status": {
                    "app": "antigravity",
                    "state": "working",
                    "msg": "Herdr Autoname Sidebar Layout Refactor",
                },
                "title": "",
            },
            folder="/tmp/my-app",
        )
        self.assertEqual(src, "status.msg")
        self.assertEqual(name, "Herdr Autoname Sidebar Layout Refactor")
        self.assertIsNone(tid)

    def test_antigravity_ignores_non_working_states(self) -> None:
        for state in ("idle", "done", "blocked", "error", ""):
            with self.subTest(state=state):
                name, _, _ = self.mod.derive_task_name(
                    {
                        "address": "t1b",
                        "turn": 2,
                        "foreground": {"name": "agy", "cwd": "/tmp/my-app"},
                        "status": {"app": "antigravity", "state": state, "msg": "Fix Auth Flow"},
                        "title": "",
                    },
                    folder="/tmp/my-app",
                )
                self.assertIsNone(name)

    def test_antigravity_filters_ephemeral_and_reply_headings(self) -> None:
        noisy_messages = (
            "### 一句话总览",
            "一句话总览",
            "一、怎么讨论（方式与纪律）",
            "1. Yes, run command",
            "Plan",
            "Summary",
            "Next Steps",
            "下一步是什么",
            "还有什么需要决定",
            "怎么看？",
            "开发准备工作已全部完成",
            "全部绿灯收官",
            "已清理干净",
            "Approve Bash: launchctl list",
        )
        for msg in noisy_messages:
            with self.subTest(msg=msg):
                name, _, _ = self.mod.derive_task_name(
                    {
                        "address": "t1c",
                        "turn": 2,
                        "foreground": {"name": "agy", "cwd": "/tmp/my-app"},
                        "status": {"app": "antigravity", "state": "working", "msg": msg},
                        "title": "",
                    },
                    folder="/tmp/my-app",
                )
                self.assertIsNone(name)

    def test_antigravity_waits_for_native_title_without_screen_fallback(self) -> None:
        called = False
        orig_screen = self.mod.extract_prompt_from_screen

        def fake_screen(*_args, **_kwargs):
            nonlocal called
            called = True
            return "Should Not Run"

        self.mod.extract_prompt_from_screen = fake_screen
        try:
            name, _, _ = self.mod.derive_task_name(
                {
                    "address": "t1d",
                    "turn": 1,
                    "foreground": {"name": "agy", "cwd": "/tmp/my-app"},
                    "status": {"app": "antigravity", "state": "working", "msg": ""},
                    "title": "",
                },
                folder="/tmp/my-app",
            )
            self.assertIsNone(name)
            self.assertFalse(called)
        finally:
            self.mod.extract_prompt_from_screen = orig_screen

    def test_derive_space_folder_name(self) -> None:
        self.assertEqual(self.mod.derive_space_folder_name("/tmp/workspace/my-repo"), "my-repo")
        self.assertEqual(self.mod.derive_space_folder_name("", "/tmp/workspace/api"), "api")
        self.assertIsNone(self.mod.derive_space_folder_name("/"))
        self.assertIsNone(self.mod.derive_space_folder_name(str(Path.home())))
        self.assertIsNone(self.mod.derive_space_folder_name("", str(Path.home())))

    def test_codex_db_wal_without_shm_and_no_thread_stealing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_file = tmp_path / "state_5.sqlite"
            conn = sqlite3.connect(db_file)
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute(
                "CREATE TABLE threads ("
                "id TEXT, name TEXT, title TEXT, cwd TEXT, archived INT, "
                "source TEXT, created_at_ms INT, updated_at_ms INT)"
            )
            now_ms = int(time.time() * 1000)
            conn.execute(
                "INSERT INTO threads VALUES (?, ?, ?, ?, 0, 'cli', ?, ?)",
                ("tid-1", "Implement OAuth Refresh", "raw prompt", "/tmp/my-repo", now_ms - 1000, now_ms),
            )
            conn.commit()
            conn.close()

            # Simulate cleanly closed WAL database with no -shm/-wal files on disk
            for ext in ("-shm", "-wal"):
                side = Path(str(db_file) + ext)
                if side.exists():
                    side.unlink()

            orig_codex_dir = self.mod.CODEX_DIR
            self.mod.CODEX_DIR = tmp_path
            try:
                term = {
                    "address": "t_other",
                    "turn": 1,
                    "created_ms": now_ms - 2000,
                    "status_ms": now_ms,
                    "foreground": {"name": "codex", "argv": ["codex"], "cwd": "/tmp/my-repo"},
                    "status": {"app": "codex", "state": "working"},
                    "title": "",
                }
                # Already claimed by another live tab -> must not steal
                cand, tid = self.mod.derive_codex_thread_name(
                    term, "/tmp/my-repo", 48, claimed_threads={"tid-1"}
                )
                self.assertIsNone(cand)
                self.assertIsNone(tid)

                # Owner keeps its preferred thread
                cand, tid = self.mod.derive_codex_thread_name(
                    term, "/tmp/my-repo", 48, claimed_threads={"tid-1"}, preferred_thread_id="tid-1"
                )
                self.assertEqual(cand, "Implement OAuth Refresh")
                self.assertEqual(tid, "tid-1")

                # New non-resume terminal must not grab stale non-fresh thread far from status_ms
                conn = sqlite3.connect(db_file)
                conn.execute(
                    "UPDATE threads SET created_at_ms = ?, updated_at_ms = ? WHERE id = 'tid-1'",
                    (now_ms - 300_000, now_ms + 58_000),
                )
                conn.commit()
                conn.close()
                stale_term = {
                    "address": "t_new",
                    "turn": 1,
                    "created_ms": now_ms + 60_000,
                    "status_ms": now_ms + 120_000,
                    "foreground": {"name": "codex", "argv": ["codex"], "cwd": "/tmp/my-repo"},
                    "status": {"app": "codex", "state": "working"},
                    "title": "",
                }
                cand, tid = self.mod.derive_codex_thread_name(
                    stale_term, "/tmp/my-repo", 48, claimed_threads=set()
                )
                self.assertIsNone(cand)
                self.assertIsNone(tid)
            finally:
                self.mod.CODEX_DIR = orig_codex_dir

    def test_sync_all_preserves_spaces_fills_unnamed_and_debounces_overwrites(self) -> None:
        renames: list[tuple[str, str, str]] = []
        fake_layout = {
            "spaces": [
                {
                    "id": "sp_proj",
                    "name": "my-app",
                    "folder": "/tmp/workspace/my-app",
                    "machine": None,
                    "tabs": [{"id": "tb_1", "name": "1", "terminals": [{"terminal": "t1", "app": "antigravity"}]}],
                },
                {
                    "id": "sp_tilde",
                    "name": "~",
                    "folder": "/tmp/workspace/backend",
                    "machine": None,
                    "tabs": [{"id": "tb_2", "name": "1", "terminals": [{"terminal": "t2", "app": "antigravity"}]}],
                },
            ]
        }
        fake_terms = {
            "t1": {
                "address": "t1",
                "turn": 1,
                "foreground": {"name": "agy", "cwd": "/tmp/workspace/my-app"},
                "status": {"app": "antigravity", "state": "working", "msg": "Fix Auth Flow"},
                "title": "",
            },
            "t2": {
                "address": "t2",
                "turn": 1,
                "foreground": {"name": "agy", "cwd": "/tmp/workspace/backend"},
                "status": {"app": "antigravity", "state": "working", "msg": "Refactor Queue Worker"},
                "title": "",
            },
        }

        orig_run_json = self.mod.run_json
        orig_rename = self.mod.herdr_rename
        orig_save = self.mod.save_state
        try:
            def fake_run_json(cmd, timeout=8.0):
                if cmd[:2] == ["herdr-app", "ls"]:
                    return fake_layout
                if cmd[:2] == ["hc", "get"]:
                    return fake_terms.get(cmd[2])
                return None

            def fake_rename(kind, target_id, name, dry_run=False):
                renames.append((kind, target_id, name))
                if kind == "space":
                    for s in fake_layout["spaces"]:
                        if s["id"] == target_id:
                            s["name"] = name
                else:
                    for s in fake_layout["spaces"]:
                        for t in s["tabs"]:
                            if t["id"] == target_id:
                                t["name"] = name
                return True

            self.mod.run_json = fake_run_json
            self.mod.herdr_rename = fake_rename
            self.mod.save_state = lambda _st: None

            state = {"tabs": {}, "spaces": {}}
            pending: dict[str, tuple[str, float]] = {}
            self.mod.sync_all(state, target="tab", pending_renames=pending)

            self.assertNotIn(("space", "sp_proj", "Fix Auth Flow"), renames)
            self.assertIn(("tab", "tb_1", "Fix Auth Flow"), renames)
            self.assertIn(("space", "sp_tilde", "backend"), renames)
            self.assertIn(("tab", "tb_2", "Refactor Queue Worker"), renames)

            # First rank-5 change should debounce instead of immediately overwriting
            renames.clear()
            fake_terms["t1"]["status"]["msg"] = "Add Webhook Retries"
            changes, pend = self.mod.sync_all(state, target="tab", pending_renames=pending)
            self.assertEqual(changes, 0)
            self.assertGreaterEqual(pend, 1)
            self.assertEqual(renames, [])

            # After stability threshold elapses, overwrite applies
            pending["tb_1"] = ("Add Webhook Retries", time.monotonic() - 4.0)
            changes, _ = self.mod.sync_all(state, target="tab", pending_renames=pending)
            self.assertEqual(changes, 1)
            self.assertIn(("tab", "tb_1", "Add Webhook Retries"), renames)
        finally:
            self.mod.run_json = orig_run_json
            self.mod.herdr_rename = orig_rename
            self.mod.save_state = orig_save


if __name__ == "__main__":
    unittest.main()
