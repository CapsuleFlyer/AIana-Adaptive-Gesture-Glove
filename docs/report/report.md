# AIana: Adaptive Gesture Glove

AI2002 Artificial Intelligence

Fall 2026

FAST-NUCES Islamabad

Path B (Hardware)

Group 3

Members: 24i-3060, 24i-3062, 24i-3081

---

## 1. Problem statement and real-world justification

People who cannot reliably use speech or a keyboard may need another way to communicate during remote conversations and to control common laptop functions. A fixed sign dictionary may not match an individual's comfortable movements. AIana is a glove-and-laptop prototype in which a user can teach personal gestures and map them to a short spoken phrase or a computer action.

The project is motivated by communication access, but it is not a medical device and does not claim to diagnose, treat, or improve a health condition. Participant scope is healthy volunteers only. No clinical population has been recruited or evaluated. The real recordings reported here come from one wearer in one session on 6 December 2026 (39 two-second clips).

## 2. Selected path (B) and objectives

Path B is the hardware-based path: flex sensors and an inertial measurement unit (IMU) feed an ESP32, which streams readings to a laptop application. The software combines per-user calibration, few-example gesture enrollment, rejection of uncertain input, speech routing, and laptop actions.

The measurable targets in `project-flow.md` section 2.5, with what was actually measured on the real glove, are below. Every real-glove number comes from a single wearer (`user01`), so none of them is an unseen-person result.

| Measure | Project target | Real-glove result |
|---|---:|---|
| Unseen-person accuracy on base gestures (leave-one-person-out) | At least 80% | Not measured: only one wearer was recorded |
| Personalized gestures, 1-, 3- and 5-shot | At least 90% at 5 shots | 0.4%, 82.6% and 98.5% (one wearer, one session, 4 classes) |
| False activations during idle wearing | At most 1 per 5 minutes | Not measured live. Offline: 0 of 7 idle clips fired a gesture |
| End-of-gesture to phrase heard in the call | At most 1.5 seconds | Not measured |

The external few-shot study reports 55.3%, 83.1%, and 87.2% at 1, 3, and 5 examples, respectively; this is a literature benchmark, not an AIana result (*Enabling Hand Gesture Customization*, 2022).

## 3. Related work and how AIana differs

The Lexicon Glove project combines flex and inertial sensing with user-taught gestures and spoken phrases. AIana shares the custom-gesture and wearable-sensor direction, while its implementation emphasizes enrollment from a small set of examples, an enrollment conflict checker, and the choice between speech through a virtual microphone and laptop control (Caschetto-Bottcher et al., n.d.).

SignSpeak provides a public American Sign Language dataset with five flex channels and no participant identifiers in the supplied table. Its public-dataset benchmarks are useful for exercising classification and plotting code, but cannot establish performance on this glove or unseen-person performance. The related SignSpeak paper studies time-series classification (Makkar et al., 2024a, 2024b).

The wrist-worn customization study motivates reporting performance as the number of enrollment examples changes. The motor-impaired-user few-shot study is relevant to the broader research motivation, but AIana has not been evaluated with motor-impaired participants (Enabling Hand Gesture Customization, 2022; *Wearable Sensor-Based Few-Shot Continual Learning*, 2024).

The 2025 PSL glove work uses a learned sequence model for dynamic sign translation. AIana instead currently uses per-user calibration and an explainable nearest-prototype classifier, with action dispatch and safety confirmation integrated into the laptop application (Kanwal et al., 2025). The intended distinctions are personalization from a few examples, speech into video calls, laptop control, a conflict checker during enrollment, and an evaluation plan that includes unseen users. These are design and implementation distinctions, not evidence of superior accuracy or clinical benefit.

## 4. Methodology and algorithm description

The live application reads eleven raw channels: five flex readings and six accelerometer/gyroscope readings. At the configured 50 Hz rate, a 2-second window contains 100 samples. The window advances by 10 samples (0.2 seconds) and is linearly resampled to 64 time steps.

