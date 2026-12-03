# Five-minute live demo run sheet

**Scope:** demonstrate the intended workflow, not recognition accuracy. No real glove recordings exist yet. Use a harmless test call and a window with no unsaved work. Human participation, if any, is limited to healthy volunteers; this is not a clinical demonstration.

| Time | Run of show |
|---|---|
| 0:00-0:20 | Introduce the glove, ESP32, sensors, and laptop. Meet is already open with the virtual microphone selected. |
| 0:20-0:50 | In the app, calibrate open hand and fist. Hold each pose for the prompted capture; explain that calibration is per user. |
| 0:50-2:40 | Teach `idle` first, then three gestures: a phrase gesture (`hello`), a scroll gesture (`scroll-down`), and a risky gesture (`close-window`). Record the prompted five examples for each; review the conflict warning and keep the candidate. Confirm that the risky action is mapped to require confirmation. |
| 2:40-3:40 | Enter live mode. Perform the phrase gesture and show the phrase being spoken into the Meet call through BlackHole (Mac) or VB-CABLE (Windows). Point out the accepted/rejected status and debounce behavior. |
| 3:40-4:10 | Perform the scroll gesture and show the page scroll. |
| 4:10-4:50 | Demonstrate the risky action on a harmless empty window: first show the pending confirmation and cancel it; then repeat and use the confirm gesture to close the harmless window. |
| 4:50-5:00 | Close with the status: software checks are passing, but real glove results, latency, and false-activation measurements remain to be collected. |

## Before the audience arrives

- Connect the glove with a USB data cable; close Arduino Serial Monitor.
- Start the app with the intended user profile and serial source.
- Test open/fist calibration and confirm that all five flex sensors move.
- Join a private Meet test call; select BlackHole or VB-CABLE as the microphone and verify another participant can hear the phrase.
- Stage `confirm` and `cancel` gestures in the profile in advance; the live run teaches `idle` plus the three action gestures above.
- Keep an empty, disposable window ready for the confirm demonstration. Do not risk closing a window with unsaved work.
- Ensure `hello`, `scroll-down`, `close-window`, `confirm`, and `cancel` mappings are available.

## Fallbacks

- **Serial or sensor failure:** stop and clearly announce that the glove stream failed. Switch to the fake source only to demonstrate menu/software flow, and say explicitly that the fake readings are synthetic and are not glove results.
- **Virtual microphone failure:** use the configured speakers or print mode to show the phrase action. State that speech into the real call has not been demonstrated in that run; do not describe the fallback as call routing.
- **Recognition conflict or rejection:** show the nearest label, confidence, and rejection reason. Re-teach only if time permits; otherwise continue with the already prepared safe phrase gesture.
- **Risky action does not confirm:** cancel the pending action and explain the timeout/cancel safety behavior. Do not bypass confirmation.
- **Time is running short:** prioritize calibration, one phrase in the call, scroll, and a pending risky action that is cancelled. Clearly state which planned steps were skipped.
