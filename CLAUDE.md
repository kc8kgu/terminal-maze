# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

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

**Two coordinate systems.** The maze has `cw × ch` cells, stored as a tile grid `tiles[ty][tx]` (True = open) of size `(2*ch+1) × (2*cw+1)`. Cell `(x, y)` is tile `(2x+1, 2y+1)`, and the tile between two adjacent cells is the passage. Convert with `cell_tile()` and `passage_tile()`. Each tile is drawn 2 characters wide, so screen column = `tx * 2`.

**The maze is always perfect.** `generate_wilson` builds a spanning tree, so there is exactly one route between any two cells. Several features depend on this:
- In `step_to`, stepping onto a cell already on the path always means stepping back. The path is trimmed, which is how backtracking undoes a move.
- `moves` is a derived property, `len(path) - 1`, so it always equals optimal at a win. `steps` counts every step, including backtracking, and is the score.
- `z` (`undo`) is just `step_to(path[-2])`.

Adding loops ("braiding") would break these assumptions.

**State has two lifetimes.**
- *Settings* such as `show_trail` and `show_optimal` are set once in `__init__` and kept across new mazes and restarts. `level` also lives here: `next_level()` raises it only after a win.
- *Per-run state* (player, steps, won, `visited`, `path`/`path_tiles`, `optimal_tiles`) is all set in `reset_player()`, which both `new_maze()` and `restart()` call. Any new per-run state goes there.

**Levels.** `maze_size()` turns `level` into the maze size: `LEVEL1_SIZE` plus `LEVEL_GROWTH` per level, capped at what fits in the terminal. The maze is drawn from the top-left corner, with the status rows directly below it. The level is chosen with `--level N`. `Enter` (`KEY_ENTER`) calls `next_level()`, which does nothing until the maze is won; `n` always calls `new_maze()` at the same level.

**Rendering is incremental.** `tile_str(tx, ty)` decides how each tile looks, using the first match in this order: player (white `██`), exit (green `██`), wall (grey `██`), optimal route (yellow `▒▒`), current path (cyan `▒▒`, when the trail is on), visited (blue `░░`, when the trail is on), floor. Code that changes state collects the changed tile coordinates and calls `draw_tile` on each; `draw_all()` repaints the whole screen and is only used for new maze, restart and the trail toggle. `update_optimal()` follows the same pattern: it returns the tiles whose look changed.

**Status area.** `STATUS_ROWS = 2` rows sit below the maze, and `draw_status` writes both. Row 1 has the level and counts plus the movement-key help, or after a win the win message plus `[Enter] next level`; row 2 has the command keys. Keep each row at most 80 columns.

**Keys.** Movement is in `KEYMAP`: arrows, WASD and hjkl. Those letters are taken, so `h` means left. Commands are handled in `Game.run`: `z` undo, `b` trail, `o` optimal route, `r` restart, `n` new maze, `Enter` next level (only after a win), `q` quit. Movement keys are ignored after a win, but `z` still works.

## Deferred ideas

- **More difficulty knobs.** Right now levels only change maze size, so difficulty stops rising once the maze fills the terminal. Ideas considered but not chosen yet: fog of war, fewer helpers (limit or turn off `o`/`b`), a step limit (par), and placing the start and exit far apart. Score is per level only; nothing carries across levels.
- **Loops (braiding).** Optional; it would break the one-route assumptions above.
