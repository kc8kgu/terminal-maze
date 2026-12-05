#!/usr/bin/env python3
"""Terminal maze game: Wilson's-algorithm mazes, block-character rendering, turn-based."""

import argparse
import random
import sys
from collections import deque

from blessed import Terminal

DIRS = [(0, -1), (1, 0), (0, 1), (-1, 0)]
STATUS_ROWS = 2
MIN_CELLS = 5
LEVEL1_SIZE = (8, 5)    # maze size in cells (width, height) at level 1
LEVEL_GROWTH = (4, 2)   # cells added per level, until the maze fills the terminal


# ---------------------------------------------------------------- generation

def generate_wilson(cw, ch, rng):
    """Return a tile grid tiles[ty][tx] (True = open) of size (2*ch+1) x (2*cw+1)."""
    tiles = [[False] * (2 * cw + 1) for _ in range(2 * ch + 1)]
    in_maze = [[False] * cw for _ in range(ch)]

    remaining = [(x, y) for y in range(ch) for x in range(cw)]
    rng.shuffle(remaining)

    first = remaining.pop()
    in_maze[first[1]][first[0]] = True
    tiles[2 * first[1] + 1][2 * first[0] + 1] = True

    for start in remaining:
        if in_maze[start[1]][start[0]]:
            continue
        # Loop-erased random walk: overwriting next_dir erases loops implicitly.
        next_dir = {}
        x, y = start
        while not in_maze[y][x]:
            while True:
                dx, dy = rng.choice(DIRS)
                nx, ny = x + dx, y + dy
                if 0 <= nx < cw and 0 <= ny < ch:
                    break
            next_dir[(x, y)] = (dx, dy)
            x, y = nx, ny

        # Carve the loop-erased path into the maze.
        x, y = start
        while not in_maze[y][x]:
            dx, dy = next_dir[(x, y)]
            in_maze[y][x] = True
            tiles[2 * y + 1][2 * x + 1] = True
            tiles[2 * y + 1 + dy][2 * x + 1 + dx] = True
            x, y = x + dx, y + dy

    return tiles


def shortest_path(tiles, start, goal):
    """BFS between two cells; returns the list of cells from start to goal, or None."""
    ch = (len(tiles) - 1) // 2
    cw = (len(tiles[0]) - 1) // 2
    prev = {start: None}
    q = deque([start])
    while q:
        x, y = q.popleft()
        if (x, y) == goal:
            cells = [goal]
            while prev[cells[-1]] is not None:
                cells.append(prev[cells[-1]])
            return cells[::-1]
        for dx, dy in DIRS:
            nx, ny = x + dx, y + dy
            if (0 <= nx < cw and 0 <= ny < ch and (nx, ny) not in prev
                    and tiles[2 * y + 1 + dy][2 * x + 1 + dx]):
                prev[(nx, ny)] = (x, y)
                q.append((nx, ny))
    return None


def shortest_path_len(tiles, start, goal):
    """Number of cell moves on the shortest path, or -1 if unreachable."""
    cells = shortest_path(tiles, start, goal)
    return len(cells) - 1 if cells else -1


# ---------------------------------------------------------------- game

KEYMAP = {
    "KEY_UP": (0, -1), "KEY_DOWN": (0, 1), "KEY_LEFT": (-1, 0), "KEY_RIGHT": (1, 0),
    "w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0),
    "k": (0, -1), "j": (0, 1), "h": (-1, 0), "l": (1, 0),
}


def cell_tile(cell):
    """Tile coordinates (tx, ty) of a cell."""
    return 2 * cell[0] + 1, 2 * cell[1] + 1


def passage_tile(a, b):
    """Tile coordinates of the passage between two adjacent cells."""
    return a[0] + b[0] + 1, a[1] + b[1] + 1


