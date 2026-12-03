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

The project is motivated by communication access, but it is not a medical device and does not claim to diagnose, treat, or improve a health condition. The planned participant scope is healthy volunteers only. No clinical population has been recruited or evaluated, and no real glove recordings exist yet.

## 2. Selected path (B) and objectives

Path B is the hardware-based path: flex sensors and an inertial measurement unit (IMU) feed an ESP32, which streams readings to a laptop application. The software combines per-user calibration, few-example gesture enrollment, rejection of uncertain input, speech routing, and laptop actions.

The measurable targets in `project-flow.md` section 2.5 are prospective targets, not achieved results:

| Measure | Project target | Current real-glove result |
|---|---:|---|
| Unseen-person accuracy on base gestures (leave-one-person-out) | At least 80% | **[TO FILL WITH REAL GLOVE DATA]** |
| Personalized novel gestures | Report 1-, 3-, and 5-shot performance; at least 90% at 5 shots | **[TO FILL WITH REAL GLOVE DATA]** |
| False activations during idle wearing with normal hand movement | At most 1 per 5 minutes | **[TO FILL WITH REAL GLOVE DATA]** |
| End-of-gesture to phrase heard in the call | At most 1.5 seconds | **[TO FILL WITH REAL GLOVE DATA]** |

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

A prototype classifier is preferred to a neural network for this version because a user can add a gesture from a few examples without collecting a large labelled training set or fitting a deep model. The distance-based rule is also inspectable and keeps enrollment local to the user. This choice does not establish that prototypes outperform a neural network; no real glove comparison has been run.

The recognizer rejects a window if the nearest label is `idle`, if its distance is greater than `max(3 × class radius, 0.35)`, or if softmax confidence is below 0.8. The app maps these outcomes to idle, unfamiliar, or low-confidence states. A gesture must be accepted in three consecutive windows before firing. After a firing, the debouncer enforces a 1.5-second refractory interval.

During enrollment, the conflict checker excludes `idle` and the gesture being re-taught. It compares the new-example centre with each existing class centre. Similarity is `min(1, (new radius + old radius) / centre distance)`; each radius is floored at 0.05 and distance is floored away from zero. A new example votes against its own candidate if it is closer to another class prototype than to its candidate centre. A warning is raised when similarity reaches 0.5 or at least one example votes against the candidate. The warning is advisory: the user chooses keep, re-teach, or discard.

## 5. System architecture

The diagrams show the intended pipeline and enrollment flow. The configured logic is implemented in software; real sensor-to-action operation has not been verified.

![Live recognition and action pipeline](../architecture/pipeline.png)

**Figure 1.** AIana live recognition and action pipeline.

![Personalized gesture enrollment flow](../architecture/enrollment.png)

**Figure 2.** Enrollment, conflict review, action mapping, and profile saving.

## 6. Hardware description

The ESP32 reads the five flex-sensor voltage-divider outputs and the MPU6050 over I2C. Each flex sensor is paired with a 10 kΩ resistor as a voltage divider and connects to an ADC1 input. The flex sensors measure finger bending; the MPU6050 supplies three-axis acceleration and three-axis angular velocity. The ESP32 streams raw channel values over USB serial. The laptop parser, resampler, normalizer, and recognizer process those values; an accepted gesture is sent to the configured phrase or action.

| Component / signal | ESP32 connection | Role |
|---|---|---|
| Thumb flex divider output | GPIO 32 (ADC1) | Raw thumb bend reading |
| Index flex divider output | GPIO 33 (ADC1) | Raw index bend reading |
| Middle flex divider output | GPIO 34 (ADC1) | Raw middle-finger bend reading |
| Ring flex divider output | GPIO 35 (ADC1) | Raw ring-finger bend reading |
| Pinky flex divider output | GPIO 36 (ADC1) | Raw pinky bend reading |
| Each flex sensor divider | 10 kΩ resistor | Converts resistance change to an ADC voltage |
| MPU6050 SDA | GPIO 25 | I2C data |
| MPU6050 SCL | GPIO 26 | I2C clock |
| MPU6050 VCC / GND | 3V3 / GND | Sensor power and common ground |
| MPU6050 AD0 | Not connected; address 0x68 | I2C address selection |