For each user, the laptop fits flex normalization from open-hand and fist calibration clips. Each flex channel is scaled between that user's two calibration values and clipped to 0..1. IMU values use fixed full-scale scaling. For a 64-step window, the feature extractor computes eight consecutive segment means and one standard deviation per channel. Flex features have weight 1.0; IMU features have weight 0.6. The resulting feature vector has nine values per channel.

Enrollment stores feature examples for a gesture and computes their mean as its prototype. The prototype recognizer selects the class with the smallest Euclidean distance. Its softmax confidence is computed from negative class distances, using the median within-class radius as the default temperature with a 0.02 lower bound. This confidence compares the known classes; it is not a calibrated probability that a gesture is correct.

A prototype classifier is preferred to a neural network for this version because a user can add a gesture from a few examples without collecting a large labelled training set or fitting a deep model. The distance-based rule is also inspectable and keeps enrollment local to the user. On the real glove, kNN, SVM and Random Forest scored the same as the prototype recognizer (Table 1), so there is no accuracy reason to prefer a heavier model for these classes; no neural network was trained, and no claim is made that prototypes outperform one.

The recognizer rejects a window if the nearest label is `idle`, if its distance is greater than `max(3 × class radius, 0.35)`, or if softmax confidence is below 0.8. The app maps these outcomes to idle, unfamiliar, or low-confidence states. A gesture must be accepted in three consecutive windows before firing. After a firing, the debouncer enforces a 1.5-second refractory interval.

During enrollment, the conflict checker excludes `idle` and the gesture being re-taught. It compares the new-example centre with each existing class centre. Similarity is `min(1, (new radius + old radius) / centre distance)`; each radius is floored at 0.05 and distance is floored away from zero. A new example votes against its own candidate if it is closer to another class prototype than to its candidate centre. A warning is raised when similarity reaches 0.5 or at least one example votes against the candidate. The warning is advisory: the user chooses keep, re-teach, or discard.

## 5. System architecture

The diagrams show the intended pipeline and enrollment flow. The glove-to-recording path is verified on the real glove (Section 6); live call latency was not measured.

![Live recognition and action pipeline](../architecture/pipeline.png)

**Figure 1.** AIana live recognition and action pipeline.

![Personalized gesture enrollment flow](../architecture/enrollment.png)

**Figure 2.** Enrollment, conflict review, action mapping, and profile saving.

## 6. Hardware description

The ESP32 reads the five flex-sensor voltage-divider outputs and the MPU6050 over I2C. Each flex sensor is paired with a 10 kΩ resistor as a voltage divider and connects to an ADC1 input. The flex sensors measure finger bending; the MPU6050 supplies three-axis acceleration and three-axis angular velocity. The ESP32 streams raw channel values over USB serial. The laptop parser, resampler, normalizer, and recognizer process those values; an accepted gesture is sent to the configured phrase or action.

| Component / signal | ESP32 connection | Role |
|---|---|---|
| Thumb flex divider output (flex1) | GPIO 33 (ADC1) | Raw thumb bend reading |
| Index flex divider output (flex2) | GPIO 32 (ADC1) | Raw index bend reading |
| Middle flex divider output (flex3) | GPIO 34 (ADC1) | Raw middle-finger bend reading |
| Ring flex divider output (flex4) | GPIO 35 (ADC1) | Raw ring-finger bend reading |
| Pinky flex divider output (flex5) | GPIO 39 (ADC1) | Raw pinky bend reading |
| Each flex sensor divider | 10 kΩ resistor | Converts resistance change to an ADC voltage |
| MPU6050 SDA | GPIO 25 | I2C data |
| MPU6050 SCL | GPIO 26 | I2C clock |
| MPU6050 VCC / GND | 3V3 / GND | Sensor power and common ground |
| MPU6050 AD0 | Not connected; address 0x68 | I2C address selection |

The table follows `FLEX_PINS = {33, 32, 34, 35, 39}` and `Wire.begin(25, 26)` in the firmware (`firmware/glove_esp32/glove_esp32.ino`) and `docs/wiring/pinout.md`.

