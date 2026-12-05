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


def shortest_path_len(tiles, start, goal):
    """BFS between two cells; returns number of cell moves, or -1 if unreachable."""
    ch = (len(tiles) - 1) // 2
    cw = (len(tiles[0]) - 1) // 2
    dist = {start: 0}
    q = deque([start])
    while q:
        x, y = q.popleft()
        if (x, y) == goal:
            return dist[(x, y)]
        for dx, dy in DIRS:
            nx, ny = x + dx, y + dy
            if (0 <= nx < cw and 0 <= ny < ch and (nx, ny) not in dist
                    and tiles[2 * y + 1 + dy][2 * x + 1 + dx]):
                dist[(nx, ny)] = dist[(x, y)] + 1
                q.append((nx, ny))
    return -1


# ---------------------------------------------------------------- game

KEYMAP = {
    "KEY_UP": (0, -1), "KEY_DOWN": (0, 1), "KEY_LEFT": (-1, 0), "KEY_RIGHT": (1, 0),
    "w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0),
    "k": (0, -1), "j": (0, 1), "h": (-1, 0), "l": (1, 0),
}


class Game:
    def __init__(self, term, rng):
        self.term = term
        self.rng = rng
        self.new_maze()

    def new_maze(self):
        t = self.term
        self.cw = (t.width // 2 - 1) // 2
        self.ch = (t.height - STATUS_ROWS - 1) // 2
        if self.cw < MIN_CELLS or self.ch < MIN_CELLS:
            raise SystemExit("Terminal too small for a maze — please enlarge it.")
        self.tiles = generate_wilson(self.cw, self.ch, self.rng)
        self.player = (0, 0)
        self.goal = (self.cw - 1, self.ch - 1)
        self.moves = 0
        self.won = False
        self.optimal = shortest_path_len(self.tiles, self.player, self.goal)

    # -- rendering

    def tile_str(self, tx, ty):
        t = self.term
        cell = ((tx - 1) // 2, (ty - 1) // 2) if tx % 2 and ty % 2 else None
        if cell == self.player:
            return t.bright_yellow("██")
        if cell == self.goal:
            return t.bright_green("██")
        if not self.tiles[ty][tx]:
            return t.bright_black("██")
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
            msg = t.bold_bright_green(
                f"Solved in {self.moves} moves (optimal {self.optimal})!") + \
                "   [n] new maze  [q] quit"
        else:
            msg = f"Moves: {t.bold(str(self.moves))}   Optimal: {self.optimal}   " \
                  "[arrows/WASD/hjkl] move  [n] new  [q] quit"
        print(t.move_xy(0, y) + t.clear_eol + msg, end="", flush=True)

    # -- logic

    def try_move(self, dx, dy):
        x, y = self.player
        if not self.tiles[2 * y + 1 + dy][2 * x + 1 + dx]:
            return
        old = self.player
        self.player = (x + dx, y + dy)
        self.moves += 1
        self.draw_tile(2 * old[0] + 1, 2 * old[1] + 1)
        self.draw_tile(2 * self.player[0] + 1, 2 * self.player[1] + 1)
        if self.player == self.goal:
            self.won = True
        self.draw_status()

    def run(self):
        t = self.term
        self.draw_all()
        while True:
            key = t.inkey()
            name = key.name if key.is_sequence else key.lower()
            if name == "q":
                return
            if name == "n":
                self.new_maze()
                self.draw_all()
            elif name in KEYMAP and not self.won:
                self.try_move(*KEYMAP[name])


def main():
    parser = argparse.ArgumentParser(description="Terminal maze game")
    parser.add_argument("--seed", type=int, help="random seed for reproducible mazes")
    args = parser.parse_args()

    term = Terminal()
    rng = random.Random(args.seed)
    with term.fullscreen(), term.cbreak(), term.hidden_cursor():
        Game(term, rng).run()


if __name__ == "__main__":
    sys.exit(main())
