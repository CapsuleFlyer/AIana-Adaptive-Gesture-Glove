# AIana: Adaptive Gesture Glove

> Giving every gesture a voice.

[![CI](https://github.com/CapsuleFlyer/AIana-Adaptive-Gesture-Glove/actions/workflows/ci.yml/badge.svg)](https://github.com/CapsuleFlyer/AIana-Adaptive-Gesture-Glove/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![Board](https://img.shields.io/badge/board-ESP32%2038--pin-informational)
![Sensors](https://img.shields.io/badge/sensors-5%20flex%20%2B%20MPU6050-informational)

A sensor glove that **learns each user's own gestures** and turns them into **speech on live video calls** or **hands-free laptop actions**, built for people with limited speech or mobility.

**Course:** AI2002 Artificial Intelligence, Semester Project, Fall 2026 (FAST-NUCES Islamabad)
**Path:** B (Hardware-based)
**Group #:** `3`
**Members:** `24i-3060`, `24i-3062`, `24i-3081` (yes you guys are just numbers to me :smirk:)

---

## 1. The problem

People with limited speech or mobility (for example ALS, stroke, cerebral palsy, spinal injury) often cannot speak, use a keyboard, or form standard sign language. Fixed sign-language systems fail on their atypical movements, and they usually stop at text on a screen.

**Users:** non-speaking or limited-mobility users, and the people they talk to on video calls (family, doctors, interviewers).

**Our solution:** a glove (5 flex sensors + MPU6050 IMU + ESP32) plus a laptop app. The user teaches the glove their own gestures from a few examples. Each gesture is mapped to either a spoken phrase (played into a video call through a virtual microphone) or a laptop action (scroll, switch tab, play/pause). The example action dictionary can be replaced by taught gestures; no validated ASL starter model ships yet.

**Why ML is needed:** every user moves differently, so a fixed dictionary cannot cover them. A model that adapts from 3-5 examples per gesture is the core of the project.

> Honesty note for the report: volunteer and restricted-movement evaluation still needs real glove recordings. We make no clinical claims.

---

## 2. How it works (pipeline)

```
 GLOVE                         LAPTOP (Python)
 -----                         ---------------
 5 flex sensors  ┐
                 ├─> ESP32 ──> USB serial ──> window (~2 s) ──> resample + normalize
 MPU6050 IMU     ┘   (sample)                                   (per-user calibration)
                                                                      │
                                                                      ▼
                                       8 segment means + channel std (weighted flex/IMU)
                                                                      │
                                                  Euclidean prototype matching (new gestures
                                                  from 3-5 examples) + confidence threshold
                                                                      │
                          conflict checker (at enrollment: "too similar to 'yes'")
                                                                      │
                                                                      ▼
                                              gesture -> personal action map (saved_models/<user>/)
                                                      │                        │
                                                      ▼                        ▼
                                         SPEAK: text-to-speech        LAPTOP ACTION: shortcut
                                         -> virtual mic -> call       (risky ones need a
                                                                       confirm gesture)
```

A proper diagram goes in `docs/architecture/`. Full plan: [`project-flow.md`](project-flow.md).

### Implemented software and remaining checks

| Implemented | Still needs real equipment/data |
|---|---|
| Raw serial, replay and controllable fake sources | Verify flex sensors and IMU streaming |
| Calibration, recording conversion and terminal teaching | Collect real per-user gesture recordings |
| Prototype/kNN recognition and conflict warnings | Choose thresholds and separable gestures |
| kNN/SVM/RF/prototype evaluation and few-shot curves | Measure held-out-person and personalization performance |
| Speech routing and confirmed laptop actions | Verify audio in a real call and real shortcuts |
| Idle/distance/confidence rejection and debounce | Measure live latency and false activations |

There is no neural network in this implementation. Fake data exercises the software;
it does not establish accuracy, accessibility, or clinical suitability.

---

## 3. Start here (check these out first)

| | Resource | Why it matters |
|---|---|---|
| ✩ | [Lexicon Glove (GitHub)](https://github.com/mcbottcher/ENG5220) and its [Neural Network wiki page](https://github.com/mcbottcher/ENG5220/wiki/Neural-Network) | Closest existing project: flex + IMU glove, user-trained custom gestures linked to phrases, spoken output. Shows a sliding 2 s window and a confidence threshold. Records its own data (no external dataset). |
| ✩ | [SignSpeak paper (arXiv 2407.12020)](https://arxiv.org/abs/2407.12020) | Open ASL flex-sensor glove dataset, benchmarks of LSTM/GRU/Transformer models (best 92%). |
| ✩ | [SignSpeak dataset (Harvard Dataverse, CC0)](https://doi.org/10.7910/DVN/ODY7GH) | 7,200 samples, 36 classes (A-Z, 1-10), 5 flex sensors at 36 Hz, 50-80 time steps each. Our reference/baseline data. One 9.8 MB tab-delimited CSV. |
| - | [Enabling hand gesture customization on wrist-worn devices (arXiv 2203.15239)](https://arxiv.org/pdf/2203.15239) | Few-shot gesture adding. Reports accuracy at 1, 3 and 5 examples (55.3%, 83.1%, 87.2%). A benchmark for our own curve. |
| - | [Few-shot learning for motor-impaired users (arXiv 2405.08969)](https://arxiv.org/pdf/2405.08969) | Learning new gestures from few samples from motor-impaired people. Matches our user story. |
| - | [LiveLingo (GitHub)](https://github.com/roirude/LiveLingo) | How to push synthesized speech into Zoom/Meet/Teams through VB-CABLE (virtual mic). |
| - | [GloveTalk (Hackster)](https://www.hackster.io/signspeak/glovetalk-converting-sign-language-to-words-6b86ef) | ESP32 + flex sensors + MPU6050 wiring and starter code. |
| ✩ | [PSL glove with LSTM (MDPI, 2025)](https://www.mdpi.com/2673-4591/118/1/45) | Local prior work (Pakistan Sign Language). Examiners may know it, so we should know how we differ. |

## 4. More resources

**Gloves and gesture recognition**
- [Georgescu ASL glove](https://ocw.cs.pub.ro/courses/pm/prj2025/iotelea/ageorgescu2407): softmax regression on an ESP32, 80% confidence cutoff
- [Vision Voice, Fab Academy 2026](https://fabacademy.org/2026/labs/dgi/students/sonam-tshering/assignments/week17/): standalone ESP32-C3 glove with on-device template capture
- [IEEE Access 2025, PSL glove](https://doi.org/10.1109/ACCESS.2025.3529025): flex + MPU-6050, ten PSL signs
- [NUML Talking Glove](https://numl.edu.pk/department/179/project/154): 13 PSL signs plus an Urdu/English voice switch
- [Goldsmiths PhD thesis on custom-gesture wearables](https://research.gold.ac.uk/id/eprint/31706): per-user classifier from small samples
- [InterpreterGlove (ERCIM News)](https://ercim-news.ercim.eu/en99/ri/interpreterglove-an-assistive-tool-that-can-speak-for-the-deaf-and-deaf-mute): user-defined gesture alphabet
- [Somatic glove (Hackaday)](https://hackaday.io/project/169297-somatic-wearable-control-anywhere): honest write-up of overfitting and poor results while walking
- [Smart wearable hand device with sensor fusion (IEEE Sensors J.)](https://www.academia.edu/37516061/Hand_Device_for_Sign_Language): pressure sensors lifted accuracy from 65.7% to 98.2%
- [PenSLR (Persian)](https://arxiv.org/pdf/2406.16388): glove with IMU + 5 flex sensors and a public dataset repo

**Datasets**
- [SignSpeak dataset](https://doi.org/10.7910/DVN/ODY7GH) (above)
- [Sensor-based ASL glove data, Kaggle mirror](https://baselight.app/u/kaggle/dataset/mouadfiali_sensor_based_american_sign_language_recognition): flex + IMU, reported incomplete, and the mirror may be down

**ESP32 firmware and laptop control**
- [ESP32 BLE Combo (keyboard + mouse)](https://github.com/ServAlex/ESP32-BLE-Combo), [NimBLE variant](https://github.com/A-box1000/ESP32-NimBLE-Combo)
- [Magic Wand: ESP32 + MPU6050 gesture recognition](https://github.com/Sidiment/Magic-Wand)
- [ESP32 + MPU6050 TinyML tutorial](https://shillehtek.com/blogs/news/esp32-mpu6050-gesture-recognition-on-device)

**Speech and the virtual microphone**
- [VoiceConductor](https://pypi.org/project/voiceconductor/): route text-to-speech to a virtual mic with phrase caching
- [text-to-speech-mic](https://www.github.com/maalcjke/text-to-speech-mic)
- [gTTS (supports Urdu, needs internet)](https://github.com/atulkushwaha0112-py/text-to-speech-using-gtts-and-python), [LughaatNLP (Urdu)](https://pypi.org/project/LughaatNLP/1.0.5)

Citation entries for the report live in [`docs/references.md`](docs/references.md).

---

## 5. Repository layout

```
aiana-glove/
├── README.md               <- you are here
├── requirements.txt        <- Python packages
├── configs/                <- gestures.json (gesture -> action), settings.yaml
├── firmware/glove_esp32/   <- ESP32 code (reads sensors, streams to laptop)
├── data/
│   ├── raw/                <- our own glove recordings (one folder per volunteer)
│   ├── processed/          <- cleaned, fixed-length windows
│   └── external/           <- SignSpeak dataset (downloaded)
├── src/aiana/
│   ├── acquisition/        <- read glove stream, cut into windows
│   ├── preprocessing/      <- CSV conversion, resampling, per-user calibration
│   ├── models/             <- weighted features and few-shot prototypes
│   ├── training/           <- reserved; evaluation now lives in scripts/evaluate.py
│   ├── conflict/           <- "this gesture is too similar" checker
│   ├── actions/            <- text-to-speech, virtual mic, laptop actions
│   └── app/                <- main loop + enrollment/training UI
├── notebooks/              <- exploration and experiments
├── saved_models/           <- trained model files
├── results/                <- confusion matrices, plots, metric tables
├── scripts/                <- helper scripts (reader, recorder, baselines, speech test)
├── tests/                  <- tests
├── reference_code/         <- other people's repos cloned for READING only (git-ignored)
├── project-flow.md         <- the plan: roles, interfaces, timeline, risks, task table
└── docs/
    ├── deliverables-checklist.md
    ├── references.md       <- citations
    ├── architecture/       <- pipeline diagram
    ├── wiring/             <- circuit diagram and glove photos
    ├── report/             <- final report
    ├── slides/             <- presentation
    ├── demo/               <- demo script, video link
    └── papers/             <- PDFs of papers we cite
```

Every working folder has a `README.md` giving an overview of the folder: what is in it now and what is planned.

---

## 6. Key dates

| Date | What |
|---|---|
| Dec 6, 2026 | Final submission: one zip per group on GCR |
| Dec 7-9, 2026 | Live demonstrations |

Details and weekly targets: [`project-flow.md`](project-flow.md). Required deliverables: [`docs/deliverables-checklist.md`](docs/deliverables-checklist.md).

---

## 7. Ground rules

- Other projects are **reference only**. We write our own code and cite everything we learn from (the course prohibits copying).
- Every member must be able to explain every part of the project.
- Keep API keys and personal data out of the repo. Volunteers are identified by an ID (`user01`, `user02`, ...), never by name.
- Commit often, in small pieces, from your own branch.

## 8. Quick start

Desktop web UI (initial implementation; see [UI status](src/aiana/ui/README.md)):

```bash
python -m pip install -r requirements.txt
PYTHONPATH=src python -m aiana.ui --source fake --user user01
```

Inspired by the Lexicon Glove workflow (cited); our own implementation and design.


Use Python 3.12 or newer. From the repository root on macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install numpy pandas scipy scikit-learn matplotlib pyyaml pytest ruff pyserial pyttsx3 sounddevice pyautogui
python scripts/dev.py all
python scripts/make_fake_data.py --users 3 --reps 6
python scripts/build_dataset.py --raw data/fake_raw --out data/processed/fake.npz
PYTHONPATH=src python -m aiana.app.main --user user01 --source fake --speech print
python scripts/evaluate.py --data data/processed/fake.npz --out results/fake
```

On Windows PowerShell, create the environment with `py -3.12 -m venv .venv`, activate
with `.venv\Scripts\Activate.ps1`, and set `$env:PYTHONPATH="src"` before running
`python -m aiana.app.main ...` without the Unix `PYTHONPATH=src` prefix. The packages
above cover this implementation; PyTorch and Jupyter are not required.

In the app: calibrate, teach `idle` first, teach phrases, then enter live mode. Fake
mode performs requested poses automatically; live mode asks for a gesture sequence.
All readings are made up. Print mode prints speech but still permits laptop actions;
use phrase mappings for a software-only demo. Profiles go in `saved_models/<user>/`.
See [app usage](src/aiana/app/README.md) for serial, replay and menu details.

The generator defaults to five reps, but the command above uses six so 5-shot
evaluation has an unused test clip per gesture. Evaluation outputs go to
`results/fake` to keep them separate from committed SignSpeak results. Fake scores
are **NOT glove results**. See [evaluation details](scripts/README.md) and the
[testing log](docs/dev/testing-log.md).

Speech testing:

```bash
python scripts/speech_test.py --list
python scripts/speech_test.py --mode print
python scripts/speech_test.py --mode speakers
python scripts/speech_test.py --mode mic
```

Mic mode defaults to `BlackHole 2ch` on Mac (`brew install blackhole-2ch`) and
`CABLE Input` on Windows (install VB-CABLE). In the call app, select BlackHole or
CABLE Output as the microphone. `--device` overrides the mic playback device.
Actual speech/call routing remains to be checked on the demo laptop.

For real data, use `scripts/record.py` with the glove, then:

```bash
python scripts/build_dataset.py --raw data/raw --out data/processed/own.npz
python scripts/evaluate.py --data data/processed/own.npz --out results/own
```

Every user needs usable open/fist calibration recordings. [Windows setup](docs/dev/windows-setup.md),
[contributing](CONTRIBUTING.md), [pinout](docs/wiring/pinout.md), and the
[hardware bring-up log](docs/wiring/bringup-log.md) cover the remaining setup.
