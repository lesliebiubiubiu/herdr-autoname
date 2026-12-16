import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_PATH = REPO_ROOT / "scripts" / "install.py"


def load_installer():
    spec = importlib.util.spec_from_file_location("herdr_autoname_install", INSTALL_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class InstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.inst = load_installer()

    def test_patch_layout_updates_agents_mod_sidebar_and_divider(self) -> None:
        sample = {
            "id": "root",
            "type": "row",
            "children": [
                {
                    "id": "sidebar",
                    "type": "column",
                    "size": {"px": 268},
                    "children": [
                        {
                            "id": "sidebar-lists",
                            "type": "column",
                            "children": [
                                {"id": "spaces", "type": "block", "content": {"mod": "sheet-side", "props": {"part": "spaces"}}},
                                {"id": "agents", "type": "block", "content": {"mod": "sheet-side", "props": {"part": "agents"}}},
                            ],
                        }
                    ],
                },
                {"id": "work", "type": "column", "children": []},
            ],
        }
        patched = self.inst.patch_layout(sample, sidebar_width=300, layout_title="Herdr · Agents Cards")
        self.assertEqual(patched["title"], "Herdr · Agents Cards")
        self.assertIn("divider", patched)
        sidebar = self.inst.find_node(patched, "sidebar")
        self.assertEqual(sidebar["size"]["px"], 300)
        agents = self.inst.find_node(patched, "agents")
        self.assertEqual(agents["content"], {"mod": "agents-cards"})
        # Spaces remains untouched
        spaces = self.inst.find_node(patched, "spaces")
        self.assertEqual(spaces["content"]["mod"], "sheet-side")

    def test_install_layout_refuses_shipped_layouts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for shipped in ("main", "terminals", "win98"):
                with self.assertRaises(ValueError):
                    self.inst.install_layout(Path(tmp), shipped, 288, dry_run=True)

    def test_install_layout_clones_main_without_touching_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            herdr_home = Path(tmp)
            layouts = herdr_home / "layouts"
            layouts.mkdir(parents=True)
            main_data = {
                "id": "root",
                "type": "row",
                "children": [
                    {
                        "id": "sidebar",
                        "type": "column",
                        "size": {"px": 268},
                        "children": [
                            {
                                "id": "agents",
                                "type": "block",
                                "content": {"mod": "sheet-side", "props": {"part": "agents"}},
                            }
                        ],
                    }
                ],
            }
            main_path = layouts / "main.json"
            main_path.write_text(json.dumps(main_data), encoding="utf-8")

            self.inst.install_layout(herdr_home, "agents-cards", 288, dry_run=False)
            out_path = layouts / "agents-cards.json"
            self.assertTrue(out_path.exists())
            out = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(out["cloned_from"]["name"], "main")
            self.assertEqual(self.inst.find_node(out, "agents")["content"], {"mod": "agents-cards"})
            # Original main.json untouched
            self.assertEqual(json.loads(main_path.read_text(encoding="utf-8")), main_data)

    def test_build_launchd_path_includes_custom_and_local_bin(self) -> None:
        custom = Path("/tmp/custom-bin-dir")
        parts = self.inst.build_launchd_path(custom).split(":")
        self.assertEqual(parts[0], str(custom))
        self.assertIn(str(Path.home() / ".local" / "bin"), parts)
        self.assertIn("/usr/bin", parts)
        self.assertEqual(len(parts), len(set(parts)))


if __name__ == "__main__":
    unittest.main()
