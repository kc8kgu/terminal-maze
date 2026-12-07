#!/usr/bin/env python3
# /// script
# requires-python = ">=3.8"
# dependencies = ["blessed"]
# ///
"""Terminal maze game: Wilson's-algorithm mazes, block-character rendering, turn-based."""

import argparse
import json
import os
import random
import sys
import time
from collections import Counter, deque
from pathlib import Path

from blessed import Terminal

DIRS = [(0, -1), (1, 0), (0, 1), (-1, 0)]
STATUS_ROWS = 5
MIN_CELLS = 5
LEVEL1_SIZE = (8, 5)    # maze size in cells (width, height) at level 1
LEVEL_GROWTH = (4, 2)   # cells added per level, until the maze fills the terminal
LOOP_START = 0.50       # share of dead ends opened into loops at level 1
LOOP_DROP = 0.05        # taken off per level, so mazes are perfect from level 11
FOG_RADIUS = 2         # fog: cells within this many straight steps (a diamond,
                        # through walls) are revealed around each cell stood on
CELL_W = 2           # screen width of cell columns (odd tx); wall columns are 1
WIN_PAUSE = 0.5        # seconds after a win when keys are ignored, so key-repeat
                        # doesn't skip the win screen
MAZES_PER_LEVEL = 5    # mazes to solve, all the same size, before the level goes up
SCORES_FILE = Path(__file__).with_name("high-scores.json")  # best steps, kept between games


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


def braid(tiles, fraction, rng):
    """Add loops by opening one extra wall at a share of the dead ends (in place)."""
    ch = (len(tiles) - 1) // 2
    cw = (len(tiles[0]) - 1) // 2

    def exits(x, y):
        return sum(tiles[2 * y + 1 + dy][2 * x + 1 + dx] for dx, dy in DIRS
                   if 0 <= x + dx < cw and 0 <= y + dy < ch)

    dead_ends = [(x, y) for y in range(ch) for x in range(cw) if exits(x, y) == 1]
    rng.shuffle(dead_ends)
    for x, y in dead_ends[:round(len(dead_ends) * fraction)]:
        if exits(x, y) != 1:
            continue  # already opened by an earlier dead end
        walls = [(dx, dy) for dx, dy in DIRS
                 if 0 <= x + dx < cw and 0 <= y + dy < ch
                 and not tiles[2 * y + 1 + dy][2 * x + 1 + dx]]
        # Prefer joining two dead ends: removes both with one opening.
        best = [d for d in walls if exits(x + d[0], y + d[1]) == 1] or walls
        dx, dy = rng.choice(best)
        tiles[2 * y + 1 + dy][2 * x + 1 + dx] = True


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
}


# Box-drawing glyph for a wall tile, keyed by which neighbours are also walls:
# (up, right, down, left).
WALL_GLYPHS = {
    (False, False, False, False): "·",
    (True, False, False, False): "╵", (False, True, False, False): "╶",
    (False, False, True, False): "╷", (False, False, False, True): "╴",
    (True, False, True, False): "│", (False, True, False, True): "─",
    (False, True, True, False): "┌", (False, False, True, True): "┐",
    (True, True, False, False): "└", (True, False, False, True): "┘",
    (True, True, True, False): "├", (True, False, True, True): "┤",
    (False, True, True, True): "┬", (True, True, False, True): "┴",
    (True, True, True, True): "┼",
}


def tile_width(tx):
    """Screen width of tile column tx: 1 for wall columns, CELL_W for cell columns."""
    return CELL_W if tx % 2 else 1


def tile_col(tx):
    """Screen column of tile column tx, relative to the maze's left edge."""
    return (tx + 1) // 2 + (tx // 2) * CELL_W


def cell_tile(cell):
    """Tile coordinates (tx, ty) of a cell."""
    return 2 * cell[0] + 1, 2 * cell[1] + 1


def passage_tile(a, b):
    """Tile coordinates of the passage between two adjacent cells."""
    return a[0] + b[0] + 1, a[1] + b[1] + 1


# ---------------------------------------------------------------- high scores

