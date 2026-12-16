# Herdr Autoname — Agents Cards

The companion two-line Agents sidebar mod for `herdr-autoname` (and usable standalone in Herdr). Paired with the zero-dependency tab auto-naming daemon—which keeps coding-agent tabs named after their live tasks while preserving Space names—this mod replaces the single-line agents list with scannable two-line task cards, always-visible `hc` terminal addresses, and a compact icon rail when collapsed.

![Herdr Autoname — Agents Cards](preview.png)

## What you see

The mod fills the agents section inside a sidebar column (`288px` wide by default; expanded whenever width is at least `160px`, collapsed into a narrow icon rail below `160px`). All colors follow the active theme.

### Expanded sidebar (`>= 160px`)

- **Heading (`30px` high, `8px` horizontal margin, `6px` top margin, `8px` horizontal padding):** `11.5px` medium dim label `Agents` followed by the total agent count (dim at 80% opacity). In Grouped-by-space mode, when any agent needs attention, it also shows `<N> needs you` (or `need you`) in the blocked color. On the right sits a `26×26` `7px`-rounded sort button (`15×15` clock icon for Priority, layers icon for Grouped by space).
- **Empty state:** when no agents are live, `12px` text (`18px` line height) in dim text padded `16px` horizontally: `Agents show up here once they report their status.`
- **Section headers (`26px` high, `4px` top margin, `8px` horizontal padding, `7px` gap, `7px` corner radius):** `11.5px` medium labels for `Pinned` (dim), `Needs you` (blocked color), `Done` (done color), `Working` (working color), `Idle` (muted), or each space name in Grouped mode. Shows the member count in Priority mode or when folded, and a `13×13` chevron (`down` / `right`) when folded or on `Idle`.
- **Two-line agent cards (Priority mode and any pinned agent):** `5px` vertical padding, `8px` horizontal padding, `8px` gap, `7px` corner radius, with theme selected and hover backgrounds.
  - Left: `15×15` program icon.
  - Line 1 (`17px` line height, `6px` gap): truncated `12.5px` title (muted when idle and unfocused, else foreground) + right-aligned status mark.
  - Line 2 (`14px` line height, `4px` gap, `10.5px` dim text): `<space> · <hc-address> · <duration>` (omitting `<space>` when blank or identical to the title), followed on the right by the hover pin button (`12×12` pin / unpin icon) and, when helpers exist, a `16px`-tall fold pill (`11×11` chevron icon, plus helper count when folded, tinted by the highest-urgency helper status).
- **Single-line rows (unpinned agents in Grouped-by-space mode):** `30px` high, `8px` horizontal padding, `7px` gap, `7px` corner radius: `15×15` program icon, truncated title, `10px` dim `hc` address, optional helper fold button, `11.5px` dim duration (replaced by the `12×12` pin button on hover), and status mark.
- **Sub-agent rows:** `26px` high, `28px` left padding, `8px` right padding, `7px` corner radius: `9×17` tree connectors (`└`, `├`, `│`) drawn with `1.5px` input-border lines, `14×14` program icon, muted label (foreground when active, else muted), `10px` dim `hc` address, and status mark.

### Collapsed rail (`< 160px`)

- Hides the heading, empty state, and section headers.
- Centers `36×26` `6px`-rounded cells (`1px` horizontal padding, `3px` gap) containing the `15×15` program icon (or 1-based index fallback) and compact status mark.
- Bottom footer (`28px` high): centered `»` button (dim, foreground on hover) to expand the sidebar.

## How it behaves

- **Statuses and marks:**
  - `blocked`: `18px`-tall `5px`-rounded pill with blocked-color text (`10.5px` semibold) on a 15%-opacity blocked-color background—`Needs you` when full (pinned or Grouped mode) and `!` when compact (unpinned Priority or rail).
  - `working`: `12×12` spinner in the working color rotating every `900ms`.
  - `done`: `7×7` solid circle in the done color.
  - `idle`: `7×7` circle with a `1.5px` border in the idle/dim color.
- **Priority sorting & duration:** unpinned Priority rows sort by combined parent-and-helper urgency (`blocked`, `done`, `working`, `idle`), then most recent status change (persisted locally, refreshed every `30s` while the window is visible; stale entries pruned after 30 days), then arrival order. Duration formats as `<1m`, `<n>m`, `<n>h`, or `<n>d`.
- **Clicks, hovers, and pinning:**
  - Clicking a main row or rail cell focuses that agent's pane. Clicking a sub-agent row focuses its pane if listed as an agent, or peeks its terminal otherwise.
  - Hovering a row reveals the pin button; clicking it pins or unpins the terminal with optimistic `4s` pending feedback and serialized per-row writes. Pending pins are restored automatically on live terminals.
  - Clicking the sort button opens the sort menu popup, switching between Priority and Grouped by space.