**Hardware verification from the recordings.** The 39 clips recorded on 6 December contain 3,900 samples over 78 seconds. Timestamps advance by 20 ms (50 Hz) in all but one of 3,861 intervals; the single exception is one 40 ms gap, i.e. one missed sample (0.03%). The mean acceleration magnitude is 1.001 g (0.993 to 1.008 g across clips) at the configured plus or minus 4 g range, which confirms that the MPU6050 is read correctly and scaled correctly. All five flex channels vary during gestures.

**Flex signal range.** The glove's flex channels respond weakly. Between the held open-hand and fist calibration clips the usable span is 38, 49, 51, 48 and 55 counts for channels 1 to 5, about 1% of the 12-bit range. One-sample glitches are 15 to 20 counts and steady noise is 2 to 4 counts (measured by the group and documented in `src/aiana/models/conditioning.py`). The software therefore despikes the flex signal with a sliding median before normalization. The standard calibration check in `Normalizer.fit` (span of at least 50 counts per channel) rejects this glove's calibration for channels 1, 2 and 4, so the real recordings were converted with `scripts/build_dataset_relaxed.py`, which keeps the same normalization but relaxes that one check.

![Circuit diagram](../wiring/circuit.png)

**Figure 3.** Circuit diagram: five flex-sensor voltage dividers on ADC1 pins, the MPU6050 on I2C (GPIO 25 and 26), and the USB serial link to the laptop.

![The AIana glove](figures/glove_photo.jpg)

**Figure 4.** The AIana glove: a flex sensor taped along each finger, the ESP32 on a perfboard on the back of the hand with the MPU6050 mounted above it, and a USB-C cable to the laptop.

## 7. Implementation details

The repository separates acquisition, preprocessing, models, conflict checking, actions, and the terminal app under `src/aiana/`. Developer utilities and evaluation scripts live in `scripts/`; configuration is in `configs/`; firmware is under `firmware/`; automated checks are under `tests/`.

The serial stream is 115200 baud. A sample line is `S,<seq>,<t_ms>,<f1>,<f2>,<f3>,<f4>,<f5>,<ax>,<ay>,<az>,<gx>,<gy>,<gz>`. The recorder writes 2-second clips to CSV with columns `timestamp_ms,flex1..flex5,ax,ay,az,gx,gy,gz`. Dataset conversion produces an NPZ containing `X` as float32 windows shaped `(N, 64, 11)`, plus labels `y`, user IDs, session IDs, and recording paths.

The laptop software has two front ends over the same modules: a local web interface (`python -m aiana.ui`, "signal studio") with calibration, a live five-second signal monitor, guided training with countdowns, processing and self-test, and live interpretation with rejection reasons, confirmation countdown and action history; and a terminal menu. The 6 December recordings were captured through the web interface with the serial source. The terminal menu supports calibration, five-example gesture teaching, list/delete, live recognition, and speech checks. User profiles save the normalizer, recognizer, and action map below `saved_models/<user>/`. Speech is synthesized offline and can be routed to BlackHole on macOS or VB-CABLE on Windows; the video-call application must select the corresponding virtual output as its microphone. Laptop actions include scrolling and keyboard shortcuts. The configured close-window shortcut requires a separate confirm gesture and can be cancelled.

## 8. Testing and results

### 8.1 Software tests

The software suite has 74 automated tests, and all pass together with the lint check (`python scripts/dev.py all`). They use synthetic samples, temporary CSV fixtures, mocked audio and action functions, and app smoke tests. They do not by themselves establish sensor health, call latency or accuracy; those come from the real recordings and measurements below.

### 8.2 Real glove recordings

On 6 December 2026 one wearer (`user01`, right hand, glove worn once, serial source through the web UI) recorded 39 two-second clips: 2 open-hand and 2 fist calibration clips, and 35 gesture clips. The 35 clips are `idle` (7), `peace` (7), `point` (7) and `pinky` (14). The calibration clips are used only to normalize and are not classified. No other wearer and no restricted-movement participant was recorded.

