# herdr-autoname

Zero-dependency tab auto-naming daemon and two-line Agents sidebar mod for the [Herdr](https://herdr.dev) desktop app.

Keep every coding-agent tab named after its live task—without clobbering your project Space names—and read full task titles plus `hc` terminal IDs cleanly in the sidebar.

![Agents Cards preview](preview.png)

> Looking for the Herdr community mod spec? See [RECIPE.md](RECIPE.md) for exact UI geometry, theme tokens, and behavior.

## Why this exists

When running multiple coding agents (Antigravity, Codex, Claude Code, Pi, etc.) across local and remote machines in Herdr:

- Newly opened tabs default to numeric names (`1`, `2`, `3`), making parallel tasks hard to tell apart.
- In Herdr's default single-line Priority view, `space · tab`, remote machine tags, fold chevrons, and timestamps compete for ~268 px—often truncating task titles to a single word or `·...`.
- Looking up a terminal's `hc` address (`t1pt`, `remote/t12r`) requires switching to a shell to run `hc ls`.

`herdr-autoname` solves these cleanly across two decoupled layers without modifying Herdr's read-only shipped files:

| Component | Path | What it does |
| :--- | :--- | :--- |
| **Auto-namer daemon** | `bin/herdr-autoname` | Watches `hc events --json` and renames unnamed tabs from native agent titles using pure local rules (zero LLM calls, zero third-party deps). |
| **Agents Cards mod** | `mods/agents-cards/` | Standalone Herdr sidebar mod that renders Priority/Pinned agents as compact two-line cards: full-width task title on line 1, `space · hc-id · duration` on line 2. |
| **Installer** | `scripts/install.py` | Installs the daemon (+ optional macOS LaunchAgent), copies and checks the mod, and clones or patches a custom Herdr layout with a resizable sidebar divider. |

## Features

### Auto-naming daemon (`bin/herdr-autoname`)

- **Preserves Space names (`--target tab` default)**: Never overwrites project spaces like `my-app` with task names; only fills truly unnamed spaces (`""`, `"~"`, `"untitled"`) with their folder basename.
- **Native title priority**:
  1. Agent `status.msg` while `state == "working"` (Antigravity conversation titles), filtering out reply previews, markdown headings, approval prompts, and short ephemeral questions.
  2. Codex AI-generated thread names from `~/.codex/state_*.sqlite` (WAL-safe read-only access with live-tab ownership tracking to prevent cross-terminal thread stealing).
  3. Terminal OSC title (`title`), explicit `hc run --name`, initial prompt in `argv`, and guarded screen fallback.
- **Flicker-free updates**: Debounces same-rank `status.msg` title changes on already-named tabs for 3 seconds so transient status/prompt flashes do not jitter tab names.
- **Respects manual renames**: Tracks auto-applied names in `~/.local/state/herdr-autoname/state.json` and stops touching any tab you rename manually.
- **Multi-machine safe**: Only renames local spaces/tabs by default so running one daemon per connected Mac never races across machines (opt in with `--include-remote`).

### Two-line Agents sidebar mod (`mods/agents-cards/`)

- **Priority & Pinned view**: Full-width task title + live status indicator on line 1; `space · hc-address · duration` (with sub-agent fold chevron and hover pin button) on line 2.
- **Always-visible `hc` terminal IDs**: Displays local IDs (`t1pt`) and remote addresses (`dev-box/t1pt`) directly in cards, Grouped-by-space rows, sub-agent rows (`reviewer  t1q6`), and tooltips—matching the exact address passed to `hc read`, `hc send`, and `hc get`.
- **Automatic deduplication**: Never repeats identical space and tab names.

## Prerequisites

- **Herdr desktop app** (`herdr-app` and `hc` on `PATH`)
- **Python 3.9+** (standard library only)
- **macOS** for automatic `launchd` background service setup (on Linux, run `bin/herdr-autoname` directly or via systemd)

## Quick Start

You can adopt `herdr-autoname` in two ways:

1. **Herdr mod only** (`mods/agents-cards/`): pure GPUI sidebar mod with no background daemon and no SQLite access (only runs `hc label` when you pin/unpin a row). Install via `herdr.dev/mods` or:

```bash
python3 scripts/install.py --mod --layout agents-cards
```

2. **Full kit with optional auto-naming daemon** (`bin/herdr-autoname` + `mods/agents-cards/`): adds the background daemon (runs `hc` / `herdr-app` and reads local `~/.codex/state_*.sqlite` read-only to infer Codex thread titles) and an optional macOS LaunchAgent.

Preview everything the installer will do first:

```bash
python3 scripts/install.py --dry-run
```

Install the daemon (with macOS LaunchAgent), the `agents-cards` mod, and a new `agents-cards` layout cloned from Herdr's `main.json`:

```bash
python3 scripts/install.py
```

Then switch to the **`agents-cards`** layout in Herdr's Command Palette (`Cmd+P` → `Layout`).

> [!TIP]
> Already using a custom Herdr layout? Patch it in place (a `.json.bak` backup is written automatically):
>
> ```bash
> python3 scripts/install.py --layout my-custom-layout
> ```

### Install only one component

```bash
# Daemon only (no UI mod or layout changes)
python3 scripts/install.py --daemon

# Sidebar mod + layout only (no daemon)
python3 scripts/install.py --mod --layout agents-cards

# Daemon without LaunchAgent (run manually)
python3 scripts/install.py --daemon --no-launchd
```

### Uninstall

```bash
python3 scripts/install.py --uninstall
```

## Daemon CLI Usage

```bash
# Preview planned renames once without modifying Herdr
herdr-autoname --dry-run --verbose

# Run a single sync pass
herdr-autoname --once

# Run continuously in the foreground (default)
herdr-autoname

# Adjust max display width (CJK=2, ASCII=1; default: 48)
herdr-autoname --max-cols 40

# Legacy mode: also rename unnamed single-tab spaces to the task name
herdr-autoname --target both
```

## Multi-Machine Setup

If you connect multiple Macs in Herdr, install `herdr-autoname` on **each** machine. Because each daemon skips remote spaces by default, every machine authoritatively names its own local tabs (and reads its own local `~/.codex/state_*.sqlite`), while `agents-cards` displays remote addresses like `dev-box/t1pt` seamlessly.

> [!NOTE]
> Herdr's shipped layouts (`main`, `terminals`, `win98`) and shipped mods (`sheet-side`, `agents`, etc.) are replaced on app startup. `scripts/install.py` never edits shipped files—it installs `mods/agents-cards/` as a standalone mod and writes only to custom layout files.

## Development & Verification

Run the unit test suite:

```bash
python3 -m unittest discover -s tests -v
```

Validate the Herdr mod against your installed Herdr app:

```bash
herdr-app check mods/agents-cards
```
