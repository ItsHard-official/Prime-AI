# -*- coding: utf-8 -*-
"""
Module for 2048 (play2048.co and clones with the same colors).

Reads the board by its colors and calculates several moves ahead (expectimax). The playing field in
the profile must be exactly the square 4x4 board. If it does not recognise the colors, Claude reads it.
"""

import math
import time

import numpy as np

from game_modules import GameModule, key_press

# tile colors (R, G, B) -> exponent: 1 = 2, 2 = 4, 3 = 8 ...
COLOR_NAMES = {
    0: [(205, 193, 180), (189, 172, 151)],
    1: [(238, 228, 218)],
    2: [(237, 224, 200), (238, 225, 201), (235, 216, 182)],
    3: [(242, 177, 121), (243, 178, 122)],
    4: [(245, 149, 99), (246, 150, 100)],
    5: [(246, 124, 95), (247, 124, 95)],
    6: [(246, 94, 59), (247, 95, 59)],
    7: [(237, 207, 114), (237, 208, 115)],
    8: [(237, 204, 97), (237, 204, 98)],
    9: [(237, 200, 80), (237, 201, 80)],
    10: [(237, 197, 63)],
    11: [(237, 194, 46)],
    12: [(60, 58, 50)],
}
_TABLES = np.array([f for items_list in COLOR_NAMES.values() for f in items_list], np.float32)
_VALUE = [w for w, items_list in COLOR_NAMES.items() for _ in items_list]
DIRECTIONS = ("left", "right", "up", "down")


# --- Calculating: a board is a number of 16 hex digits, a row has 65536 possibilities ---


def _slide_left(line):
    z = [w for w in line if w]
    new, i = [], 0
    while i < len(z):
        if i + 1 < len(z) and z[i] == z[i + 1]:
            new.append(min(15, z[i] + 1))
            i += 2
        else:
            new.append(z[i])
            i += 1
    return new + [0] * (4 - len(new))


def _score(z):
    """Empty cells, possible merges and sorted rows are good."""
    total_sum = sum(w**3.5 for w in z)
    empty = z.count(0)
    pairs = sum(1 for a, b in zip(z, z[1:]) if a and a == b)
    up_to = sum(max(0, a**4 - b**4) for a, b in zip(z, z[1:]))
    ab = sum(max(0, b**4 - a**4) for a, b in zip(z, z[1:]))
    return 200000 + 270 * empty + 700 * pairs - 47 * min(up_to, ab) - 11 * total_sum


LEFT_MOVE, RIGHT_MOVE, MIN_SCORE = [0] * 65536, [0] * 65536, [0.0] * 65536


def _tables():
    for n in range(65536):
        z = [(n >> s) & 15 for s in (12, 8, 4, 0)]
        l, r = _slide_left(z), _slide_left(z[::-1])[::-1]
        LEFT_MOVE[n] = l[0] << 12 | l[1] << 8 | l[2] << 4 | l[3]
        RIGHT_MOVE[n] = r[0] << 12 | r[1] << 8 | r[2] << 4 | r[3]
        MIN_SCORE[n] = _score(z)


def _turn(z):
    """Rows become columns."""
    a, b, c, d = z
    return tuple(
        (a >> s & 15) << 12 | (b >> s & 15) << 8 | (c >> s & 15) << 4 | (d >> s & 15)
        for s in (12, 8, 4, 0)
    )


def _shift_left(z, direction):
    if direction == "left":
        return tuple(LEFT_MOVE[x] for x in z)
    if direction == "right":
        return tuple(RIGHT_MOVE[x] for x in z)
    t = LEFT_MOVE if direction == "up" else RIGHT_MOVE
    return _turn(tuple(t[x] for x in _turn(z)))


