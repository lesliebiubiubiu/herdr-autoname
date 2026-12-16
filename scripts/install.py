#!/usr/bin/env python3
"""Installer / uninstaller for herdr-autoname and the agents-cards Herdr mod."""

from __future__ import annotations

import argparse
import copy
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LABEL = "dev.herdr.autoname"
MOD_NAME = "agents-cards"
DEFAULT_LAYOUT = "agents-cards"
DEFAULT_SIDEBAR_WIDTH = 288
ROOT_DIVIDER = {
    "width": 1,
    "color": "#00000000",
    "hover": "accent",
    "active": "accent",
}


def run_cmd(cmd: list[str], dry_run: bool = False) -> int:
    if dry_run:
        print(f"[dry-run] run: {' '.join(cmd)}")
        return 0
    proc = subprocess.run(cmd, check=False)
    return proc.returncode


def find_node(node: Any, node_id: str) -> dict[str, Any] | None:
    if isinstance(node, dict):
        if node.get("id") == node_id:
            return node
        for child in node.get("children") or []:
            found = find_node(child, node_id)
            if found is not None:
                return found
    return None


def patch_layout(layout: dict[str, Any], sidebar_width: int, layout_title: str | None = None) -> dict[str, Any]:
    out = copy.deepcopy(layout)
    if "divider" not in out:
        out["divider"] = copy.deepcopy(ROOT_DIVIDER)
    sidebar = find_node(out, "sidebar")
    if sidebar is None:
        raise ValueError("Layout is missing a 'sidebar' node")
    if isinstance(sidebar.get("size"), dict) and "px" in sidebar["size"]:
        sidebar["size"]["px"] = sidebar_width
    else:
        sidebar["size"] = {"px": sidebar_width}
    agents_block = find_node(sidebar, "agents")
    if agents_block is None:
        raise ValueError("Layout is missing an 'agents' node inside 'sidebar'")
    agents_block["content"] = {"mod": MOD_NAME}
    if layout_title:
        out["title"] = layout_title
    return out