The table follows the wiring documented in `docs/wiring/pinout.md`. The board-specific bring-up log records that the ESP32 was flashed and the MPU6050 powered, while clean detection at 0x68, flex wiring, and complete streaming remain pending.

**Figure 3.** Glove photograph.

[PHOTO OF GLOVE]

**Figure 4.** Circuit diagram.

[CIRCUIT DIAGRAM]

## 7. Implementation details

The repository separates acquisition, preprocessing, models, conflict checking, actions, and the terminal app under `src/aiana/`. Developer utilities and evaluation scripts live in `scripts/`; configuration is in `configs/`; firmware is under `firmware/`; automated checks are under `tests/`.

The serial stream is 115200 baud. A sample line is `S,<seq>,<t_ms>,<f1>,<f2>,<f3>,<f4>,<f5>,<ax>,<ay>,<az>,<gx>,<gy>,<gz>`. The recorder writes 2-second clips to CSV with columns `timestamp_ms,flex1..flex5,ax,ay,az,gx,gy,gz`. Dataset conversion produces an NPZ containing `X` as float32 windows shaped `(N, 64, 11)`, plus labels `y`, user IDs, session IDs, and recording paths.

The terminal menu supports calibration, five-example gesture teaching, list/delete, live recognition, and speech checks. User profiles save the normalizer, recognizer, and action map below `saved_models/<user>/`. Speech is synthesized offline and can be routed to BlackHole on macOS or VB-CABLE on Windows; the video-call application must select the corresponding virtual output as its microphone. Laptop actions include scrolling and keyboard shortcuts. The configured close-window shortcut requires a separate confirm gesture and can be cancelled.

## 8. Testing and results

No real glove data exists yet. The software suite currently has 60 passing tests. The latest `python scripts/dev.py all` run passed lint and all 60 tests. The testing log records checks using synthetic samples, temporary CSV fixtures, mocked audio/action functions, and app smoke tests. It explicitly does not establish sensor health, live audio routing, real-call latency, false-trigger rate, or unseen-person accuracy. No real call or completed end-to-end hardware demo has been verified.

The report figures below were generated with made-up PuppetSource recordings solely to check the evaluation and plotting pipeline. Each image is stamped “FAKE DATA - PIPELINE CHECK ONLY.” Their plotted values are not AIana results and must not be used as evidence.

![Fake pipeline-check confusion matrix](figures/confusion_matrix.png)

**Figure 5.** Prototype confusion matrix from synthetic pipeline-check data; not a glove result.

![Fake pipeline-check shots curve](figures/shots_curve.png)

**Figure 6.** Synthetic pipeline-check shots curve; not a glove result.

![Fake pipeline-check model comparison](figures/model_comparison.png)

**Figure 7.** Synthetic pipeline-check model comparison; not a glove result.

The following values are SignSpeak public-dataset baselines, not AIana glove results. The dataset has no participant IDs in the provided table, and the figures use a five-fold evaluation; they are not leave-one-person-out scores.

**Table 1.** SignSpeak public-dataset baselines (five-fold; no participant IDs).

| Model | Accuracy | Dataset and evaluation |
|---|---:|---|
| kNN | 82.7% | SignSpeak public dataset; five-fold; no person IDs |
| SVM | 90.5% | SignSpeak public dataset; five-fold; no person IDs |
| Random Forest | 94.9% | SignSpeak public dataset; five-fold; no person IDs |

**Table 2.** Planned unseen-person evaluation.