class Game2048(GameModule):
    NAME = "2048"
    WINDOW_WORDS = ("2048",)
    PAUSE = 0.03
    THINK_TIME = 0.12  # seconds per move. More = stronger, but slower
    AI_QUESTION = (
        "The image shows a 2048 board with 4 rows and 4 columns. Read the numbers, "
        "row by row from the top, left to right in each row. Empty cells are 0."
    )
    AI_SCHEMA = {
        "type": "object",
        "properties": {
            "lines": {"type": "array", "items": {"type": "array", "items": {"type": "integer"}}}
        },
        "required": ["lines"],
        "additionalProperties": False,
    }

    def __init__(self):
        if not MIN_SCORE[0]:
            _tables()
        self.locked, self.last = set(), ""

    # --- Seeing -----------------------------------------------------------------

    def read(self, image):
        h, b = image.shape[:2]
        if not 0.85 < b / h < 1.18:
            return None
        board = []
        for line in range(4):
            value = 0
            for column in range(4):
                # there is never a digit at the top left of a tile.
                x, y = (column + 0.24) * b / 4, (line + 0.24) * h / 4
                r = max(1, b // 160)
                field_px = image[int(y) - r : int(y) + r + 1, int(x) - r : int(x) + r + 1]
                rgb = np.median(field_px.reshape(-1, 3), axis=0)[::-1]
                spacing = np.abs(_TABLES - rgb).max(axis=1)
                i = int(spacing.argmin())
                if spacing[i] > 7:
                    return None
                value = value << 4 | _VALUE[i]
            board.append(value)
        return tuple(board) if any(board) else None

    def from_ai(self, data):
        lines = data["lines"]
        if len(lines) != 4 or any(len(z) != 4 for z in lines):
            return None
        values_now = [[0 if w < 2 else min(15, round(math.log2(w))) for w in z] for z in lines]
        return tuple(a << 12 | b << 8 | c << 4 | d for a, b, c, d in values_now)

    # --- Thinking ----------------------------------------------------------------

    def end(self, state):
        if any(_shift_left(state, r) != state for r in DIRECTIONS):
            return ""
        return f"No move possible, highest tile {self._highest(state)}"

    def best_move(self, state):
        self.until = time.perf_counter() + self.THINK_TIME
        self.marker_key = {}
        best_entry = ""
        # First shallow, then deeper while there is time. The last completed pass counts.
        for depth_left in range(1, 7):
            choice = self._choose(state, depth_left)
            if choice is None:
                break
            best_entry = choice
        self.last = best_entry
        return key_press(best_entry)

    def ineffective(self, state):
        self.locked.add((state, self.last))

    def _choose(self, state, depth_left):
        best, choice = -1e18, None
        for r in DIRECTIONS:
            new = _shift_left(state, r)
            if new == state or (state, r) in self.locked:
                continue
            value = self._chance_node(new, depth_left, 1.0)
            if value is None:
                # shallow must always yield something
                return None if depth_left > 1 else (choice or r)
            if value > best:
                best, choice = value, r
        if choice is None:
            self.locked.clear()
            return next(r for r in DIRECTIONS if _shift_left(state, r) != state)
        return choice

    def _chance_node(self, z, depth_left, chance):
        """Average over all spots where a new tile can appear."""
        if depth_left == 0 or chance < 0.002:
            return sum(MIN_SCORE[x] for x in z) + sum(MIN_SCORE[x] for x in _turn(z))
        if (old := self.marker_key.get((z, depth_left))) is not None:
            return old
        if time.perf_counter() > self.until:
            return None
        empties = [(i, s) for i in range(4) for s in (12, 8, 4, 0) if not z[i] >> s & 15]
        total_sum, chance = 0.0, chance / len(empties)
        for i, s in empties:
            for value, share in ((1, 0.9), (2, 0.1)):
                new = z[:i] + (z[i] | value << s,) + z[i + 1 :]
                best = 0.0
                for r in DIRECTIONS:
                    afterwards = _shift_left(new, r)
                    if afterwards != new:
                        w = self._chance_node(afterwards, depth_left - 1, chance * share)
                        if w is None:
                            return None
                        best = max(best, w)
                total_sum += share * best
        total_sum /= len(empties)
        self.marker_key[z, depth_left] = total_sum
        return total_sum

    @staticmethod
    def _highest(state):
        return 2 ** max(x >> s & 15 for x in state for s in (12, 8, 4, 0))

    def describe(self, state):
        return f"highest tile {self._highest(state)}"
