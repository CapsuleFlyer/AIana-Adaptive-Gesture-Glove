# Models

`api.py` defines the frozen `Recognizer` interface and `EnrollResult`. `Normalizer`
fits each user's open/fist flex ranges; IMU uses fixed full-scale scaling.
`StubRecognizer` remains available for old tests and returns fake classifications.

The terminal app uses `PrototypeRecognizer`, exported by this package:

```python
model = PrototypeRecognizer()  # threshold=0.8, method="prototype", k=3
result = model.enroll("hello", normalized_windows)
gesture, confidence = model.predict(normalized_window)
explanation = model.explain(normalized_window)
model.save("recognizer.pkl")
model = PrototypeRecognizer.load("recognizer.pkl")
```

`features.window_features` takes a `(64, C)` normalized window. Eight segment means
retain temporal shape; a standard deviation per channel measures motion. Flex
features have weight 1.0, IMU features 0.6. Output is a float32 vector of length `9*C`.

The prototype is the mean of a class's stored feature vectors. Its radius is their
mean Euclidean distance to that centre. Re-enrollment appends examples. `method="knn"`
uses the mean distance to the closest three examples **within each class**, or all
examples if fewer than three exist.

Confidence is softmax of negative class distances. The default temperature is the
median class radius, floored at 0.02. This confidence compares known classes; it is
not a calibrated probability of correctness. Predictions are rejected if the winner
is `idle`, its distance exceeds `max(3*radius, 0.35)`, or confidence is below 0.8.
`explain()` returns a dict with `best_gesture`, `distance`, `confidence`, and `reason`:
`accepted`, `idle`, `unfamiliar`, `low_confidence`, or `no_gestures`.

Enrollment calls the conflict checker before storing new examples. Warnings never
refuse enrollment; the app asks whether to keep the candidate. Thresholds are
starting guesses that need real recordings. There is no neural network or learned
embedding. Load pickle profiles only when they are your own trusted files.