| Measure | Real glove result | Status |
|---|---|---|
| Leave-one-person-out accuracy on base gestures | **[TO FILL WITH REAL GLOVE DATA]** | Not measured |
| Volunteer count and recording count | **[TO FILL WITH REAL GLOVE DATA]** | No real glove recordings exist |

**Table 3.** Planned personalized 1/3/5-shot evaluation.

| Examples per gesture | Real glove accuracy | Status |
|---:|---:|---|
| 1-shot | **[TO FILL WITH REAL GLOVE DATA]** | Not measured |
| 3-shot | **[TO FILL WITH REAL GLOVE DATA]** | Not measured |
| 5-shot | **[TO FILL WITH REAL GLOVE DATA]** | Not measured |

**Table 4.** Planned live false-activation and latency measurements.

| Measure | Target | Real glove result | Status |
|---|---:|---|---|
| False activations during five minutes idle | At most 1 | **[TO FILL WITH REAL GLOVE DATA]** | Not measured |
| End of gesture to phrase heard in video call | At most 1.5 s | **[TO FILL WITH REAL GLOVE DATA]** | Not measured |

## 9. Limitations

There are no real glove recordings, so the proposed gesture model has not been validated with any participant. The hardware has not completed sensor bring-up, and the full serial-to-action path remains unverified. The project is limited to one glove prototype and has no evidence yet from a volunteer cohort; the eventual participant count is **[TO FILL WITH REAL GLOVE DATA]**. Any planned participant work is restricted to healthy volunteers. There are no clinical claims and no evaluation with patients or motor-impaired users.

The current recognizer uses fixed-length windows and has no onset detector. It may represent static or slowly changing hand poses more readily than continuous dynamic signs; the coverage of dynamic signs is not established. Flex sensor values may drift with temperature, wear, placement, and repeated glove fitting. Re-wearing can change the calibration and may require recalibration and new enrollment examples. The confidence and conflict thresholds are starting values, not thresholds selected from real recordings.

The app's software tests do not verify USB reliability, physical shortcuts, BlackHole/VB-CABLE routing, or the quality and timing of speech heard by another caller. The offline idle-clip false-activation metric is not a substitute for the live target of false activations per five minutes.

## 10. Conclusion

AIana implements a hardware-oriented gesture-to-action workflow with per-user calibration, example-based prototype recognition, uncertainty rejection, enrollment conflict warnings, speech routing, and confirmed laptop actions. The report distinguishes software behavior and public-dataset baselines from glove performance. Since no real glove data has been collected, accuracy, personalization, false activations, latency, and performance with unseen users remain open measurements. The next step is to finish hardware bring-up, collect consented healthy-volunteer recordings, and replace every marked result placeholder only after the corresponding measurement is complete.

## References (APA 7)

Caschetto-Bottcher, M., Lee, J., & Wareing, D. (n.d.). *Lexicon Glove* [Project]. GitHub. https://github.com/mcbottcher/ENG5220

*Enabling hand gesture customization on wrist-worn devices.* (2022). arXiv:2203.15239. https://arxiv.org/abs/2203.15239

Kanwal, T., Yousaf, R. M., Altaf, S., & Sattar, K. (2025). A smart glove-based system for dynamic sign language translation using LSTM networks. *Proceedings of the 12th International Electronic Conference on Sensors and Applications*. MDPI. https://www.mdpi.com/2673-4591/118/1/45

Makkar, A., Makkar, D., Patel, A., & Hebert, L. (2024a). *SignSpeak American Sign Language Dataset* (Version 1.1) [Data set]. Harvard Dataverse. https://doi.org/10.7910/DVN/ODY7GH

Makkar, A., Makkar, D., Patel, A., & Hebert, L. (2024b). *SignSpeak: Open-source time series classification for ASL translation*. arXiv:2407.12020. https://arxiv.org/abs/2407.12020

*Wearable sensor-based few-shot continual learning on hand gestures for motor-impaired individuals via latent embedding exploitation.* (2024). arXiv:2405.08969. https://arxiv.org/abs/2405.08969