def build_launchd_path(bin_dir: Path) -> str:
    entries: list[str] = []
    candidates: list[Path] = [bin_dir, Path.home() / ".local" / "bin"]
    for tool in ("hc", "herdr-app"):
        found = shutil.which(tool)
        if found:
            candidates.append(Path(found).resolve().parent)
            candidates.append(Path(found).parent)
    candidates.extend(Path(p) for p in ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"))
    for p in candidates:
        s = str(p)
        if s and s not in entries:
            entries.append(s)
    return ":".join(entries)


def bootout_service(service: str, timeout_s: float = 5.0) -> None:
    subprocess.run(
        ["launchctl", "bootout", service],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        chk = subprocess.run(
            ["launchctl", "print", service],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if chk.returncode != 0:
            return
        time.sleep(0.1)


def install_daemon(
    bin_dir: Path,
    state_dir: Path,
    label: str,
    setup_launchd: bool,
    dry_run: bool,
) -> None:
    src = REPO_ROOT / "bin" / "herdr-autoname"
    dst = bin_dir / "herdr-autoname"
    if dry_run:
        print(f"[dry-run] install {src} -> {dst}")
    else:
        bin_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        dst.chmod(0o755)
        print(f"Installed daemon binary: {dst}")

    if not setup_launchd:
        return
    if platform.system() != "Darwin":
        print("Skipping launchd setup (macOS only). Run `herdr-autoname` via your init system.")
        return

    home = Path.home()
    plist_dir = home / "Library" / "LaunchAgents"
    plist_path = plist_dir / f"{label}.plist"
    log_path = state_dir / "launchd.log"
    tmpl = (REPO_ROOT / "launchd" / "herdr-autoname.plist.tmpl").read_text(encoding="utf-8")
    rendered = (
        tmpl.replace("__LABEL__", label)
        .replace("__BIN__", str(dst))
        .replace("__HOME__", str(home))
        .replace("__PATH__", build_launchd_path(bin_dir))
        .replace("__LOG__", str(log_path))
    )
    if dry_run:
        print(f"[dry-run] write {plist_path}")
    else:
        state_dir.mkdir(parents=True, exist_ok=True)
        plist_dir.mkdir(parents=True, exist_ok=True)
        plist_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote LaunchAgent: {plist_path}")

    uid = os.getuid()
    domain = f"gui/{uid}"
    service = f"{domain}/{label}"
    if dry_run:
        print(f"[dry-run] reload launchd service {service}")
    else:
        # Unload and wait for async teardown before bootstrapping
        bootout_service(service)
        rc = run_cmd(["launchctl", "bootstrap", domain, str(plist_path)], dry_run=False)
        if rc != 0:
            # Fallback to kickstart if already registered
            rc = run_cmd(["launchctl", "kickstart", "-k", service], dry_run=False)
        if rc == 0:
            print(f"Started LaunchAgent: {service}")
        else:
            print(f"Warning: could not start {service} automatically; run `launchctl load -w {plist_path}`.", file=sys.stderr)


def install_mod(herdr_home: Path, dry_run: bool) -> None:
    src = REPO_ROOT / "mods" / MOD_NAME
    dst = herdr_home / "mods" / MOD_NAME
    if dry_run:
        print(f"[dry-run] copy {src} -> {dst}")
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("gpui-kit.d.ts", ".DS_Store"))
        print(f"Installed Herdr mod: {dst}")

    herdr_app = shutil.which("herdr-app")
    if herdr_app:
        rc = run_cmd([herdr_app, "check", str(dst)], dry_run=dry_run)
        if rc != 0 and not dry_run:
            raise RuntimeError(f"herdr-app check failed for {dst}")


def install_layout(herdr_home: Path, layout_name: str, sidebar_width: int, dry_run: bool) -> None:
    if layout_name in ("main", "terminals", "win98"):
        raise ValueError(f"Refusing to modify Herdr shipped layout {layout_name!r}; pass a custom --layout name.")

    layouts_dir = herdr_home / "layouts"
    target_path = layouts_dir / f"{layout_name}.json"
    shipped_main = layouts_dir / "main.json"

    if target_path.exists():
        base = json.loads(target_path.read_text(encoding="utf-8"))
        updated = patch_layout(base, sidebar_width=sidebar_width)
        action = "Updated existing layout"
    else:
        if not shipped_main.exists():
            raise FileNotFoundError(
                f"Cannot clone Herdr layout: {shipped_main} not found. Launch Herdr.app once first."
            )
        base = json.loads(shipped_main.read_text(encoding="utf-8"))
        base["cloned_from"] = {"name": "main", "version": "agents-cards"}
        updated = patch_layout(base, sidebar_width=sidebar_width, layout_title="Herdr · Agents Cards")
        action = "Created layout from main.json"

    if dry_run:
        print(f"[dry-run] {action}: {target_path} (sidebar={sidebar_width}px, agents mod={MOD_NAME})")
        return

    layouts_dir.mkdir(parents=True, exist_ok=True)
    if target_path.exists():
        backup = target_path.with_suffix(".json.bak")
        shutil.copy2(target_path, backup)
    target_path.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{action}: {target_path}")
    print(f"Switch to {layout_name!r} in Herdr's Command Palette (Cmd+P -> Layout) to activate it.")


def uninstall_all(bin_dir: Path, herdr_home: Path, label: str, layout_name: str, dry_run: bool) -> None:
    if platform.system() == "Darwin":
        plist_path = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
        service = f"gui/{os.getuid()}/{label}"
        if dry_run:
            print(f"[dry-run] bootout {service} and remove {plist_path}")
        else:
            bootout_service(service)
            if plist_path.exists():
                plist_path.unlink()
                print(f"Removed LaunchAgent: {plist_path}")

    bin_path = bin_dir / "herdr-autoname"
    if bin_path.exists():
        if dry_run:
            print(f"[dry-run] remove {bin_path}")
        else:
            bin_path.unlink()
            print(f"Removed binary: {bin_path}")

    mod_path = herdr_home / "mods" / MOD_NAME
    if mod_path.exists():
        if dry_run:
            print(f"[dry-run] remove {mod_path}")
        else:
            shutil.rmtree(mod_path)
            print(f"Removed mod: {mod_path}")

    if layout_name == DEFAULT_LAYOUT:
        layout_path = herdr_home / "layouts" / f"{layout_name}.json"
        if layout_path.exists():
            if dry_run:
                print(f"[dry-run] remove {layout_path}")
            else:
                layout_path.unlink()
                print(f"Removed layout: {layout_path}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install or uninstall herdr-autoname and the agents-cards Herdr sidebar mod."
    )
    parser.add_argument("--daemon", action="store_true", help="Install bin/herdr-autoname (and macOS LaunchAgent).")
    parser.add_argument("--mod", action="store_true", help="Install the mods/agents-cards Herdr sidebar mod.")
    parser.add_argument(
        "--layout",
        nargs="?",
        const=DEFAULT_LAYOUT,
        default=None,
        help=f"Create or patch a Herdr layout to use {MOD_NAME} (default name when passed: {DEFAULT_LAYOUT}).",
    )
    parser.add_argument("--no-launchd", action="store_true", help="Skip macOS LaunchAgent setup when installing the daemon.")
    parser.add_argument("--label", default=DEFAULT_LABEL, help=f"macOS LaunchAgent label (default: {DEFAULT_LABEL}).")
    parser.add_argument("--sidebar-width", type=int, default=DEFAULT_SIDEBAR_WIDTH, help=f"Sidebar width in px (default: {DEFAULT_SIDEBAR_WIDTH}).")
    parser.add_argument("--bin-dir", type=Path, default=Path.home() / ".local" / "bin", help="Install directory for herdr-autoname.")
    parser.add_argument("--state-dir", type=Path, default=Path.home() / ".local" / "state" / "herdr-autoname", help="State/log directory.")
    parser.add_argument(
        "--herdr-home",
        type=Path,
        default=Path(os.environ.get("HERDR_APP_HOME", str(Path.home() / ".config" / "herdr-app"))),
        help="Herdr app config directory (default: ~/.config/herdr-app).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview actions without changing files.")
    parser.add_argument("--uninstall", action="store_true", help="Remove installed daemon, LaunchAgent, mod, and default layout.")
    args = parser.parse_args()

    if args.uninstall:
        uninstall_all(
            bin_dir=args.bin_dir,
            herdr_home=args.herdr_home,
            label=args.label,
            layout_name=args.layout or DEFAULT_LAYOUT,
            dry_run=args.dry_run,
        )
        return 0

    explicit = args.daemon or args.mod or (args.layout is not None)
    want_daemon = args.daemon or not explicit
    want_mod = args.mod or not explicit
    layout_name = args.layout if args.layout is not None else (DEFAULT_LAYOUT if not explicit else None)

    if want_daemon:
        install_daemon(
            bin_dir=args.bin_dir,
            state_dir=args.state_dir,
            label=args.label,
            setup_launchd=not args.no_launchd,
            dry_run=args.dry_run,
        )
    if want_mod:
        install_mod(herdr_home=args.herdr_home, dry_run=args.dry_run)
    if layout_name is not None:
        install_layout(
            herdr_home=args.herdr_home,
            layout_name=layout_name,
            sidebar_width=args.sidebar_width,
            dry_run=args.dry_run,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