class Game:
    def __init__(self, term, rng, level=1):
        self.term = term
        self.rng = rng
        self.level = level
        self.show_trail = True
        self.show_optimal = False
        self.new_maze()

    def maze_size(self):
        """Maze size in cells for the current level, capped by the terminal size."""
        t = self.term
        max_cw = (t.width // 2 - 1) // 2
        max_ch = (t.height - STATUS_ROWS - 1) // 2
        if max_cw < MIN_CELLS or max_ch < MIN_CELLS:
            raise SystemExit("Terminal too small for a maze — please enlarge it.")
        grow = self.level - 1
        return (min(max_cw, LEVEL1_SIZE[0] + LEVEL_GROWTH[0] * grow),
                min(max_ch, LEVEL1_SIZE[1] + LEVEL_GROWTH[1] * grow))

    def new_maze(self):
        """Generate a fresh maze for the current level."""
        self.cw, self.ch = self.maze_size()
        self.tiles = generate_wilson(self.cw, self.ch, self.rng)
        self.start = (0, 0)
        self.goal = (self.cw - 1, self.ch - 1)
        self.reset_player()
        self.optimal = shortest_path_len(self.tiles, self.start, self.goal)

    def next_level(self):
        """Go up one level with a new, larger maze (only after a win)."""
        if not self.won:
            return
        self.level += 1
        self.new_maze()
        self.draw_all()

    def reset_player(self):
        self.player = self.start
        self.steps = 0  # every step taken, including backtracking
        self.won = False
        # Breadcrumbs: every tile (cells and passages) the player has walked over.
        self.visited = {cell_tile(self.start)}
        # Current path: cells from start to player, with backtracking erased.
        self.path = [self.start]
        self.path_tiles = {cell_tile(self.start)}
        # Optimal route from the player to the exit, shown when show_optimal is on.
        self.optimal_tiles = set()
        self.update_optimal()

    def update_optimal(self):
        """Recompute the player-to-exit route; return the tiles whose look changed."""
        new = set()
        if self.show_optimal:
            cells = shortest_path(self.tiles, self.player, self.goal) or []
            new = {cell_tile(c) for c in cells}
            new |= {passage_tile(a, b) for a, b in zip(cells, cells[1:])}
        changed = self.optimal_tiles ^ new
        self.optimal_tiles = new
        return changed

    @property
    def moves(self):
        """Moves along the current path; stepping back along it undoes a move."""
        return len(self.path) - 1

    # -- rendering

    def tile_str(self, tx, ty):
        t = self.term
        cell = ((tx - 1) // 2, (ty - 1) // 2) if tx % 2 and ty % 2 else None
        if cell == self.player:
            return t.bright_white("██")
        if cell == self.goal:
            return t.bright_green("██")
        if not self.tiles[ty][tx]:
            return t.bright_black("██")
        if (tx, ty) in self.optimal_tiles:
            return t.bright_yellow("▒▒")
        if self.show_trail:
            if (tx, ty) in self.path_tiles:
                return t.bright_cyan("▒▒")
            if (tx, ty) in self.visited:
                return t.bright_blue("░░")
        return "  "

    def draw_tile(self, tx, ty):
        print(self.term.move_xy(tx * 2, ty) + self.tile_str(tx, ty), end="")

    def draw_all(self):
        t = self.term
        out = [t.home + t.clear]
        for ty in range(len(self.tiles)):
            out.append(t.move_xy(0, ty) + "".join(
                self.tile_str(tx, ty) for tx in range(len(self.tiles[0]))))
        print("".join(out), end="")
        self.draw_status()

    def draw_status(self):
        t = self.term
        y = len(self.tiles)
        if self.won:
            info = t.bold_bright_green(f"Level {self.level} solved in {self.steps} "
                                       f"steps (optimal {self.optimal})!") + \
                   "   [Enter] next level"
        else:
            info = f"Level: {self.level}   Moves: {t.bold(str(self.moves))}   " \
                   f"Steps: {self.steps}   Optimal: {self.optimal}   " \
                   f"[arrows/WASD/hjkl] move"
        keys = "[z] undo  [b] trail  [o] optimal  [r] restart  [n] new  [q] quit"
        print(t.move_xy(0, y) + t.clear_eol + info +
              t.move_xy(0, y + 1) + t.clear_eol + keys, end="", flush=True)

    # -- logic

    def try_move(self, dx, dy):
        x, y = self.player
        if not self.tiles[2 * y + 1 + dy][2 * x + 1 + dx]:
            return
        self.step_to((x + dx, y + dy))

    def step_to(self, new):
        """Move one step to an adjacent open cell, updating trail, path and counters."""
        old = self.player
        self.player = new
        self.steps += 1
        passage = passage_tile(old, new)
        changed = {cell_tile(old), passage, cell_tile(new)}
        self.visited |= changed

        if new in self.path:
            # Stepped back onto the path (in a perfect maze, always path[-2]):
            # cut everything after it off, which undoes those moves.
            i = self.path.index(new)
            for a, b in zip(self.path[i:], self.path[i + 1:]):
                gone = {passage_tile(a, b), cell_tile(b)}
                self.path_tiles -= gone
                changed |= gone
            del self.path[i + 1:]
        else:
            self.path.append(new)
            self.path_tiles |= {passage, cell_tile(new)}
        changed |= self.update_optimal()

        for tx, ty in changed:
            self.draw_tile(tx, ty)
        self.won = self.player == self.goal
        self.draw_status()

    def undo(self):
        """Step back along the current path (same as walking back; works after a win)."""
        if len(self.path) < 2:
            return
        self.step_to(self.path[-2])

    def restart(self):
        """Send the player back to the start of the same maze, clearing moves and trail."""
        self.reset_player()
        self.draw_all()

    def toggle_trail(self):
        self.show_trail = not self.show_trail
        self.draw_all()

    def toggle_optimal(self):
        """Show or hide the shortest route from the player to the exit."""
        self.show_optimal = not self.show_optimal
        for tx, ty in self.update_optimal():
            self.draw_tile(tx, ty)
        self.draw_status()

    def run(self):
        t = self.term
        self.draw_all()
        while True:
            key = t.inkey()
            name = key.name if key.is_sequence else key.lower()
            if name == "q":
                return
            if name == "KEY_ENTER":
                self.next_level()  # does nothing until the maze is solved
            elif name == "n":
                self.new_maze()  # same level, different maze
                self.draw_all()
            elif name == "r":
                self.restart()
            elif name == "z":
                self.undo()
            elif name == "b":
                self.toggle_trail()
            elif name == "o":
                self.toggle_optimal()
            elif name in KEYMAP and not self.won:
                self.try_move(*KEYMAP[name])


def main():
    parser = argparse.ArgumentParser(description="Terminal maze game")
    parser.add_argument("--seed", type=int, help="random seed for reproducible mazes")
    parser.add_argument("--level", type=int, default=1,
                        help="starting level (default 1); higher levels are bigger mazes")
    args = parser.parse_args()
    if args.level < 1:
        parser.error("--level must be 1 or more")

    term = Terminal()
    rng = random.Random(args.seed)
    with term.fullscreen(), term.cbreak(), term.hidden_cursor():
        Game(term, rng, args.level).run()


if __name__ == "__main__":
    sys.exit(main())
