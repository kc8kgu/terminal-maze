# Terminal Maze

A turn-based maze game for the terminal. Each maze is generated fresh with Wilson's algorithm, so there's exactly one route from start to exit. The maze fills the terminal, and you walk it one step at a time, aiming to finish in as few steps as possible.

## Requirements

- Python 3
- A terminal that shows colour and Unicode block characters (Windows Terminal or any modern Linux terminal)
- A terminal window at least 22×13 characters, and 64 columns or wider so the status lines don't wrap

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

To replay the same maze, pass a seed: `maze.py --seed 42`.

## How to play

You start in the top-left corner; the exit is the green block in the bottom-right.

| Key | Action |
|---|---|
| Arrow keys / `WASD` / `hjkl` | Move one cell |
| `z` | Undo: step back one cell along your path |
| `b` | Show or hide your trail (on at start) |
| `o` | Show or hide the shortest route from you to the exit (off at start) |
| `r` | Restart the same maze |
| `n` | New maze (it also fits the maze to a resized window) |
| `q` | Quit |

Walking into a wall does nothing. Stepping back along your own path undoes that move.

### Scoring

The status line shows three numbers:

- **Moves:** how far along your current path you are. Backtracking lowers it.
- **Steps:** every step you've taken, including backtracking and undos. This is your score.
- **Optimal:** the fewest steps needed to reach the exit.

When you finish, you'll see something like `Solved in 84 steps (optimal 72)!`. If your steps match optimal, you solved it perfectly.

### What's on screen

| Look | Meaning |
|---|---|
| White `██` | You |
| Green `██` | Exit |
| Grey `██` | Wall |
| Cyan `▒▒` | Your current path from the start (with `b`) |
| Blue `░░` | Places you've visited that aren't on your current path (with `b`) |
| Yellow `▒▒` | Shortest route from you to the exit (with `o`) |
