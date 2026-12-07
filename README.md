# Terminal Maze

A turn-based maze game for the terminal. Each maze is generated fresh with Wilson's algorithm, and early levels add loops so there's more than one way through. You walk it one step at a time, against the clock, aiming to finish in as few steps as possible. Each level is 5 mazes of the same size; solve all 5 and the next level brings a bigger maze with fewer loops, until the maze fills the terminal. Your fewest steps for each maze and each level are saved as high scores.

## Requirements

- Python 3
- A terminal that shows colour and Unicode block characters (Windows Terminal or any modern Linux terminal)
- A terminal window at least 16×16 characters (22 columns with block walls), and 80 columns or wider so the status lines don't wrap

## Running

One command sets everything up and starts the game. The first time, it creates a virtual environment in `.venv` and installs the packages; after that it starts straight away.

Linux:

```bash
./play.sh
```

Windows (PowerShell or cmd, or double-click `play.cmd`):

```powershell
.\play
```

If you have [uv](https://docs.astral.sh/uv/), `uv run maze.py` also works on either system, with no `.venv` to set up.

### Manual setup

If you'd rather set up the virtual environment yourself:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt     # Windows: .venv\Scripts\pip install -r requirements.txt
.venv/bin/python maze.py                      # Windows: .venv\Scripts\python maze.py
```

Any of these commands take options. To start at a higher level, pass `--level`: `./play.sh --level 5`. To replay the same mazes, pass a seed: `--seed 42`. The two can be combined.

## How to play

The maze is centred in the terminal. You start in its top-left corner; the exit is the green block in the bottom-right.

With fog of war on, you only see what you've had a line of sight to: from each cell you stand on, you see straight down every open corridor to the next wall, plus every cell within 2 steps of you (counting only straight moves, and seeing through walls). What you've seen stays visible until you restart. The exit, your trail and the yellow route (`o`/`h`) always show, and the fog lifts when you reach the exit.

| Key | Action |
|---|---|
| Arrow keys / `WASD` | Move one cell |
| `z` | Undo your last step (free: it doesn't count as a step) |
| `b` | Show or hide your trail (on at start) |
| `f` | Turn fog of war on or off (on at start) |
| `o` | Show or hide the shortest route from you to the exit (off at start) |
| `h` | Flash the shortest route from you to the exit for 1 second |
| `v` | Switch walls between thin lines and solid blocks (lines at start; ignored if the maze is too wide for blocks) |
| `p` | Turn loops on or off (on at start; takes effect from the next maze) |
| `r` | Restart the same maze |
| `n` | New maze in the same slot (same level, maze number and size) |
| `1` | Go back to maze 1 of level 1 |
| `c` | Cheat: skip to maze 1 of the next level without reaching the exit |
| `q` | Quit |

You can resize the window at any time: the maze recentres and keeps your progress, and every maze in the level stays the same size. The size is set from the window when a level starts. If the window gets too small for the current maze, the game pauses with a message until you enlarge it; press `n` for a smaller maze that fits (the rest of the level uses that size, and the level total no longer counts as a record), or `q` to quit.

Walking into a wall does nothing. Walking back over your trail is just more steps; only `z` takes a step back.

When you reach the exit, the maze is finished: press `q` to quit or any other key for the next maze (or, after maze 5, the next level). No other keys work on the win screen, and keys pressed in the first half-second are ignored, so holding a movement key won't skip past it.

### Levels

Each level has 5 mazes, numbered 1 to 5 on the status line. They're all the same size, but each one is freshly generated. Solve all 5 to go up a level. Level 1 is an 8×5-cell maze. Each level adds 4 columns and 2 rows, until the maze fills the terminal; from then on the size stays the same. Block walls are wider, so with them on, a new level's mazes are capped narrower. `c` skips to the next level, `1` sends you back to level 1, and `n` gives you a fresh maze in the same slot.

### Loops

With loops on, some dead ends are opened up so the maze has more than one route. At level 1, half the dead ends become loops; each level opens 5% fewer, so from level 11 on every maze has exactly one route. Press `p` to switch loops off (or back on); the status line shows `(next maze)` until the change takes effect.

### Scoring

The status line shows your level, which of its 5 mazes you're on, and these numbers for the current maze:

- **Steps:** every step you've taken, including backtracking. Undone steps don't count. This is your score.
- **Optimal:** the fewest steps needed to reach the exit.
- **Undos:** how many steps you've taken back with `z`.
- **Time:** how long you've been on this maze. Restarting with `r` doesn't reset it; a new maze does. It stops when you reach the exit.

When you finish, you'll see something like `Level 3 maze 2/5 solved: 84 steps (optimal 72), 2 undos, time 1:05!`, and the shortest route from the start is drawn in yellow over your trail so you can see where you went the long way. If your steps match optimal, you solved it perfectly.

### High scores

The line under the score shows the high scores for where you are:

- **Maze best:** the fewest steps you've ever taken on this maze number at this level.
- **Level so far:** your steps on the mazes you've solved in this level.
- **Level best:** your fewest total steps for all 5 mazes of this level.

A new best is announced on the win screen, and after maze 5 you see the level total against your best. Bests are kept per level and maze size, since a smaller window makes smaller mazes. A maze where you used `o` or `h` doesn't count as a record, and neither does that level's total; nor does a level total after `n` shrank the maze partway through. Scores are saved in `high-scores.json` next to `maze.py`; delete it to start over.

### What's on screen

| Look | Meaning |
|---|---|
| White `██` | You |
| Green `██` | Exit |
| Thin lines `─│┼` | Wall (or grey `██` blocks after `v`) |
| Cyan `▒▒` | Your trail: everywhere you've walked (with `b`) |
| Blank | Not seen yet (with fog of war on) |
| Yellow `▒▒` | Shortest route from you to the exit (with `o`, or for a second with `h`), or from the start once you've won |