**Table 1.** Within-wearer evaluation on the real glove (`scripts/evaluate.py`, five stratified folds, 35 clips, one wearer, one session). Idle is excluded from accuracy.

| Model | Accuracy | Macro-F1 | Idle clips that fired a gesture |
|---|---:|---:|---:|
| kNN | 100% | 1.00 | 0 of 7 |
| SVM | 100% | 1.00 | 0 of 7 |
| Random Forest | 100% | 1.00 | 0 of 7 |
| Prototype (deployed) | 100% | 1.00 | 0 of 7 |

![Real-glove prototype confusion matrix](figures/confusion_matrix.png)

**Figure 5.** Prototype confusion matrix on the real glove (five stratified folds). Idle windows appear in the "(rejected)" column because idle is deliberately never acted on.

![Real-glove model comparison](figures/model_comparison.png)

**Figure 6.** Accuracy of the four models on the same real-glove folds.

**Table 2.** Personalization from scratch with the prototype recognizer: a wearer enrolls k clips per gesture and is tested on the remaining clips (10 random draws per k).

| Examples per gesture | Accuracy (mean) | Std | Correct / rejected / wrong test windows |
|---:|---:|---:|---|
| 1 | 0.4% | 1.2% | 1 / 249 / 0 |
| 3 | 82.6% | 17.5% | 157 / 33 / 0 |
| 5 | 98.5% | 4.6% | 128 / 2 / 0 |

![Real-glove shots curve](figures/shots_curve.png)

**Figure 7.** Accuracy against enrollment examples per gesture on the real glove.

**Interpretation.** The recognizer never labelled a gesture as the wrong gesture in any condition; every error is a rejection. With one example a class has no measurable spread, so the distance and confidence gates reject almost every window and 1-shot enrollment is not usable. Three examples are enough for most windows and five reach 98.5%, which meets the 90% target at 5 shots. All four models separate these four classes perfectly, so the simple, explainable prototype recognizer is sufficient for them.

These scores must be read with care. They come from 35 clips of one wearer in one session, so test clips are close in time to training clips; they show that the pipeline separates these four gestures within a session, not that it generalizes to other people, to a re-worn glove or to other days. Leave-one-person-out accuracy needs recordings from at least two wearers and was not measured. The offline idle figure counts clips, not false activations per minute of live wearing. End-to-end latency to a phrase heard in a call was not measured.

### 8.3 Live operation on the glove

The web interface was run live on the glove on 6 December 2026. The Monitor screen shows the five flex channels, the accelerometer and the gyroscope streaming, with the status "Glove connected, 50 Hz, 0 drops". The Interpret screen classifies the live stream, shows the confidence of the top three classes against the rejection threshold, and logs each detection with the action taken. The log in Figure 9 shows detections of `peace`, `pinky`, `hello` and `point` between 21:29:09 and 21:29:35, with confidences of 88% to 100%, spoken phrases ("spoke peace", "spoke hello", "spoke point") and a laptop shortcut (`pinky` triggered ctrl+tab). Between gestures the screen shows "Listening..." with `idle` at 98.5%.

![Live monitor of the glove signals](figures/live_monitor.png)

**Figure 8.** Monitor screen on the real glove: flex, accelerometer and gyroscope channels at 50 Hz with 0 dropped samples.

![Live interpretation of a gesture](figures/live_interpret_point.png)

**Figure 9.** Interpret screen on the real glove: `point` recognized at 94.2% (threshold marker shown), with the recent-detections log of spoken phrases and a ctrl+tab action. Speech was routed to the computer speakers in this run.

These screens show the full path from the glove through recognition to speech and a laptop action working live. They are qualitative evidence and not a measurement: the log does not show whether each detection was the intended gesture, and false activations per minute and latency were not measured. Speech into a video call through a virtual microphone is not shown here.

### 8.4 Public-dataset baselines

The following values are SignSpeak public-dataset baselines, not AIana glove results. The dataset has no participant IDs in the provided table, and the figures use a five-fold evaluation; they are not leave-one-person-out scores.

