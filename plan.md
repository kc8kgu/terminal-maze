# Terminal Maze — MVP Plan

## Context
A new project: a simple, turn-based maze game that runs in the terminal. The user chose:
Wilson's algorithm for generation, coloured block characters for rendering, turn-based movement,
and a move counter. Breadcrumbs are deferred for now. It is written in Python with
`blessed`, in a single source file. `/home/dlc/code/terminal-maze` is empty. Python 3.14 is
installed, but `blessed` is not.

## Files
- `/home/dlc/code/terminal-maze/maze.py`: the whole game, in one file.
- `/home/dlc/code/terminal-maze/requirements.txt`: contains `blessed`.
- Set up a venv in `.venv`, because Arch's system Python is externally managed: `python -m venv .venv && .venv/bin/pip install -r requirements.txt`.

## Design (sections inside maze.py)

**Grid model**
- The maze is `cw × ch` logical cells, stored as a tile grid of `(2*ch+1) × (2*cw+1)` booleans (wall or open).
- Cell `(x, y)` maps to tile `(2x+1, 2y+1)`. Passages carve the tile between two adjacent cells.
- Each tile is drawn **2 characters wide** so the blocks look roughly square.
- Size the maze from `term.width` / `term.height`, leaving 1–2 rows for the status line:
  `cw = (term.width//2 - 1)//2` and `ch = (term.height - 2 - 1)//2`. Odd tile dimensions are kept automatically.
- If the terminal is too small (for example under 5×5 cells), show a message and exit.

**`generate_wilson(cw, ch, rng) -> tiles`**
- Add one random cell to the maze.
- While cells remain outside the maze, pick a random one and do a random walk, recording `next_dir[cell]` at each step. Overwriting a cell's direction erases loops automatically.
- When the walk hits the maze, retrace from the start along `next_dir`, carving passages and adding each cell to the maze.
- Use `random.Random(seed)`, with an optional `--seed` CLI argument (argparse) so mazes can be reproduced.

**`shortest_path_len(tiles, start, goal) -> int`**
- BFS over the open tiles, converted to a count of cell moves.
- Displayed as "optimal" so the player can compare their score.

**Rendering (blessed)**
- Wall: `██` in a neutral colour (white or bright black).
- Floor: two spaces.
- Player: `██` in bright yellow (or cyan).
- Exit: `██` in green.
- Start at the top-left cell and put the exit at the bottom-right cell.
- Draw the full maze once. After each move, only redraw the tile the player left (back to floor) and the new player tile using `term.move_xy`. This avoids flicker.
- Status line: `Moves: N   Optimal: M   [arrows/WASD/hjkl] move  [n] new  [q] quit`.

**Game loop**
- `with term.fullscreen(), term.cbreak(), term.hidden_cursor():` then `key = term.inkey()` (a blocking call, which suits turn-based play).
- Movement keys: arrow keys, WASD and hjkl.
- A move into a wall is ignored and not counted.
- A legal move steps one cell (2 tiles).
- Reaching the exit shows a win message, e.g. `Solved in N moves (optimal M)`, with `[n] new maze / [q] quit`.
- `n` regenerates the maze at any time (it also picks up a resized terminal). `q` quits.

## Verification
1. `.venv/bin/python maze.py`: the maze fills the terminal, and walls, player and exit show in colour.
2. Walk the maze: walls block movement, and the counter only increases on legal moves.
3. Reach the exit: the win message shows moves versus optimal. Walking the perfect path should make them match.
4. `--seed 42` run twice gives an identical maze.
5. Quick headless sanity check: import `generate_wilson` and assert that every cell is reachable by BFS and that the number of open passages equals `cw*ch - 1`, which holds for a perfect maze (a spanning tree).
6. Press `n` after resizing the terminal: the new maze fits the new size. Press `q`: the terminal is restored cleanly.
