# Terminal Maze

A turn-based maze game for the terminal. Each maze is generated fresh with Wilson's algorithm, so there's exactly one route from start to exit. You walk it one step at a time, aiming to finish in as few steps as possible. Each level you clear brings a bigger maze, until the maze fills the terminal.

## Requirements

- Python 3
- A terminal that shows colour and Unicode block characters (Windows Terminal or any modern Linux terminal)
- A terminal window at least 22×13 characters, and 80 columns or wider so the status lines don't wrap

## Setup

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Linux:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Running

```powershell
.venv\Scripts\python maze.py            # Windows
```

```bash
.venv/bin/python maze.py                # Linux
```

To start at a higher level, pass `--level`: `maze.py --level 5`. To replay the same mazes, pass a seed: `maze.py --seed 42`. The two can be combined.

## How to play

You start in the top-left corner; the exit is the green block in the bottom-right.

| Key | Action |
|---|---|
| Arrow keys / `WASD` / `hjkl` | Move one cell |
| `z` | Undo: step back one cell along your path |
| `b` | Show or hide your trail (on at start) |
| `o` | Show or hide the shortest route from you to the exit (off at start) |
| `r` | Restart the same maze |
| `n` | New maze at the same level (a resized window takes effect on the next maze) |
| `Enter` | Next level (only after you've reached the exit) |
| `q` | Quit |

Walking into a wall does nothing. Stepping back along your own path undoes that move.

### Levels

Level 1 is an 8×5-cell maze. Each level adds 4 columns and 2 rows, until the maze fills the terminal; from then on the size stays the same. After you reach the exit, press `Enter` for the next level. Until then `Enter` does nothing, so you can't skip levels. `n` always gives you a fresh maze at the same level.

### Scoring

The status line shows your level and three numbers for the current maze:

- **Moves:** how far along your current path you are. Backtracking lowers it.
- **Steps:** every step you've taken, including backtracking and undos. This is your score.
- **Optimal:** the fewest steps needed to reach the exit.

When you finish, you'll see something like `Level 3 solved in 84 steps (optimal 72)!`. If your steps match optimal, you solved it perfectly.

### What's on screen

| Look | Meaning |
|---|---|
| White `██` | You |
| Green `██` | Exit |
| Grey `██` | Wall |
| Cyan `▒▒` | Your current path from the start (with `b`) |
| Blue `░░` | Places you've visited that aren't on your current path (with `b`) |
| Yellow `▒▒` | Shortest route from you to the exit (with `o`) |