class HighScores:
    """Fewest steps per maze number and per level total, saved as JSON.

    Records are keyed by level and maze size ("3:16x9"), since a level's size
    depends on the window it was played in. Each key holds "mazes" (maze number,
    as a string, to fewest steps) and "total" (fewest steps for all the level's
    mazes). A missing or unreadable file starts empty; a failed save is ignored,
    so the game never stops over its scores file.
    """

    def __init__(self, path):
        self.path = Path(path) if path else None
        self.data = {}
        if self.path and self.path.exists():
            try:
                with open(self.path, encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("levels"), dict):
                    self.data = data["levels"]
            except (OSError, ValueError):
                pass

    @staticmethod
    def key(level, size):
        return f"{level}:{size[0]}x{size[1]}"

    def _entry(self, level, size):
        entry = self.data.get(self.key(level, size))
        return entry if isinstance(entry, dict) else {}

    def maze_best(self, level, size, maze_no):
        best = self._entry(level, size).get("mazes", {}).get(str(maze_no))
        return best if isinstance(best, int) else None

    def level_best(self, level, size):
        best = self._entry(level, size).get("total")
        return best if isinstance(best, int) else None

    def record_maze(self, level, size, maze_no, steps):
        """Store steps if they beat the best for this maze number; True if they did."""
        best = self.maze_best(level, size, maze_no)
        if best is not None and steps >= best:
            return False
        entry = self.data.setdefault(self.key(level, size), {})
        entry.setdefault("mazes", {})[str(maze_no)] = steps
        self.save()
        return True

    def record_level(self, level, size, total):
        """Store a level total if it beats the best; True if it did."""
        best = self.level_best(level, size)
        if best is not None and total >= best:
            return False
        self.data.setdefault(self.key(level, size), {})["total"] = total
        self.save()
        return True

    def save(self):
        if not self.path:
            return
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "levels": self.data}, f, indent=2, sort_keys=True)
            os.replace(tmp, self.path)
        except OSError:
            pass