**Table 3.** SignSpeak public-dataset baselines (five-fold; no participant IDs).

| Model | Accuracy | Dataset and evaluation |
|---|---:|---|
| kNN | 82.7% | SignSpeak public dataset; five-fold; no person IDs |
| SVM | 90.5% | SignSpeak public dataset; five-fold; no person IDs |
| Random Forest | 94.9% | SignSpeak public dataset; five-fold; no person IDs |

## 9. Limitations

The real evidence is one wearer, one session and 35 gesture clips of four classes (`idle`, `peace`, `point`, `pinky`). Unseen-person accuracy, re-wearing the glove, other days, other hands and restricted-movement users were not tested, and no clinical claim is made. Within-session scores of 100% for every model should not be read as generalization.

The flex sensors have a small usable range (about 38 to 55 counts, roughly 1% of the ADC range) and visible glitches, so the signal is noisy relative to the gesture. The standard calibration check rejects this glove, and the real data was converted with a relaxed check. Held-pose calibration spans are much smaller than the excursions seen in moving gesture clips (hundreds of counts), so normalized values often saturate at 0 or 1. Flex values may also drift with temperature, wear and glove fit, and re-wearing may require recalibration and new enrollment examples.

The recognizer uses fixed 2-second windows with no onset detector, so it favours static or slowly changing poses over continuous dynamic signs. One-shot enrollment is not usable; three to five examples are needed. Confidence and conflict thresholds are starting values that were not tuned on a multi-person dataset.

Live recognition was shown qualitatively (Section 8.3), but live false activations per five minutes, end-to-end latency to a phrase heard in a call, and USB reliability were not measured. The software tests do not verify BlackHole or VB-CABLE routing, real shortcuts, or the quality and timing of speech heard by another caller. The project is limited to one glove prototype.

## 10. Conclusion

AIana is a working glove-and-laptop prototype: an ESP32 streams five flex channels and an MPU6050 at 50 Hz over USB (verified on 3,900 real samples), and a laptop application, shown running live on the glove, provides per-user calibration, example-based prototype recognition with uncertainty rejection, enrollment conflict warnings, speech routing and confirmed laptop actions. On real recordings from one wearer the prototype recognizer separates four classes with 100% accuracy under five-fold evaluation and reaches 98.5% when a gesture is taught from five examples (82.6% from three, and 1-shot is not usable); it never produced a wrong label, only rejections. The glove's small flex range and the single-wearer, single-session data mean these results do not yet show generalization to other people. The next steps are recordings from additional wearers for a leave-one-person-out result, live measurements of false activations and latency, and a sensor or mounting improvement that increases the flex signal range.

## References (APA 7)

Caschetto-Bottcher, M., Lee, J., & Wareing, D. (n.d.). *Lexicon Glove* [Project]. GitHub. https://github.com/mcbottcher/ENG5220

*Enabling hand gesture customization on wrist-worn devices.* (2022). arXiv:2203.15239. https://arxiv.org/abs/2203.15239

Kanwal, T., Yousaf, R. M., Altaf, S., & Sattar, K. (2025). A smart glove-based system for dynamic sign language translation using LSTM networks. *Proceedings of the 12th International Electronic Conference on Sensors and Applications*. MDPI. https://www.mdpi.com/2673-4591/118/1/45

Makkar, A., Makkar, D., Patel, A., & Hebert, L. (2024a). *SignSpeak American Sign Language Dataset* (Version 1.1) [Data set]. Harvard Dataverse. https://doi.org/10.7910/DVN/ODY7GH

Makkar, A., Makkar, D., Patel, A., & Hebert, L. (2024b). *SignSpeak: Open-source time series classification for ASL translation*. arXiv:2407.12020. https://arxiv.org/abs/2407.12020

*Wearable sensor-based few-shot continual learning on hand gestures for motor-impaired individuals via latent embedding exploitation.* (2024). arXiv:2405.08969. https://arxiv.org/abs/2405.08969
