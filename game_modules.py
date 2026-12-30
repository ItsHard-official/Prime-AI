# -*- coding: utf-8 -*-
"""
Game layer for prime_ai.pyw: profiles, reactions and pluggable modules.

    Profile     What applies in this game? Rules, playing field, who thinks, which module.
    Think       Claude plans and decides (runs in prime_ai.pyw, reads the profile).
    React       OpenCV looks at every image and clicks at once. No AI, no internet.
    Module      A separate Python program plays, like Stockfish in chess.

Everything of your own is in the "games" folder next to this file:
    games/<name>.json     a profile, created by the bubble
    games/<name>_1.png    image crops for reactions
    games/<module>.py     a module. Template: games/_template.py

Modules run with the same rights as you. Only use ones you trust.
"""

import importlib.util
import inspect
import json
import re
import sys
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np

FOLDER = Path(__file__).resolve().parent / "games"
sys.modules.setdefault("game_modules", sys.modules[__name__])


class GameError(Exception):
    """This text appears in the bubble as it is."""


# ============================================================================
# ACTIONS: this is what a module returns
# ============================================================================
# x and y go from 0 to 1 across the playing field: click(0.5, 0.5) hits the center.


def key_press(name, duration_s=0.05):
    """name like "left", "right", "up", "down", "space", "enter", "a", "1" ..."""
    return {"do_what": "key_press", "name": name, "duration_s": duration_s}


def click(x, y, button="left"):
    return {"do_what": "click", "x": x, "y": y, "button": button}


def drag(x, y, target_x, target_y):
    return {"do_what": "drag", "x": x, "y": y, "target_x": target_x, "target_y": target_y}


def pause_for(seconds):
    return {"do_what": "wait", "seconds": seconds}


# ============================================================================
# INTERFACE FOR MODULES
# ============================================================================


class GameModule:
    """Base for your own modules. NAME, read() and best_move() are required.

    Flow per move:  wait until the image is still -> read() -> end() -> best_move() -> execute
    """

    NAME = ""  # its name in the menu
    WINDOW_WORDS = ()  # words in the window title that identify the game
    PAUSE = 0.05  # seconds after every move
    SILENCE_BLOCKS = True  # only read once no animation is running

    # If read() cannot interpret the image, Claude reads it, if both are filled in.
    AI_QUESTION = ""  # e.g. "Read the board, row by row."
    AI_SCHEMA = None  # JSON schema of the answer

    def read(self, image):
        """image = playing field as an OpenCV image (BGR). Returns the game state, None = not recognised."""
        return None

    def from_ai(self, data):
        """Turns Claude's answer into the same game state as read()."""
        return None

    def end(self, state):
        """Text like "Won" if the game is over, otherwise ""."""
        return ""

    def best_move(self, state):
        """The best move: one action or a list of them, see key_press() and click()."""
        raise NotImplementedError

    def ineffective(self, state):
        """Nothing changed after the move. The module can replan here."""

    def describe(self, state):
        """Short text for the bubble, e.g. the score."""
        return ""


def module_files():
    return sorted(p for p in FOLDER.glob("*.py") if not p.name.startswith("_"))