class Game:
    def __init__(self, term, rng, level=1, scores_path=SCORES_FILE):
        self.term = term
        self.rng = rng
        self.level = level
        self.scores = HighScores(scores_path)
        self.show_trail = True
        self.show_optimal = False
        self.show_line_walls = True
        self.loops = True  # add loops to new mazes; toggled with p, applies from next maze
        self.fog = True    # hide what the player hasn't seen yet; toggled with f
        # Screen state, set by draw_all: the terminal size it drew for, and whether
        # the maze didn't fit (the too-small message is showing instead).
        self.screen_size = None
        self.paused = False
        self.start_level()

    def loop_fraction(self):
        """Share of dead ends opened into loops at the current level."""
        return max(0.0, LOOP_START - LOOP_DROP * (self.level - 1))

    def max_cells(self):
        """Largest maze in cells (width, height) that fits the terminal right now.

        The width cap depends on the wall style: line walls take CELL_W + 1
        columns per cell plus 1, block walls 4 per cell plus 2.
        """
        t = self.term
        if self.show_line_walls:
            max_cw = (t.width - 1) // (CELL_W + 1)
        else:
            max_cw = (t.width - 2) // 4
        max_ch = (t.height - STATUS_ROWS - 1) // 2
        return max_cw, max_ch

    def maze_size(self):
        """Maze size in cells for the current level, capped by the terminal size."""
        max_cw, max_ch = self.max_cells()
        if max_cw < MIN_CELLS or max_ch < MIN_CELLS:
            raise SystemExit("Terminal too small for a maze — please enlarge it.")
        grow = self.level - 1
        return (min(max_cw, LEVEL1_SIZE[0] + LEVEL_GROWTH[0] * grow),
                min(max_ch, LEVEL1_SIZE[1] + LEVEL_GROWTH[1] * grow))

    def start_level(self):
        """Start maze 1 of the current level, fixing the size for all its mazes.

        Level state lives here: the maze number, the size every maze in the level
        uses (taken from the window now), the steps of each maze solved so far,
        and whether the level total can still count as a record.
        """
        self.maze_no = 1
        self.level_size = self.maze_size()
        self.level_steps = []
        self.level_counts = True
        self.new_maze()

    def resize_level(self):
        """Refit the level's size to the window (n while paused), from the next maze on.

        Mazes in a level should all be the same size, so the level total stops
        counting as a record once a solved maze had the old size.
        """
        self.level_size = self.maze_size()
        if self.level_steps:
            self.level_counts = False
        self.new_maze()

    def new_maze(self):
        """Generate a fresh maze for the current level and maze number."""
        self.cw, self.ch = self.level_size
        self.tiles = generate_wilson(self.cw, self.ch, self.rng)
        self.has_loops = self.loops
        if self.loops:
            braid(self.tiles, self.loop_fraction(), self.rng)
        self.start = (0, 0)
        self.goal = (self.cw - 1, self.ch - 1)
        self._centre()
        # Wall-clock timer for this maze: kept across restarts, frozen at the first win.
        self.started_at = time.monotonic()
        self.solved_at = None
        self.reset_player()
        self.optimal = shortest_path_len(self.tiles, self.start, self.goal)

    def elapsed(self):
        """Seconds spent on this maze, as whole seconds."""
        end = self.solved_at if self.solved_at is not None else time.monotonic()
        return int(end - self.started_at)

    def time_str(self):
        m, s = divmod(self.elapsed(), 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"

    def next_level(self):
        """After a win: the next maze in the level, or the next level after the last."""
        if not self.won:
            return
        if self.maze_no < MAZES_PER_LEVEL:
            self.maze_no += 1
            self.new_maze()
        else:
            self.level += 1
            self.start_level()
        self.draw_all()

    def record_win(self):
        """Score a first win: maze best, and the level total after the last maze.

        Wins that used help (the route from o or h) are not records, and make the
        level total not count either. Sets win_notes for the win screen.
        """
        size = (self.cw, self.ch)
        self.level_steps.append(self.steps)
        self.new_maze_best = False
        self.new_level_best = False
        if self.assisted:
            self.level_counts = False
        else:
            self.new_maze_best = self.scores.record_maze(
                self.level, size, self.maze_no, self.steps)
        if self.maze_no == MAZES_PER_LEVEL and self.level_counts:
            self.new_level_best = self.scores.record_level(
                self.level, size, sum(self.level_steps))

    def reset_player(self):
        self.player = self.start
        self.won = False
        self.undos = 0
        # Walk history: every cell the player has stood on, in order, with repeats.
        # Only undo shortens it.
        self.history = [self.start]
        # Trail: how many times each tile (cells and passages) has been walked over,
        # so undo can erase a tile only when no other step covers it.
        self.trail = Counter({cell_tile(self.start): 1})
        # Optimal route from the player to the exit, shown when show_optimal is on.
        self.optimal_tiles = set()
        self.hint_until = None
        # Fog of war: tiles the player has had a line of sight to. Only grows
        # during a run (undo doesn't hide anything again).
        self.seen = set()
        # Help used this run (the route from o or h): the win won't count as a record.
        self.assisted = self.show_optimal
        self.new_maze_best = False   # set by record_win, for the win screen
        self.new_level_best = False
        self.reveal(self.start)
        self.update_optimal()

    def reveal(self, cell):
        """Mark what is visible from cell as seen; return the tiles to redraw.

        From cell the player sees straight along each open corridor until a
        wall, and every cell within FOG_RADIUS straight steps (a diamond, seen
        through walls), plus the 3x3 block of tiles (walls and corner posts)
        around every cell seen. The returned set also holds the neighbours of new tiles,
        since a line-wall glyph depends on which neighbouring walls are seen.
        """
        tw, th = len(self.tiles[0]), len(self.tiles)
        new = set()

        def look(c):
            cx, cy = cell_tile(c)
            for ty in range(cy - 1, cy + 2):
                for tx in range(cx - 1, cx + 2):
                    if (tx, ty) not in self.seen:
                        self.seen.add((tx, ty))
                        new.add((tx, ty))

        x0, y0 = cell
        for y in range(max(0, y0 - FOG_RADIUS), min(self.ch, y0 + FOG_RADIUS + 1)):
            reach = FOG_RADIUS - abs(y - y0)
            for x in range(max(0, x0 - reach), min(self.cw, x0 + reach + 1)):
                look((x, y))
        for dx, dy in DIRS:
            x, y = cell
            while self.tiles[2 * y + 1 + dy][2 * x + 1 + dx]:
                x, y = x + dx, y + dy
                look((x, y))
        redraw = set(new)
        for tx, ty in new:
            redraw.update((tx + dx, ty + dy) for dx, dy in DIRS)
        return {(tx, ty) for tx, ty in redraw if 0 <= tx < tw and 0 <= ty < th}

    def _hidden(self, tx, ty):
        """True if fog hides this tile (fog lifts after a win)."""
        return self.fog and not self.won and (tx, ty) not in self.seen

    def _hint_active(self):
        return self.hint_until is not None and time.monotonic() < self.hint_until

    def _tile_col(self, tx):
        return tile_col(tx) if self.show_line_walls else tx * 2

    def _tile_width(self, tx):
        return tile_width(tx) if self.show_line_walls else 2

    def _maze_width(self):
        """Screen width of the whole maze in the current wall style."""
        return self._tile_col(len(self.tiles[0]))

    def _centre(self):
        """Set the top-left screen position that centres the maze plus status rows."""
        t = self.term
        self.ox = max(0, (t.width - self._maze_width()) // 2)
        self.oy = max(0, (t.height - len(self.tiles) - STATUS_ROWS) // 2)

    def fits(self):
        """True if the current maze and its status rows fit the terminal."""
        t = self.term
        return (self._maze_width() <= t.width
                and len(self.tiles) + STATUS_ROWS <= t.height)

    def update_optimal(self):
        """Recompute the route to the exit; return the tiles whose look changed.

        Before a win it runs from the player and shows when show_optimal is on.
        After a win it always shows, from the start, so the solved maze shows the
        best route over the trail.
        """
        new = set()
        if self.won or self.show_optimal or self._hint_active():
            origin = self.start if self.won else self.player
            cells = shortest_path(self.tiles, origin, self.goal) or []
            new = {cell_tile(c) for c in cells}
            new |= {passage_tile(a, b) for a, b in zip(cells, cells[1:])}
        changed = self.optimal_tiles ^ new
        self.optimal_tiles = new
        return changed

    @property
    def steps(self):
        """Steps taken, including backtracking; undone steps don't count."""
        return len(self.history) - 1

    # -- rendering

    def tile_str(self, tx, ty):
        t = self.term
        w = self._tile_width(tx)
        cell = ((tx - 1) // 2, (ty - 1) // 2) if tx % 2 and ty % 2 else None
        if cell == self.player:
            return t.bright_white("█" * w)
        if cell == self.goal:
            return t.bright_green("█" * w)
        if (tx, ty) in self.optimal_tiles:
            return t.bright_yellow("▒" * w)  # the route shows through fog
        if self._hidden(tx, ty):
            return " " * w
        if not self.tiles[ty][tx]:
            if self.show_line_walls:
                return self.wall_str(tx, ty)
            return t.bright_black("█" * w)
        if self.show_trail and (tx, ty) in self.trail:
            return t.bright_cyan("▒" * w)
        return " " * w

    def is_wall(self, tx, ty):
        """True for a visible wall tile inside the grid; outside the grid and
        walls hidden by fog count as open, so line walls don't hint at them."""
        return (0 <= ty < len(self.tiles) and 0 <= tx < len(self.tiles[0])
                and not self.tiles[ty][tx] and not self._hidden(tx, ty))

    def wall_str(self, tx, ty):
        """A wall tile as line characters, joined to the neighbouring walls.

        Wall columns are 1 character: just the junction glyph, so vertical lines
        sit centred between cell columns. In cell columns a wall is a horizontal
        segment (its left and right neighbours are always corner posts), drawn
        as a full-width line.
        """
        if tx % 2:
            return "─" * CELL_W
        return WALL_GLYPHS[(self.is_wall(tx, ty - 1), self.is_wall(tx + 1, ty),
                            self.is_wall(tx, ty + 1), self.is_wall(tx - 1, ty))]

    def draw_tile(self, tx, ty):
        print(self.term.move_xy(self.ox + self._tile_col(tx), self.oy + ty)
              + self.tile_str(tx, ty), end="")

    def draw_all(self):
        """Repaint the whole screen, or the too-small message if the maze doesn't fit."""
        t = self.term
        self.screen_size = (t.width, t.height)
        self.paused = not self.fits()
        if self.paused:
            self.draw_too_small()
            return
        out = [t.home + t.clear]
        for ty in range(len(self.tiles)):
            out.append(t.move_xy(self.ox, self.oy + ty) + "".join(
                self.tile_str(tx, ty) for tx in range(len(self.tiles[0]))))
        print("".join(out), end="")
        self.draw_status()

    def can_fit_new_maze(self):
        """True if the terminal is big enough for the smallest maze."""
        return min(self.max_cells()) >= MIN_CELLS

    def draw_too_small(self):
        """Replace the screen with a message while the window is too small."""
        t = self.term
        lines = ["Window too small for this maze",
                 f"(need {self._maze_width()}x{len(self.tiles) + STATUS_ROWS}, "
                 f"have {t.width}x{t.height}).",
                 "Enlarge it to carry on."]
        if not self.won and self.can_fit_new_maze():
            lines.append("[n] new maze that fits  [q] quit")
        else:
            lines.append("[q] quit")
        top = max(0, (t.height - len(lines)) // 2)
        out = [t.home + t.clear]
        for i, text in enumerate(lines):
            out.append(t.move_xy(max(0, (t.width - len(text)) // 2), top + i) + text)
        print("".join(out), end="", flush=True)

    def check_resize(self):
        """Recentre and repaint if the terminal size changed since the last repaint."""
        t = self.term
        if (t.width, t.height) != self.screen_size:
            self._centre()
            self.draw_all()

    def draw_status(self):
        t = self.term
        y = self.oy + len(self.tiles)
        where = f"Level {self.level} maze {self.maze_no}/{MAZES_PER_LEVEL}"
        if self.won:
            info = t.bold_bright_green(f"{where} solved: {self.steps} steps "
                                       f"(optimal {self.optimal}), {self.undos} undos, "
                                       f"time {self.time_str()}!")
        else:
            info = f"{where}   Steps: {t.bold(str(self.steps))}   " \
                   f"Optimal: {self.optimal}   Undos: {self.undos}   " \
                   f"Time: {self.time_str()}"
        scores = self.scores_line()
        if self.won:
            if self.maze_no < MAZES_PER_LEVEL:
                keys1 = "Press any key for the next maze"
            else:
                keys1 = f"Press any key for level {self.level + 1}"
            keys2 = "[q] quit"
        else:
            keys1 = ("[arrows/WASD]  [z] undo  [b] trail  [o] optimal  [v] walls  [h] hint"
                     "  [f] fog")
            loops = f"[p] loops {'on' if self.loops else 'off'}"
            if self.loops != self.has_loops:
                loops += " (next maze)"
            keys2 = f"{loops}  [r] restart  [1] lvl 1  [c] cheat  [n] new  [q] quit"
        out = []
        for row in range(STATUS_ROWS):
            out.append(t.move_xy(0, y + row) + t.clear_eol)
        for text, row in ((info, 1), (scores, 2), (keys1, 3), (keys2, 4)):
            x = max(0, (t.width - t.length(text)) // 2)
            out.append(t.move_xy(x, y + row) + text)
        print("".join(out), end="", flush=True)
        self.shown_time = self.time_str()

    def scores_line(self):
        """Status row 2: this maze's best and the level total, or the win's news."""
        t = self.term
        size = (self.cw, self.ch)
        maze_best = self.scores.maze_best(self.level, size, self.maze_no)
        level_best = self.scores.level_best(self.level, size)
        so_far = sum(self.level_steps)
        last = self.maze_no == MAZES_PER_LEVEL
        if not self.won:
            parts = [f"Maze best: {maze_best if maze_best is not None else '-'}",
                     f"Level so far: {so_far}",
                     f"Level best: {level_best if level_best is not None else '-'}"]
            text = "   ".join(parts)
            if self.assisted:
                text += "  (help: no record)"
            return text
        if self.assisted:
            maze = "Help used, so no maze record"
        elif self.new_maze_best:
            maze = t.bold_bright_yellow("New maze best!")
        else:
            maze = f"Maze best: {maze_best}"
        if not last:
            return f"{maze}   Level so far: {so_far}"
        if not self.level_counts:
            level = f"Level total {so_far} (help or resize: no record)"
        elif self.new_level_best:
            level = t.bold_bright_yellow(f"Level total {so_far}: new level best!")
        else:
            level = f"Level total {so_far} (best {level_best})"
        return f"{maze}   {level}"

    # -- logic

    def try_move(self, dx, dy):
        x, y = self.player
        if not self.tiles[2 * y + 1 + dy][2 * x + 1 + dx]:
            return
        self.step_to((x + dx, y + dy))

    def step_to(self, new):
        """Move one step to an adjacent open cell, adding it to the history and trail."""
        old = self.player
        self.history.append(new)
        walked = (passage_tile(old, new), cell_tile(new))
        self.trail.update(walked)
        self.moved(old, new, walked)

    def undo(self):
        """Take back the last step: it leaves the history, steps and trail."""
        if len(self.history) < 2:
            return
        old = self.history.pop()
        new = self.history[-1]
        walked = (passage_tile(new, old), cell_tile(old))
        self.trail.subtract(walked)
        self.trail += Counter()  # drop tiles no remaining step covers
        self.undos += 1
        self.moved(old, new, walked)

    def moved(self, old, new, walked):
        """Shared tail of step_to and undo: move the player, redraw, check for a win."""
        self.player = new
        self.won = self.player == self.goal  # before update_optimal, which depends on it
        changed = ({cell_tile(old), cell_tile(new), *walked} | self.update_optimal()
                   | self.reveal(new))
        if self.won and self.solved_at is None:
            self.solved_at = time.monotonic()
            self.record_win()
        if self.won and self.fog:
            self.draw_all()  # the fog lifts: show the whole maze
            return
        for tx, ty in changed:
            self.draw_tile(tx, ty)
        self.draw_status()

    def restart(self):
        """Send the player back to the start of the same maze, clearing moves and trail."""
        self.reset_player()
        self.draw_all()

    def toggle_trail(self):
        self.show_trail = not self.show_trail
        self.draw_all()

    def toggle_fog(self):
        self.fog = not self.fog
        self.draw_all()

    def toggle_optimal(self):
        """Show or hide the shortest route from the player to the exit."""
        self.show_optimal = not self.show_optimal
        if self.show_optimal:
            self.assisted = True
        for tx, ty in self.update_optimal():
            self.draw_tile(tx, ty)
        self.draw_status()

    def toggle_loops(self):
        """Switch loops on or off; takes effect from the next maze."""
        self.loops = not self.loops
        self.draw_status()

    def toggle_wall_style(self):
        """Switch between line and block walls; ignored if block walls wouldn't fit."""
        t = self.term
        if self.show_line_walls and len(self.tiles[0]) * 2 > t.width:
            return  # block walls are wider; this maze doesn't fit with them
        self.show_line_walls = not self.show_line_walls
        self._centre()
        self.draw_all()

    def run(self):
        t = self.term
        self.draw_all()
        while True:
            key = t.inkey(timeout=0.2)
            self.check_resize()
            if self.paused:
                # Window too small: only q, or n for a maze sized to fit (not after a win).
                name = key.name if key.is_sequence else key.lower()
                if name == "q":
                    return
                if name == "n" and not self.won and self.can_fit_new_maze():
                    self.resize_level()
                    self.draw_all()
                continue
            if not key:
                if self.hint_until is not None and not self._hint_active():
                    self.hint_until = None
                    for tx, ty in self.update_optimal():
                        self.draw_tile(tx, ty)
                if self.time_str() != self.shown_time:
                    self.draw_status()
                continue
            name = key.name if key.is_sequence else key.lower()
            if name == "q":
                return
            if self.won:
                # Win screen: any other key goes on, once the pause has passed.
                if time.monotonic() - self.solved_at >= WIN_PAUSE:
                    self.next_level()
            elif name == "n":
                self.new_maze()  # same level and maze number, different maze
                self.draw_all()
            elif name == "r":
                self.restart()
            elif name == "z":
                self.undo()
            elif name == "b":
                self.toggle_trail()
            elif name == "f":
                self.toggle_fog()
            elif name == "o":
                self.toggle_optimal()
            elif name == "p":
                self.toggle_loops()
            elif name == "v":
                self.toggle_wall_style()
            elif name == "h":
                self.hint_until = time.monotonic() + 1.0
                self.assisted = True
                for tx, ty in self.update_optimal():
                    self.draw_tile(tx, ty)
            elif name == "1":
                self.level = 1
                self.start_level()
                self.draw_all()
            elif name == "c":
                self.level += 1
                self.start_level()
                self.draw_all()
            elif name in KEYMAP:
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
