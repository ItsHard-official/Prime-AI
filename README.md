# Prime AI

**A floating AI bubble that controls your Windows PC, by text or by voice.**

`v0.1 Beta` · Windows 10/11 · Python 3.13 · MIT

![Status animations of the bubble](docs/demo.gif)

<!-- docs/demo.gif is a rendered preview of the interface. Replace it with your own
     screen recording, and add real screenshots here, e.g. docs/screenshot.png -->

Type "Open YouTube and search for cats", or just say it. Prime looks at the screen, takes one step, checks whether it worked, and carries on. Simple commands run locally without any AI.

## Features

- **Background queue:** say several things in a row. Programs, websites, files and PowerShell run in parallel without your mouse. Mouse tasks run one after the other.
- **Emergency stop:** `F9`, the stop button or the mouse in the top left corner stops everything. Saying "Stop" or "Wait" cancels the running command.
- **Verify loop:** window, spot and label are checked before every click, the result afterwards. After two corrections it stops and tells you what is missing.
- **Asks first:** sending, buying, deleting, trading and file changes need your click. Passwords are never typed.
- **Claude or Ollama:** Claude Sonnet for accuracy, or a local Ollama model.
- **Live screen (optional):** talk to Gemini while it sees your screen. Privacy mode blocks images while a bank, password manager or sign-in page is recognised.
- **Game profiles:** rules, playing field and reactions per game, plus your own Python modules. Profiles for Minecraft and Roblox and a 2048 module are included.
- **Chess:** Stockfish against computer opponents and for analysis, plus an official Lichess bot. It refuses to play against humans in chess mode.
- **Animations:** breathing dot, voice wave, moving light and result flashes show the status at a glance. One menu switch turns them off.

![Ready, listening, thinking, running, done](docs/status.png)

## Requirements

- Windows 10 or 11
- [Python 3.13](https://www.python.org/downloads/windows/)
- A [Claude API key](https://platform.claude.com), or [Ollama](https://ollama.com) with `ollama pull qwen3-vl:8b-instruct`
- Optional: a [Gemini API key](https://aistudio.google.com/apikey) for the live screen, [Stockfish](https://stockfishchess.org/download/) for chess

API usage is billed by the providers to your own account.

## Installation

1. Install the packages in the project folder:
   ```
   py -3.13 -m pip install -r requirements.txt
   ```
2. Copy the template and enter your key in `.env`:
   ```
   copy .env.example .env
   notepad .env
   ```
3. Double-click `start.bat`. The black bubble appears at the bottom of the screen.

Optional, faster text recognition on the graphics card:
```
py -3.13 -m pip uninstall -y onnxruntime
py -3.13 -m pip install --force-reinstall --no-deps onnxruntime-directml
```

## Examples

| Say or type | What happens |
|---|---|
| `Open Notepad` / `Louder` / `Next song` | instantly, without AI |
| `Open Spotify and then turn it up` | both, one after the other |
| `How much disk space do I have left?` | in the background |
| `Click Save` | read on the screen, checked, clicked |
| `After that open Discord` | queued |
| `Stop` | cancels the command and clears the queue |

Voice: microphone button or `Ctrl+Shift+M`. Hands-free mode reacts to "Prime, ...".
More in the [user guide](docs/GUIDE.md).

## Privacy

- Screenshots for a task go to Claude (Anthropic). With the live screen on, screen and microphone go to Gemini (Google).
- With Ollama, difficult steps can still go to Claude if a key is set. Set `ESCALATE = False` in `prime_ai.pyw` to prevent that.
- Keys from `.env` stay in that file. A Gemini key entered in the menu is encrypted with your Windows account.
- Logs and timings stay on your PC in `prime_ai_debug/`. There is no telemetry.

## Status / Known limitations

This is an early beta. Watch what it does and keep `F9` in reach.

- **Typed text can end up in the wrong window** if windows overlap. This is still being observed.
- The English version is new. Command recognition was tested with sample sentences, not with many different voices.
- The AI can misread the screen or click the wrong thing despite the checks.
- Privacy mode goes by program name and window title. A sensitive page with an ordinary title can slip through.
- Commands start about one to two seconds after you finish speaking.
- Games that capture the mouse only support timer reactions.
- Automated play is against the rules of many games and servers. Check them first.

## Contributing

Bug reports are welcome. Please add the matching lines from `prime_ai_debug/errors.log` and remove anything private first.

## License

[MIT](LICENSE) for the code in this repository. Dependencies keep their own licenses. Note that [`chess`](https://pypi.org/project/chess/) (python-chess) and Stockfish are GPL-3.0, and PySide6 is LGPL-3.0/GPL. This matters if you redistribute them bundled with this project.

Not affiliated with Anthropic, Google, Ollama, Lichess or any game mentioned here.
