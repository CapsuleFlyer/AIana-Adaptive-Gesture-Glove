import numpy as np

from aiana.conflict import check_conflict
from aiana.models import PrototypeRecognizer


def windows(value):
    return [np.full((64, 11), value, dtype=np.float32)]


def test_conflicts_warn_but_allow_enrollment():
    model = PrototypeRecognizer()
    assert model.enroll("hello", windows(0.4)).warning is None
    assert model.enroll("different", windows(0.9)).warning is None
    result = model.enroll("hi", windows(0.401))
    assert result.ok and result.nearest == "hello" and result.warning
    assert "hi" in model.examples


def test_reteaching_and_idle_are_not_conflicts():
    model = PrototypeRecognizer()
    model.enroll("hello", windows(0.4))
    assert model.enroll("hello", windows(0.4)).warning is None
    assert model.enroll("idle", windows(0.4)).warning is None


def test_votes_count_examples_closer_to_other_class():
    model = PrototypeRecognizer()
    model.prototypes = {"other": np.array([0.0])}
    model.radii = {"other": 0.0}
    result = check_conflict("new", [[0.0], [1.0], [1.0]], model, threshold=1)
    assert result.votes_against == 1
    assert result.warning == "1 of 3 examples of 'new' looked more like 'other'"