def _module_class(path):
    """Loads the file fresh every time: changes apply at once, without a restart."""
    try:
        spec = importlib.util.spec_from_file_location(f"games_{path.stem}", path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    except Exception as e:
        raise GameError(f"{path.name} has an error. {error_line(e, path)}") from e
    for k in vars(m).values():
        if inspect.isclass(k) and issubclass(k, GameModule) and k is not GameModule and k.NAME:
            return k
    raise GameError(f"{path.name}: a class that inherits from GameModule and sets NAME is missing.")


def error_line(e, path=None):
    if isinstance(e, SyntaxError):
        return f"Line {e.lineno}: {e.msg}"
    lines = [
        f
        for f in traceback.extract_tb(e.__traceback__)
        if Path(f.filename).parent == FOLDER or (path and f.filename == str(path))
    ]
    place = f"Line {lines[-1].lineno}: " if lines else ""
    return f"{place}{type(e).__name__}: {e}"


def module():
    """{file name without .py: class}, broken files are listed with their error text."""
    outcome = {}
    for path in module_files():
        try:
            outcome[path.stem] = _module_class(path)
        except GameError as e:
            outcome[path.stem] = str(e)
    return outcome


def start_module(stem):
    path = FOLDER / f"{stem}.py"
    if not path.is_file():
        raise GameError(f"The module games/{stem}.py no longer exists.")
    try:
        return _module_class(path)()
    except GameError:
        raise
    except Exception as e:
        raise GameError(f"{path.name} does not start. {error_line(e, path)}") from e


# ============================================================================
# PROFILES
# ============================================================================

KINDS = {"auto": "Automatic", "3d": "Camera game (3D)", "2d": "Mouse or board game (2D)"}
THINKERS = {
    "auto": "Automatic",
    "fast": "Fast: only the small model",
    "strategy": "Strategy: big model plans, small one plays",
    "thorough": "Thorough: big model for every move",
}


@dataclass
class Profile:
    name: str = ""
    window: list = field(default_factory=list)  # words in the window title
    kind: str = "auto"
    thinker: str = "auto"
    rules: str = ""
    field_px: list = None  # playing field in the window: left, top, width, height, each 0 to 1
    module_name: str = ""  # file name in "games" without .py
    reactions: list = field(default_factory=list)
    reactions_while_thinking: bool = False
    file_path: str = ""  # "" = built in or not saved yet

    def fits(self, title):
        title = title.lower()
        return any(w.lower() in title for w in self.window if w.strip())

    def area(self, window):
        """Playing field in real pixels. window = (left, top, width, height)."""
        l, o, b, h = window
        if not self.field_px:
            return window
        fl, fo, fb, fh = self.field_px
        return round(l + fl * b), round(o + fo * h), max(1, round(fb * b)), max(1, round(fh * h))

    def save(self):
        FOLDER.mkdir(exist_ok=True)
        if not self.file_path:
            stem = (
                re.sub(
                    r"[^a-z0-9]+",
                    "_",
                    self.name.lower().translate(
                        str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
                    ),
                ).strip("_")
                or "game"
            )
            nr, self.file_path = 1, stem
            while (FOLDER / f"{self.file_path}.json").exists():
                nr += 1
                self.file_path = f"{stem}_{nr}"
        data = asdict(self)
        data.pop("file_path")
        new = FOLDER / f"{self.file_path}.json.new"
        new.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        new.replace(FOLDER / f"{self.file_path}.json")

    def delete_later(self):
        if self.file_path:
            (FOLDER / f"{self.file_path}.json").unlink(missing_ok=True)
            for r in self.reactions:
                if r.get("image"):
                    (FOLDER / r["image"]).unlink(missing_ok=True)


MINECRAFT = Profile(
    name="Minecraft",
    window=["Minecraft"],
    kind="3d",
    thinker="strategy",
    rules="""\
- Walking: about 4 blocks per second. For a step up, hold w and space together.
- Mining: at most 4 blocks away, crosshair on the block, hold the left mouse button \
continuously: wood by hand about 3 seconds, dirt about 1 second.
- Order at the start: wood, crafting table, wooden pickaxe, stone, stone tools, food, shelter.
- Build a closed shelter before the first night.
- Close the game menu ("Back to Game") with esc.
- Never dig straight down. Stay away from lava, cliffs and deep water.
- In danger, get some distance first.""",
)


ROBLOX = Profile(
    name="Roblox",
    window=["Roblox"],
    kind="3d",
    thinker="strategy",
    rules="""\
- Walk with w a s d, jump with space, use is often e.
- The camera only turns while the right mouse button is held: combo with button right \
and degrees_x.
- Click buttons on the screen with click, the cursor is visible.
- Buy nothing, spend no Robux, do not confirm windows with offers.""",
)


def profiles_all():
    """Your own profiles first, then the built-in ones. Broken files are skipped."""
    items_list = []
    for path in sorted(FOLDER.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            allowed = {k: v for k, v in data.items() if k in Profile.__dataclass_fields__}
            items_list.append(Profile(**{**allowed, "file_path": path.stem}))
        except (OSError, ValueError, TypeError):
            continue
    return items_list + [MINECRAFT, ROBLOX]


def shorten_title(title):
    """ "2048 - Google Chrome" -> "2048": the browser is not part of the game."""
    t = re.sub(
        r"\s[-–—]\s(?:[^-–—]*\s)?(google chrome|mozilla firefox|firefox|microsoft\W*edge|"
        r"edge|opera( gx)?|brave|vivaldi)\W*$",
        "",
        title,
        flags=re.I,
    )
    return re.split(r"\s[-–—|]\s", t.strip())[0].strip()[:40] or title[:40]


def find_profile(title):
    """Matching profile, otherwise an empty one with name and module if one fits the title."""
    for p in profiles_all():
        if p.fits(title):
            return p
    short = shorten_title(title)
    new = Profile(name=short, window=[short] if short else [])
    for stem, class_name in module().items():
        if not isinstance(class_name, str) and any(
            w.lower() in title.lower() for w in class_name.WINDOW_WORDS
        ):
            new.module_name, new.kind = stem, "2d"
            break
    return new


# ============================================================================
# REACTIONS: fast, local, without AI
# ============================================================================


def save_crop(profile, bgr, field_px, frame):
    """Saves a marked button as a template. field_px, frame = (l, o, b, h) in pixels."""
    l, o, b, h = (round(v) for v in frame)
    part = bgr[o - field_px[1] : o - field_px[1] + h, l - field_px[0] : l - field_px[0] + b]
    if part.shape[0] < 8 or part.shape[1] < 8:
        raise GameError("The crop is too small or outside the playing field.")
    if part.reshape(-1, 3).std(axis=0).max() < 6:
        raise GameError(
            "The crop has only one color. Take something with text or edges, or "
            "create a color reaction instead."
        )
    FOLDER.mkdir(exist_ok=True)
    if not profile.file_path:
        profile.save()
    nr = 1
    while (FOLDER / f"{profile.file_path}_{nr}.png").exists():
        nr += 1
    name = f"{profile.file_path}_{nr}.png"
    # imencode instead of imwrite: imwrite fails on Windows with special characters in the path.
    (FOLDER / name).write_bytes(cv2.imencode(".png", part)[1].tobytes())
    return {"image": name, "field_width": int(field_px[2])}


def shares(field_px, frame):
    l, o, b, h = frame
    return [
        round((l - field_px[0]) / field_px[2], 5),
        round((o - field_px[1]) / field_px[3], 5),
        round(b / field_px[2], 5),
        round(h / field_px[3], 5),
    ]


def halve(bgr):
    """Small, slightly soft gray image: thin text then still fits when shifted by a pixel."""
    h, b = bgr.shape[:2]
    small = cv2.resize(
        cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (b // 2, h // 2), interpolation=cv2.INTER_AREA
    )
    return cv2.GaussianBlur(small, (3, 3), 0)


class Reaction:
    """One rule: image there? Color there? Time up? Then click or press at once."""

    def __init__(self, data, field_size):
        self.name = data.get("name") or "Reaction"
        self.kind, self.do_what = data["kind"], data.get("do_what") or "click"
        self.pause = max(0.03, float(data.get("pause") or 0.3))
        self.last_time, self.amount = 0.0, 0
        self.area, self.color = data.get("area"), data.get("color")
        self.limit_value = float(data.get("limit_value") or 0.9)
        self.place = None  # the image was here last time
        if self.kind == "image":
            path = FOLDER / str(data.get("image"))
            try:
                template = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
            except OSError as e:
                raise GameError(f"The image {self.name} for “{path.name}.") from e
            f = field_size[0] / (data.get("field_width") or field_size[0])
            if abs(f - 1) > 0.01:  # the game window is bigger or smaller today
                template = cv2.resize(template, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
            self.occupied = template
            self.small = halve(template)

    def check(self, bgr, now_ts, small):
        """(x, y) in pixels in the playing field if there is something to do now, otherwise None."""
        if now_ts - self.last_time < self.pause:
            return None
        h, b = bgr.shape[:2]
        if self.kind == "image":
            return self._find_image(bgr, small())
        l, o, fb, fh = self.area or (0, 0, 1, 1)
        center = int((l + fb / 2) * b), int((o + fh / 2) * h)
        if self.kind == "color":
            field_px = bgr[
                int(o * h) : max(int(o * h) + 1, int((o + fh) * h)),
                int(l * b) : max(int(l * b) + 1, int((l + fb) * b)),
            ]
            if np.abs(field_px.reshape(-1, 3).mean(axis=0) - self.color).max() > 22:
                return None
        return center

    def _find_image(self, bgr, gray):
        vh, vb = self.occupied.shape[:2]
        if vh > bgr.shape[0] or vb > bgr.shape[1]:
            return None
        if self.place:  # usually it is still where it just was
            x, y = self.place
            patch = bgr[y : y + vh, x : x + vb]
            if patch.shape == self.occupied.shape and self._same(patch):
                return x + vb // 2, y + vh // 2
        if self.small.shape[0] > gray.shape[0] or self.small.shape[1] > gray.shape[1]:
            return None
        matches = cv2.matchTemplate(gray, self.small, cv2.TM_CCOEFF_NORMED)
        kh, kb = self.small.shape
        # Several candidates: the best one may be a lookalike in another color.
        for _ in range(8):
            _, score, _, (x, y) = cv2.minMaxLoc(matches)
            if score < self.limit_value - 0.35:
                return None
            # Measure exactly: full resolution and color. A gray button is not a green one.
            x0, y0 = max(0, 2 * x - 3), max(0, 2 * y - 3)
            environment = bgr[y0 : y0 + vh + 7, x0 : x0 + vb + 7]
            if environment.shape[0] >= vh and environment.shape[1] >= vb:
                fine = cv2.matchTemplate(environment, self.occupied, cv2.TM_CCOEFF_NORMED)
                _, _, _, (dx, dy) = cv2.minMaxLoc(fine)
                fx, fy = x0 + dx, y0 + dy
                if self._same(bgr[fy : fy + vh, fx : fx + vb]):
                    self.place = fx, fy
                    return fx + vb // 2, fy + vh // 2
            matches[max(0, y - kh // 2) : y + kh // 2 + 1, max(0, x - kb // 2) : x + kb // 2 + 1] = -1
        return None

    def _same(self, patch):
        if (
            np.abs(patch.reshape(-1, 3).mean(axis=0) - self.occupied.reshape(-1, 3).mean(axis=0)).max()
            > 18
        ):
            return False
        return (
            float(cv2.matchTemplate(patch, self.occupied, cv2.TM_CCOEFF_NORMED)[0, 0])
            >= self.limit_value
        )


def load_reactions(profile, field_size):
    return [Reaction(r, field_size) for r in profile.reactions if r.get("on", True)]


class ReactionRunner:
    """Checks all rules on every new image. At most one action per pass."""

    def __init__(self, reactions, execute):
        self.reactions, self.execute = reactions, execute
        self.amount, self.ms = 0, 0.0

    def step(self, image):
        """image = (number, BGR, (left, top, width, height), capture time)"""
        _, bgr, (l, o, _, _), _ = image
        began, gray = time.perf_counter(), None

        def small():
            nonlocal gray
            if gray is None:
                gray = halve(bgr)
            return gray

        # whoever has waited longest goes first.
        for r in sorted(self.reactions, key=lambda r: r.last_time):
            place = r.check(bgr, began, small)
            if place:
                self.execute(r, l + place[0], o + place[1])
                r.last_time = time.perf_counter()
                r.amount += 1
                self.amount += 1
                self.ms = (r.last_time - began) * 1000
                return r
        return None
