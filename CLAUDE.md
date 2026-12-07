# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Important

Before modifying any file, summarize the planned changes (which files, and what will change in each) and wait for the user's approval before starting. A line-by-line diff is not needed.

## Project

A turn-based maze game for the terminal. All of the game is in `maze.py`: Python using the `blessed` library, and nothing else.

## Commands

The launchers create `.venv` and install `requirements.txt` when needed (they keep a copy in `.venv/requirements.installed` and reinstall when it differs), then run `maze.py`, passing on all arguments:

```bash
./play.sh --level 5 --seed 42      # Linux
play --level 5 --seed 42           # Windows (play.cmd; keep its CRLF line endings)
uv run maze.py --level 5           # either, with uv (PEP 723 header at the top of maze.py)
```

Manual setup, Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python maze.py            # start at level 1
.venv\Scripts\python maze.py --seed 42  # reproducible maze
.venv\Scripts\python maze.py --level 5  # start at level 5
```

Manual setup, Linux (bash). Use a venv: system Python on distros such as Arch is externally managed and blocks `pip install`.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python maze.py            # start at level 1
.venv/bin/python maze.py --seed 42  # reproducible maze
.venv/bin/python maze.py --level 5  # start at level 5
```

There is no test suite, linter or build step. The game needs a real interactive terminal, so launch it in a terminal tab, not in a shell whose output is captured.

**Testing without a terminal:** subclass `blessed.Terminal` with fixed `width`/`height` properties, create it with `stream=io.StringIO(), force_styling=True`, and wrap calls in `contextlib.redirect_stdout`. Drawing uses `print`, not the terminal's stream. The size must be at least 16×16 (`MIN_CELLS` cells each way plus the status rows), or `maze_size()` raises `SystemExit` inside `Game()`. Then call `Game` methods directly (`try_move`, `undo`, `restart`, `toggle_*`) and check its state.

## Architecture

