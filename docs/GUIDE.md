User guide
Voice
Button or `Ctrl+Shift+M`: press briefly to switch recording on or off, or hold it while you speak.
Hands-free: three dots > Hands-free. Start every command with "Prime".
Several commands: "Open YouTube and then turn it up". "After that ..." waits until everything before is done.
A command starts when the sentence is finished. If it sounds cut off ("Open the ..."), Prime waits for the rest and otherwise does nothing.
"Stop", "Wait" and "Cancel" work without "Prime" while something is running.
Status display
Display	Meaning
Dot breathes slowly	ready
Green wave	it hears you
Blue wave	Gemini is speaking
Light moves around the border	the AI is working
Small bar next to "Running: ..."	background job, your mouse is free
Flash green / orange / red	done / error / stopped
Dot pulses orange	waiting for your approval
Turn animations off under three dots > Animations. In game mode and with full-screen games they slow down by themselves.
Who does what
Without AI: programs, websites, search, volume, music, notes.
Without AI: buttons it has found before and labels it can read.
Local model (Turbo or Ollama): a single simple click.
Claude Sonnet: everything else, such as several steps, browser and menus.
Live screen
Three dots > paste the Gemini key, Enter, then turn on "Live screen (Gemini)". Talk normally and interrupt whenever you like. It turns off after 15 minutes without a word from you. If it cuts you off, raise `SPEECH_PAUSE` in `live_screen.py`.
Games
Turn on the gamepad button and click into the game once.
Three dots > Game profile: rules, playing field, reactions, module.
The button next to the gamepad picks the route:
Think: enter a goal. Claude plans and plays. Uses API credit.
React: image, color or timer reactions, local and free.
Module: a Python program plays.
Auto-Play keeps playing until you press `F9`. It ends by itself after 60 minutes or 600 AI requests.
Your own module
Copy `games/_template.py`, rename it without the underscore and fill in two functions:
`read(image)`: from the image to the game state
`best_move(state)`: from the state to the best move
Modules run with your rights. Only use ones you have read.
Chess and Lichess bot
Choose Stockfish in the menu, click the rook and mark the board once. Enter plays one move, "Auto" the whole game against a computer.
For the Lichess bot you need a new Lichess account without any games. Turning it into a bot account is permanent. Friends then challenge the bot's profile.
Useful settings in `prime_ai.pyw`
Setting	Effect
`VERIFY_TARGET = False`	no second look at targets without a readable label: faster, less accurate
`START_MID_SENTENCE = True`	commands start while you are speaking: faster, less accurate
`ESCALATE = False`	with Ollama, nothing goes to Claude
`VOICE_LANGUAGE`	language for speech recognition. The fixed commands are English
Troubleshooting
Microphone: Windows settings > Privacy > Microphone > allow desktop apps.
Nothing starts: run `py -3.13 prime_ai.pyw` in the command prompt and read the message.
Something went wrong: three dots > Open error log.
