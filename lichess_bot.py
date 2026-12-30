# -*- coding: utf-8 -*-
"""
Lichess bot for prime_ai.pyw: friends play officially against your AI on lichess.org.

    Friend challenges the bot ──► bubble asks you once per name ──► Stockfish plays

The account is marked as BOT on Lichess, so every opponent sees that they play against an
engine. The bot uses neither mouse, keyboard nor screen: you can do anything
else meanwhile. If a game is still running when you turn it off, it continues when you turn it on.
"""

import json
import sys
import threading
import time

import chess
import chess.engine
import requests

# ============================================================================
# SETTINGS
# ============================================================================

LICHESS = "https://lichess.org"
TOKEN_PAGE = LICHESS + "/account/oauth/token/create?scopes[]=bot:play&description=Prime"
TEMPOS = ("bullet", "flash", "rapid", "classical")  # not UltraBullet and correspondence
GREETING = "Hi! I am a bot, Stockfish plays here ({strength}). Have fun!"
MAX_THINK_TIME = 5.0  # seconds per move at full strength

# name -> (Stockfish settings, search depth or None, maximum thinking time)
STRENGTHS = {
    "Beginner": ({"Skill Level": 0}, 1, 0.1),
    "Easy": ({"UCI_LimitStrength": True, "UCI_Elo": 1350}, None, 0.3),
    "Medium": ({"UCI_LimitStrength": True, "UCI_Elo": 1700}, None, 0.5),
    "Strong": ({"UCI_LimitStrength": True, "UCI_Elo": 2200}, None, 1.0),
    "Full strength": ({}, None, MAX_THINK_TIME),
}


class BotError(Exception):
    pass


class LichessBot:
    """All callbacks come from background threads.

    on_status(text)         line for the bubble
    on_challenge(id, name)  someone new challenges, answer via reply(id, yes).
                            name "" = the challenge is settled
    on_upgrade(name)        the account is not a bot yet, answer via upgrade(yes)
    on_end(text)            '' = turned off normally
    """

    def __init__(self, on_status, on_challenge, on_upgrade, on_end):
        self.on_status, self.on_challenge = on_status, on_challenge
        self.on_upgrade, self.on_end = on_upgrade, on_end
        self.run = None
        self.name = ""

    @property
    def on(self):
        return self.run is not None

    def launch(self, token, stockfish, strength, friends):
        if not self.run:
            self.run = _Game(self, token, stockfish, strength, friends)
            self.run.thread.start()

    def stop_now(self, reason=""):
        """Allowed from any thread. No move goes out after this."""
        run, self.run = self.run, None
        if run:
            run.end.set()
            run.decided.set()
            self.on_end(reason)

    def reply(self, call_id, yes):
        if self.run:
            threading.Thread(target=self.run.reply, args=(call_id, yes), daemon=True).start()

    def upgrade(self, yes):
        if self.run:
            self.run.may_upgrade = yes
            self.run.decided.set()