- **Folding & rail toggle:**
  - Helper visibility per parent persists locally (defaulting to the layout's helper-fold option), except a `blocked` helper always forces its group open.
  - The `Idle` section's open/closed state persists locally; other section folds live in memory for the current session.
  - Clicking `»` in rail mode expands the sidebar back to its remembered width (or `288px`) and hides the left sheet margin.
- **Title deduplication & `hc` addresses:** chooses between meaningful live terminal titles and explicit tab names without repeating identical space and tab names. Local terminals render short IDs (`t1a2`); remote terminals render `host/id` (`devbox/t3c9`).

## Built from

- **Mod files (`mods/agents-cards/`):**
  - `mod.json`: `{ "place": "none" }` (placed explicitly by a layout's `agents` block).
  - `main.js`: `AgentsCards` view (`sidebar` width tracking, `toggleSidebar()`, heading, sort button, scroll list, rail expand footer).
  - `agents.js`: `AgentList` (`labelsFor()`, `mark()`, `row()`, `subRow()`, `rows()`, `writePin()`, `restorePins()`, `track()`).
- **Herdr APIs used (`"herdr"`):** `agents`, `terminals`, `panes`, `focused`, `spaces`, `hc`, `run`, `checking`, `layout`, `layoutOptions`, `openOverlay`, `setShared`, `shared`, `setAgentOrder`, `theme`, `window`.
- **Commands & state keys:** `pane.focus`, `terminal.peek`, `terminal.pin`, `layout.resize`, `layout.show`, `layout.hide`; `hc(["label", address, "herdr.pinned=..."])`; `openOverlay({ mod: "agents", kind: "popup", width: 200, height: 140, props: { sortMenu: true } })`; `shared("agents.sort")`; `localStorage` keys `helpers.folded`, `idle.open`, `agents.changed`, and `agents.pendingPins`.
- **Shipped assets referenced:** `mods/workspace-chrome/` SVGs (`clock.svg`, `layers.svg`, `spinner.svg`, `pin.svg`, `pin-off.svg`, `chevron-right.svg`, `chevron-down.svg`) and the shipped `agents` mod's `sortMenu` popup overlay.
- **Layout integration:** clone `layouts/main.json`, set `sidebar.size.px` to `288` (with a root `divider` for drag-resizing), and set the `agents` block's `content` to `{ "mod": "agents-cards" }`.
- **External commands & companion daemon disclosure:**
  - `mods/agents-cards/` itself runs pure GPUI JavaScript and only invokes `hc label <address> herdr.pinned=...` when you click a row's pin button.
  - This repository also includes an **optional** companion auto-naming daemon (`bin/herdr-autoname`) that runs `hc` and `herdr-app` CLI commands and reads local `~/.codex/state_*.sqlite` files **read-only** to populate unnamed tab titles. You can install `mods/agents-cards/` alone without the daemon (`scripts/install.py --mod --layout agents-cards`).

## Watch out

- **Never edit shipped files:** Herdr overwrites `layouts/main.json` and shipped mods (`sheet-side`, `agents`, etc.) on startup. Always copy `mods/agents-cards/` as a standalone mod and clone `main.json` into a custom layout.
- **Sidebar width & rail thresholds:** `288px` is recommended so two-line cards and `space · hc-id · duration` metadata fit cleanly; widths `< 160px` switch to rail mode (`76px` on macOS for traffic lights, `44px` elsewhere).
- **Shipped dependency:** the sort button delegates its popup to the shipped `agents` mod (`openOverlay({ mod: "agents", ... })`) and icons load from `mods/workspace-chrome/`.
- **Tab naming:** `mods/agents-cards/` displays tab/terminal titles as reported by Herdr; if your tabs are still named `1`, `2`, `3`, pair it with the optional `bin/herdr-autoname` daemon or name tabs manually.

## Done when

- `herdr-app check mods/agents-cards` exits `0` with no errors.
- Expanded `288px` sidebar renders Priority two-line cards with `space · hc-address · duration`, `Needs you` / `!` / spinner / green dot marks, indented sub-agent rows, and hover pin buttons.
- Resizing `sidebar` below `160px` switches cleanly to the `76px` (macOS) / `44px` (Linux/Windows) rail with `36×26` cells and the `»` expand button.
- Clicking the sort button toggles Priority vs Grouped-by-space views (`shared("agents.sort")`).
- `python3 -m unittest discover -s tests -v` passes all unit tests.
