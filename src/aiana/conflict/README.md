# Conflict checker

`check_conflict(name, new_features, recognizer, threshold=0.5)` returns a
`ConflictResult(nearest, similarity, votes_against, warning)` dataclass. Inputs are
feature vectors, not raw windows. The recognizer calls it during enrollment.

For each other class, similarity is `(new_radius + old_radius) / centre_distance`,
clipped to 0..1. Radii are floored at 0.05 so one-example classes can be compared.
The checker ignores idle and the name being re-taught. It also counts new examples
that are closer to another class than their own new centre.

A similarity at or above the threshold, or any opposing votes, produces a plain
sentence. Otherwise `warning` is `None`. The reported class is the strongest
similarity conflict, the largest opposing vote recipient, or the nearest centre
when there is no warning. `PrototypeRecognizer(conflict_threshold=0.5)` controls
this threshold; the older planning value in `configs/settings.yaml` is not loaded.

This is a heuristic warning, not measured confusion probability. Tests cover
separated shapes, near-identical shapes, re-teaching, idle exclusion, and votes.
Real recordings are still needed to compare warnings with actual confusions.
