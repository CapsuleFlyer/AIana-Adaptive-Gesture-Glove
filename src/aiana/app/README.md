# Terminal app

From the repository root on macOS/Linux:

```bash
PYTHONPATH=src python -m aiana.app.main --user user01 --source fake --speech print
```

On Windows PowerShell, run `$env:PYTHONPATH="src"` first, then the same command
without `PYTHONPATH=src`. Other sources:

```bash
python -m aiana.app.main --user user01 --source serial --port COM5 --speech mic
python -m aiana.app.main --user user01 --source replay --replay data/raw/user01/hello_001.csv --speech print
```

Keep `PYTHONPATH` set for those commands. Serial auto-detects CP210x when `--port`
is omitted. Replay is finite and returns to the menu at EOF; use an already
calibrated/taught profile. A 100-row replay yields only one live window, so cannot
satisfy three-window debounce. Each new capture/live operation reopens the replay
file; one file cannot supply distinct open/fist calibration or multiple gestures.

Menu:

1. **Calibrate:** countdown, record open and fist for two seconds each. A barely
   moving flex sensor is reported by number. Recalibration asks before clearing
   taught examples, since their normalization scale would otherwise be stale.
2. **Teach:** teach `idle` first using relaxed natural hand movement. Record five
   examples, inspect any conflict warning, then keep/re-teach/discard. Link regular
   gestures to a phrase or one of the configured laptop actions. Teach `confirm`
   and `cancel` too when actions require confirmation. Re-teaching a saved name
   adds examples; delete it first to replace all examples.
3. **List/delete:** see example counts and remove a gesture and its action.
4. **Live:** 100-sample windows, hop 10, resample to 64, normalize and recognize.
   The screen shows the nearest name, confidence and rejection reason. Three
   consecutive accepted windows trigger once per held gesture. A changed/rejected
   gesture rearms it, with a 1.5-second quiet period after every firing. The existing
   dispatcher adds confirmation/cancellation and action cooldown. Ctrl+C returns.
5. **Test speech:** use the selected `mic`, `speakers`, or `print` mode.
0. **Quit.**

For fake live mode, enter a comma-separated sequence; the made-up hand changes
pose every four seconds. Include idle between repeats. Print mode prints speech;
it does **not** disable laptop shortcuts, so use phrase mappings for software demos.

`runtime.py` contains the bounded worker-thread buffer, timeout/error handling,
clip capture, and debouncer. `profile.py` saves `normalizer.pkl`, `recognizer.pkl`,
and a personal `gestures.json` under `saved_models/<user>/`. The first map is copied
from shared config. Only load trusted profiles. `main.py` keeps menu input around
those helpers. App defaults live in the classes; `configs/settings.yaml` is an
older plan and is not loaded by this app.

No hardware, real audio, live-call latency, or false-trigger rate has been verified
by these software tests. USB reconnect is manual (return to the menu and retry).
There is no onset detector; live mode uses continuous overlapping windows.