class _Game:
    def __init__(self, owner, token, stockfish, strength, friends):
        self.owner, self.stockfish = owner, stockfish
        self.strength = strength if strength in STRENGTHS else "Medium"
        self.friends = {f.lower() for f in friends}
        self.head = {"Authorization": f"Bearer {token}", "Accept-Encoding": "identity"}
        self.end, self.decided = threading.Event(), threading.Event()
        self.may_upgrade = False
        self.me = ""
        self.match = ""  # at most one at a time
        self.lock_obj = threading.Lock()
        self.thread = threading.Thread(target=self._thread, name="Lichess", daemon=True)

    # --- Network ---------------------------------------------------------------

    def _request(self, kind, path, **extra_px):
        """One short request. After a 429 Lichess demands a full minute of pause."""
        for attempt in range(4):
            if self.end.is_set():
                raise BotError("off")
            try:
                r = requests.request(kind, LICHESS + path, headers=self.head, timeout=15, **extra_px)
            except requests.RequestException:
                self.end.wait(0.5 * 2**attempt)
                continue
            if r.status_code == 429:
                self.end.wait(61)
            elif r.status_code >= 500:
                self.end.wait(1 + attempt)
            else:
                return r
        raise BotError("Lichess cannot be reached.")

    def _open_stream(self, path):
        """Lines of an open stream. Lichess sends empty lines as a sign of life."""
        with requests.get(LICHESS + path, headers=self.head, stream=True, timeout=(15, 30)) as r:
            if r.status_code in (401, 403):
                raise BotError("The Lichess token is not valid for bots. Get a new one in the menu.")
            if r.status_code == 429:
                self.end.wait(61)
                return
            r.raise_for_status()
            for line in r.iter_lines():
                if self.end.is_set():
                    return
                if line:
                    yield json.loads(line)

    # --- Account and challenges --------------------------------------------------

    def _thread(self):
        reason = ""
        try:
            self._sign_in()
            pause = 1
            while not self.end.is_set():
                self._show_waiting()
                began = time.monotonic()
                try:
                    for e in self._open_stream("/api/stream/event"):
                        self._event(e)
                except (requests.RequestException, ValueError):
                    pass
                pause = 1 if time.monotonic() - began > 60 else min(30, pause * 2)
                self.end.wait(pause)
        except BotError as e:
            reason = str(e)
        except Exception as e:
            reason = f"Lichess bot aborted: {type(e).__name__}: {e}"
        if self.owner.run is self:
            self.owner.stop_now(reason)

    def _sign_in(self):
        self.owner.on_status("Lichess bot is signing in…")
        r = self._request("GET", "/api/account")
        if r.status_code != 200:
            raise BotError("The Lichess token is invalid. Get a new one in the menu.")
        account = r.json()
        self.me, self.owner.name = account["id"], account["username"]
        if account.get("title") == "BOT":
            return
        if (account.get("count") or {}).get("all"):
            raise BotError(
                f"“{account['username']}” has already played games. Lichess only turns "
                "new accounts without games into bots. Create a separate account for it."
            )
        self.owner.on_upgrade(account["username"])
        self.decided.wait()
        if self.end.is_set() or not self.may_upgrade:
            raise BotError("Lichess bot is off, the account stays normal.")
        r = self._request("POST", "/api/bot/account/upgrade")
        if r.status_code != 200:
            raise BotError(f"Lichess declined the upgrade: {self._message(r)}")

    @staticmethod
    def _message(r):
        try:
            return str(r.json().get("error") or r.status_code)
        except ValueError:
            return str(r.status_code)

    def _show_waiting(self):
        if not self.match:
            self.owner.on_status(f"Bot is waiting: a friend challenges “{self.owner.name}”")

    def _event(self, e):
        kind = e.get("type")
        if kind == "challenge":
            self._challenge(e["challenge"])
        elif kind in ("challengeCanceled", "challengeDeclined"):
            self.owner.on_challenge(e["challenge"]["id"], "")
        elif kind == "gameStart":
            g = e["game"]
            call_id = g.get("gameId") or g.get("id")
            with self.lock_obj:
                if self.match:  # the running one takes priority
                    return
                self.match = call_id
            threading.Thread(
                target=self._play_with_ai, args=(call_id,), name="Lichess game", daemon=True
            ).start()

    def _challenge(self, c):
        who = c.get("challenger") or {}
        if who.get("id") in (None, self.me):
            return
        refusal_note = ""
        if who.get("title") == "BOT":
            refusal_note = "noBot"
        elif (c.get("variant") or {}).get("key") != "standard":
            refusal_note = "standard"
        elif c.get("rated"):  # among friends, unrated
            refusal_note = "casual"
        elif c.get("speed") not in TEMPOS:
            refusal_note = "timeControl"
        elif self.match:
            refusal_note = "later"
        if refusal_note:
            self._request("POST", f"/api/challenge/{c['id']}/decline", json={"reason": refusal_note})
            if refusal_note != "noBot":
                self.owner.on_status(
                    f"{who.get('name')} declined: "
                    + {
                        "standard": "only standard chess",
                        "casual": "only unrated",
                        "timeControl": "this time control does not work",
                        "later": "a game is already running",
                    }[refusal_note]
                )
        elif who["id"] in self.friends:
            self._request("POST", f"/api/challenge/{c['id']}/accept")
        else:
            self.owner.on_challenge(c["id"], who.get("name") or who["id"])

    def reply(self, call_id, yes):
        try:
            if yes:
                r = self._request("POST", f"/api/challenge/{call_id}/accept")
                if r.status_code != 200:
                    self.owner.on_status("The challenge no longer exists")
            else:
                self._request("POST", f"/api/challenge/{call_id}/decline", json={"reason": "generic"})
        except BotError:
            pass

    # --- Game --------------------------------------------------------------------

    def _play_with_ai(self, call_id):
        engine, text = None, ""
        try:
            engine = self._engine()
            for attempt in range(8):  # connection gone: resume the game
                try:
                    text = self._play_match(call_id, engine)
                except (requests.RequestException, ValueError):
                    text = ""
                if text or self.end.wait(min(10, 1 + attempt)):
                    break
        except (BotError, chess.engine.EngineError, OSError) as e:
            text = f"Game aborted: {e}"
        finally:
            if engine:
                try:
                    engine.quit()
                except (chess.engine.EngineError, TimeoutError):
                    engine.close()
            self.match = ""
        if not self.end.is_set():
            self.owner.on_status(text or "The connection to the game is gone")

    def _engine(self):
        extra = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
        engine = chess.engine.SimpleEngine.popen_uci(self.stockfish, **extra)
        values_now = {}
        for name, value in STRENGTHS[self.strength][0].items():
            if o := engine.options.get(name):
                if o.type == "spin":
                    value = max(o.min, min(o.max, value))
                values_now[name] = value
        engine.configure(values_now)
        return engine

    def _play_match(self, call_id, engine):
        """Plays to the end. Returns the result as text, "" = stream broke off."""
        color, opponent, start, dragged = None, "?", None, -1
        for e in self._open_stream(f"/api/bot/game/stream/{call_id}"):
            if e.get("type") == "gameFull":
                color = chess.WHITE if (e["white"].get("id") == self.me) else chess.BLACK
                opponent = e["black" if color else "white"].get("name") or "Opponent"
                fen = e.get("initialFen") or "startpos"
                start = chess.STARTING_FEN if fen == "startpos" else fen
                state = e["state"]
                if len(state["moves"].split()) < 2:
                    self._request(
                        "POST",
                        f"/api/bot/game/{call_id}/chat",
                        json={"room": "player", "text": GREETING.format(strength=self.strength)},
                    )
            elif e.get("type") == "gameState":
                state = e
            else:
                continue  # chat and similar
            if state.get("status") not in ("created", "started"):
                return self._result(state, color, opponent)
            board = chess.Board(start)
            for best_move in state["moves"].split():
                board.push_uci(best_move)
            if board.turn != color or board.is_game_over():
                self.owner.on_status(f"Bot vs. {opponent}: {opponent} is to move")
                continue
            if dragged == board.ply():  # e.g. draw offer, the move is already on its way
                continue
            self.owner.on_status(f"Bot vs. {opponent}: Stockfish is thinking")
            best_move = engine.play(board, self._thinking_time(state, color)).move
            if self.end.is_set():
                return ""
            r = self._request("POST", f"/api/bot/game/{call_id}/move/{best_move.uci()}")
            if r.status_code == 200:
                dragged = board.ply()
        return ""

    def _thinking_time(self, state, color):
        _, depth_left, at_most = STRENGTHS[self.strength]
        clock, plus = (
            (state.get("wtime"), state.get("winc"))
            if color
            else (state.get("btime"), state.get("binc"))
        )
        clock, plus = (clock or 0) / 1000, (plus or 0) / 1000
        time_s = max(0.03, min(at_most, clock / 40 + plus * 0.6, clock / 5))
        return chess.engine.Limit(time=time_s, depth=depth_left)

    @staticmethod
    def _result(state, color, opponent):
        if state["status"] == "aborted":
            return f"Game against {opponent} was aborted"
        winner_color = state.get("winner")
        if not winner_color:
            return f"Draw against {opponent}"
        return (
            f"Your bot won against {opponent}"
            if (winner_color == "white") == color
            else f"{opponent} beat your bot"
        )
