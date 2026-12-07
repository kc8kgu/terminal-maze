# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Important

Before modifying any file, show the user the exact change (what will be added, removed, or replaced) and wait for explicit confirmation. A general "go ahead" after a plan discussion is not sufficient — confirmation must come after the specific edits are stated.

## Project

A turn-based maze game for the terminal. All of the game is in `maze.py`: Python using the `blessed` library, and nothing else. `plan.md` is the original MVP design. It is partly out of date: it describes a yellow player and a single status line.

## Commands

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python maze.py            # start at level 1
.venv\Scripts\python maze.py --seed 42  # reproducible maze
.venv\Scripts\python maze.py --level 5  # start at level 5
```

Linux (bash). Use a venv: system Python on distros such as Arch is externally managed and blocks `pip install`.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python maze.py            # start at level 1
.venv/bin/python maze.py --seed 42  # reproducible maze
.venv/bin/python maze.py --level 5  # start at level 5
```

There is no test suite, linter or build step. The game needs a real interactive terminal, so launch it in a terminal tab, not in a shell whose output is captured.

**Testing without a terminal:** subclass `blessed.Terminal` with fixed `width`/`height` properties, create it with `stream=io.StringIO(), force_styling=True`, and wrap calls in `contextlib.redirect_stdout`. Drawing uses `print`, not the terminal's stream. Then call `Game` methods directly (`try_move`, `undo`, `restart`, `toggle_*`) and check its state.

## Architecture

**Two coordinate systems.** The maze has `cw × ch` cells, stored as a tile grid `tiles[ty][tx]` (True = open) of size `(2*ch+1) × (2*cw+1)`. Cell `(x, y)` is tile `(2x+1, 2y+1)`, and the tile between two adjacent cells is the passage. Convert with `cell_tile()` and `passage_tile()`. Tile columns have two widths on screen: wall columns (even `tx`) are 1 character and cell columns (odd `tx`) are `CELL_W` = 2, so vertical walls sit centred between cells. Use `tile_width(tx)` and `tile_col(tx)` (screen column relative to the maze's left edge); never assume a fixed width per tile.

**Mazes may have loops.** `generate_wilson` builds a perfect maze (a spanning tree, one route between any two cells). When loops are on, `braid()` then opens one extra wall at a share of the dead ends, preferring a neighbour that is also a dead end. The share is `loop_fraction()`: `LOOP_START` minus `LOOP_DROP` per level, so loops thin out as levels rise and mazes are perfect from level 11. `shortest_path` is a BFS, so it finds the optimal route either way.

**History, trail and undo.** `history` is every cell the player has stood on, in order, repeats included; walking back or around a loop only adds to it. `steps` is a derived property, `len(history) - 1`, and is the score. `trail` is a `Counter` of how many history steps cover each tile, so the trail never shrinks from walking. `z` (`undo`) pops the last step for free: steps go down, the tile counts drop (a tile disappears only when no other step covers it), and `undos` goes up. `step_to` and `undo` share `moved()` for redrawing and the win check.

**State has two lifetimes.**
- *Settings* such as `show_trail`, `show_optimal` and `loops` are set once in `__init__` and kept across new mazes and restarts. `level` also lives here: `next_level()` raises it only after a win.
- *Per-maze state* is set in `new_maze()` and kept across restarts: the screen offset (`ox`, `oy`), `has_loops` (whether this maze was braided; `p` only changes `loops`, which applies from the next maze) and the timer (`started_at`, `solved_at`). The timer stops at the first win on a maze and is not reset by `r`.
- *Per-run state* (player, won, `undos`, `history`, `trail`, `optimal_tiles`) is all set in `reset_player()`, which both `new_maze()` and `restart()` call. Any new per-run state goes there.

**Levels.** `maze_size()` turns `level` into the maze size: `LEVEL1_SIZE` plus `LEVEL_GROWTH` per level, capped at what fits in the terminal. The maze and status rows are centred as a block: every draw adds the offset `ox`/`oy` (screen column = `ox + tile_col(tx)`, row = `oy + ty`). The level is chosen with `--level N`. On the win screen any key except `q` calls `next_level()` (see Keys); `n` always calls `new_maze()` at the same level.

**Rendering is incremental.** `tile_str(tx, ty)` decides how each tile looks, using the first match in this order: player (white `█`), exit (green `█`), wall (box-drawing line from `wall_str`: in wall columns the junction glyph from `WALL_GLYPHS`, picked by which of the 4 neighbours are walls; in cell columns always `─`), optimal route (yellow `▒`), trail (cyan `▒`, when the trail is on), floor; each is repeated to the tile's width. Code that changes state collects the changed tile coordinates and calls `draw_tile` on each; `draw_all()` repaints the whole screen and is only used for new maze, restart and the trail toggle. `update_optimal()` follows the same pattern: it returns the tiles whose look changed. Before a win it routes from the player and shows when `show_optimal` is on. After a win it always shows, routed from the start, so the best route appears over the trail. `moved()` sets `won` before calling `update_optimal()` for this reason.

**Status area.** `STATUS_ROWS = 3` rows sit below the maze, and `draw_status` writes them all. Row 1 has the level, steps, optimal, undos and timer, or after a win the win message; row 2 has movement and helper keys; row 3 has the loops setting and `r`/`n`/`q`. On the win screen rows 2 and 3 say to press any key for the next level, or `q` to quit. Each row is centred on its own. Keep each row at most 80 columns. `run` polls `inkey(timeout=0.2)` and redraws the status only when the displayed time changes.

**Keys.** Movement is in `KEYMAP`: arrows, WASD and hjkl. Those letters are taken, so `h` means left. Commands are handled in `Game.run`: `z` undo, `b` trail, `o` optimal route, `p` loops on/off (next maze), `r` restart, `n` new maze, `q` quit. **A win is final:** on the win screen `q` quits and any other key goes to the next level; no other command works. Keys in the first `WIN_PAUSE` seconds after the win are ignored, so a held movement key's auto-repeat can't skip the win screen.

## Deferred ideas

- **More difficulty knobs.** Right now levels only change maze size, so difficulty stops rising once the maze fills the terminal. Ideas considered but not chosen yet: fog of war, fewer helpers (limit or turn off `o`/`b`), a step limit (par), and placing the start and exit far apart. Score is per level only; nothing carries across levels.
