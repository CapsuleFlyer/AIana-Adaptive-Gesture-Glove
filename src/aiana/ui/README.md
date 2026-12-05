# AIana signal studio (work in progress)

Launch from the repository root:

```sh
python -m pip install -r requirements.txt
PYTHONPATH=src python -m aiana.ui --source fake --user user01
```

For hardware use `--source serial --port COM5` (or the macOS device path).
The server binds to 127.0.0.1:8765 and opens a browser. Fake samples are invented;
they demonstrate software behavior, not recognition accuracy on a real glove.

Home starts open/fist calibration. Monitor shows eleven raw channels with a rolling
five-second history. Train captures seven repetitions after rest and countdown,
writing interface-v1 CSVs to data/raw/<user>. Process normalizes and resamples
recordings to 64 steps, enrolls prototypes, and reports conflict warnings.
Interpret uses the existing Windower, PrototypeRecognizer and Debouncer.
Profiles are saved with the existing profile persistence functions.

The interface uses plain HTML/CSS/JS and canvas. Fonts are optional network assets;
system fallbacks and all operational controls work offline.

## Remaining work

This is an initial implementation, not the completed five-step specification.
Source/user switching, gesture deletion and action editing, speech and laptop
execution, settings, per-repetition redo/discard and drop rejection, pipeline stage
timings, leave-one-out self-tests, top-three candidates, action history, serial
port selection, channel toggles, calibrated timestamps, tilt visualization and
Playwright screenshots are not implemented yet. Monitor plots use raw normalized
axis positions; physical-unit tick labels remain to be added. Calibration reserves
open/fist filenames, so those names are excluded from prototype processing.
