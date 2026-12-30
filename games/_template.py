# -*- coding: utf-8 -*-
"""
TEMPLATE FOR YOUR OWN GAME MODULE

1. Copy this file, e.g. as games/my_game.py (without the underscore at the start).
2. Adjust NAME, WINDOW_WORDS, read() and best_move().
3. In the bubble: gamepad button on, click into the game, three dots > Game profile > choose module.
Changes apply at the module's next start, the bubble does not have to restart.

This example is a mini game: one spot on the field always lights up, and you have to hit it.
"""

import cv2

from game_modules import GameModule, click  # also: key_press, drag, pause_for


class MyGame(GameModule):
    NAME = "My game"
    WINDOW_WORDS = ("My game",)  # is in the window title
    PAUSE = 0.1

    def read(self, image):
        """From the image to the game state. Here: where is the brightest spot?"""
        gray = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (9, 9), 0)
        _, brightness, _, (x, y) = cv2.minMaxLoc(gray)
        if brightness < 200:
            return None  # nothing recognised, look again in a moment
        height_px, width_px = gray.shape
        return x / width_px, y / height_px

    def end(self, state):
        return ""  # e.g. "Won"

    def best_move(self, state):
        """From the game state to the best move. The real cleverness goes here."""
        x, y = state
        return click(x, y)