**Two coordinate systems.** The maze has `cw × ch` cells, stored as a tile grid `tiles[ty][tx]` (True = open) of size `(2*ch+1) × (2*cw+1)`. Cell `(x, y)` is tile `(2x+1, 2y+1)`, and the tile between two adjacent cells is the passage. Convert with `cell_tile()` and `passage_tile()`. There are two wall styles, toggled with `v` (`show_line_walls`). With line walls (the default), tile columns have two widths on screen: wall columns (even `tx`) are 1 character and cell columns (odd `tx`) are `CELL_W` = 2, so vertical walls sit centred between cells (`tile_width(tx)`, `tile_col(tx)`). With block walls every tile is 2 wide. In `Game`, use `self._tile_width(tx)` and `self._tile_col(tx)` (screen column relative to the maze's left edge), which pick the right one for the current style; never assume a fixed width per tile.

**Mazes may have loops.** `generate_wilson` builds a perfect maze (a spanning tree, one route between any two cells). When loops are on, `braid()` then opens one extra wall at a share of the dead ends, preferring a neighbour that is also a dead end. The share is `loop_fraction()`: `LOOP_START` minus `LOOP_DROP` per level, so loops thin out as levels rise and mazes are perfect from level 11. `shortest_path` is a BFS, so it finds the optimal route either way.

**History, trail and undo.** `history` is every cell the player has stood on, in order, repeats included; walking back or around a loop only adds to it. `steps` is a derived property, `len(history) - 1`, and is the score. `trail` is a `Counter` of how many history steps cover each tile, so the trail never shrinks from walking. `z` (`undo`) pops the last step for free: steps go down, the tile counts drop (a tile disappears only when no other step covers it), and `undos` goes up. `step_to` and `undo` share `moved()` for redrawing and the win check.

**State has two lifetimes.**
- *Settings* such as `show_trail`, `show_optimal`, `show_line_walls`, `loops` and `fog` are set once in `__init__` and kept across new mazes and restarts. `level` also lives here: `next_level()` raises it only after the last maze of a level is won, but the `1` key sets it back to 1 and the `c` cheat key raises it without a win. `scores` (a `HighScores`) is also made here.
- *Per-level state* is set in `start_level()`, which `__init__`, `next_level()` (after maze `MAZES_PER_LEVEL`), `1` and `c` call: `maze_no` (1 to `MAZES_PER_LEVEL`), `level_size` (cells, from `maze_size()` when the level starts; every maze in the level uses it), `level_steps` (steps of each maze won so far) and `level_counts` (whether the level total can still be a record). `resize_level()` (`n` while paused) refits `level_size` to the window and clears `level_counts` if a maze was already won.
- *Per-maze state* is set in `new_maze()` and kept across restarts: the screen offset (`ox`, `oy`, from `_centre()`; also recomputed by the wall-style toggle, since the maze width changes, and on a terminal resize), `has_loops` (whether this maze was braided; `p` only changes `loops`, which applies from the next maze) and the timer (`started_at`, `solved_at`). The timer stops at the first win on a maze and is not reset by `r`.
- *Per-run state* (player, won, `undos`, `history`, `trail`, `optimal_tiles`, `hint_until`, `seen`, `assisted`, `new_maze_best`, `new_level_best`) is all set in `reset_player()`, which both `new_maze()` and `restart()` call. Any new per-run state goes there.

**Levels.** A level is `MAZES_PER_LEVEL` (5) mazes of one size, `level_size`, fixed by `start_level()`; `new_maze()` uses it and never resizes. On the win screen any key calls `next_level()`, which moves to the next `maze_no`, or after the last one raises `level` and calls `start_level()`. `maze_size()` turns `level` into the maze size: `LEVEL1_SIZE` plus `LEVEL_GROWTH` per level, capped at what fits in the terminal with the current wall style (block walls are wider, so their cap is lower). `toggle_wall_style` ignores a switch to block walls when the maze is too wide for them. The maze and status rows are centred as a block: every draw adds the offset `ox`/`oy` (screen column = `ox + self._tile_col(tx)`, row = `oy + ty`), set by `_centre()`. A resize never changes the current maze: `run` calls `check_resize()` on every poll, which recentres and calls `draw_all()` when the terminal size differs from `screen_size`. If the maze then doesn't fit (`fits()`), `draw_all` sets `paused` and shows the too-small message instead; while paused only `q` works, plus `n` (before a win, and only if `can_fit_new_maze()`), and nothing else draws. The level is chosen with `--level N`. On the win screen any key except `q` calls `next_level()` (see Keys); `n` calls `new_maze()` in the same slot (level, `maze_no` and size), `1` starts level 1 and `c` the next level, both at maze 1.

**High scores.** `HighScores` keeps the fewest steps per maze number and per level total in `SCORES_FILE` (`high-scores.json` next to `maze.py`, git-ignored), keyed by `"level:WxH"` because a level's size depends on the window. A missing or bad file starts empty, and a failed save is ignored. `moved()` calls `record_win()` on the first win of a maze: it appends the steps to `level_steps`, records a maze best unless `assisted` (set by `o` on, `h`, or `show_optimal` already on when the run starts), and after the last maze records the level total if `level_counts`. Tests pass `scores_path` to `Game` (a temporary file, or `None` to keep scores in memory only).

**Rendering is incremental.** `tile_str(tx, ty)` decides how each tile looks, using the first match in this order: player (white `█`), exit (green `█`), optimal route (yellow `▒`; it shows through fog), fog (blank, for tiles not in `seen` while `fog` is on and before a win), wall (with line walls, a box-drawing line from `wall_str`: in wall columns the junction glyph from `WALL_GLYPHS`, picked by which of the 4 neighbours are visible walls (`is_wall` treats fogged walls as open, so glyphs don't point into the fog); in cell columns always `─`. With block walls, grey `█`), trail (cyan `▒`, when the trail is on), floor; each is repeated to the tile's width. Code that changes state collects the changed tile coordinates and calls `draw_tile` on each; `draw_all()` repaints the whole screen and is only used for new maze (including `1` and `c`), restart, the trail toggle, the fog toggle, the wall-style toggle, a terminal resize and a win with fog on (the fog lifts). `update_optimal()` follows the same pattern: it returns the tiles whose look changed. Before a win it routes from the player and shows when `show_optimal` is on or the hint is active (`h` sets `hint_until` 1 second ahead; `run` hides the route again on the first idle poll after it passes). After a win it always shows, routed from the start, so the best route appears over the trail. `moved()` sets `won` before calling `update_optimal()` for this reason.

**Fog of war.** `seen` holds every tile the player has had a line of sight to during this run; it only grows (undo doesn't shrink it) and `reset_player()` clears it. `reveal(cell)` looks from a cell straight along each open corridor until a wall and at every cell within `FOG_RADIUS` steps (a diamond by Manhattan distance, through walls), adds the 3×3 block of tiles around every cell it sees, and returns the new tiles plus their neighbours (whose line-wall glyphs may change) for redrawing. `reset_player()` reveals from the start and `moved()` from the new cell. `f` toggles `fog` (on at start).

**Status area.** `STATUS_ROWS = 5` rows sit below the maze, and `draw_status` clears and writes them all. Row 0 is blank; row 1 has the level and maze number, steps, optimal, undos and timer, or after a win the win message; row 2 (`scores_line()`) has the maze best, level so far and level best, or after a win any new best and, after the last maze, the level total; row 3 has movement and helper keys (`z`/`b`/`o`/`v`/`h`/`f`); row 4 has the loops setting and `r`/`1`/`c`/`n`/`q`. On the win screen rows 3 and 4 say to press any key for the next maze (or the next level after the last), or `q` to quit. Each row is centred on its own. Keep each row at most 80 columns. `run` polls `inkey(timeout=0.2)` and redraws the status only when the displayed time changes.

**Keys.** Movement is in `KEYMAP`: arrows and WASD. Commands are handled in `Game.run`: `z` undo, `b` trail, `o` optimal route, `v` wall style (ignored if block walls wouldn't fit), `h` flash the optimal route for 1 second, `f` fog of war on/off, `p` loops on/off (next maze), `r` restart, `1` back to level 1, `c` cheat (next level without a win), `n` new maze, `q` quit. **A win is final:** on the win screen `q` quits and any other key goes to the next level; no other command works. Keys in the first `WIN_PAUSE` seconds after the win are ignored, so a held movement key's auto-repeat can't skip the win screen.

## Deferred ideas

- **More difficulty knobs.** Right now levels only change maze size, so difficulty stops rising once the maze fills the terminal. Ideas considered but not chosen yet: fog of war, fewer helpers (limit or turn off `o`/`b`), a step limit (par), and placing the start and exit far apart. Scores carry across games through `high-scores.json`, per maze number and per level total.
