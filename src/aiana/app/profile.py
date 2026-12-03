"""Per-user calibration, taught examples and action mapping stored together."""
import json
import pickle
import re
from dataclasses import dataclass
from pathlib import Path

from aiana.models import PrototypeRecognizer

ROOT = Path(__file__).resolve().parents[3]


def valid_name(name):
    return bool(re.fullmatch(r"[a-z0-9-]+", name))


@dataclass
class Profile:
    normalizer: object
    recognizer: PrototypeRecognizer
    gestures: dict


def profile_folder(user, root=None):
    if not valid_name(user):
        raise ValueError("User ID must use lowercase letters, digits and hyphens")
    return Path(root or ROOT / "saved_models") / user


def load_profile(user, root=None):
    """Load only your own trusted pickle files; new profiles copy the shared map."""
    folder = profile_folder(user, root)
    normalizer = None
    if (folder / "normalizer.pkl").exists():
        with (folder / "normalizer.pkl").open("rb") as handle:
            normalizer = pickle.load(handle)
    recognizer = (PrototypeRecognizer.load(folder / "recognizer.pkl")
                  if (folder / "recognizer.pkl").exists() else PrototypeRecognizer())
    config = folder / "gestures.json"
    if not config.exists():
        config = ROOT / "configs" / "gestures.json"
    return Profile(normalizer, recognizer, json.loads(config.read_text()))


def save_profile(user, profile, root=None):
    folder = profile_folder(user, root)
    folder.mkdir(parents=True, exist_ok=True)
    if profile.normalizer is not None:
        with (folder / "normalizer.pkl").open("wb") as handle:
            pickle.dump(profile.normalizer, handle)
    profile.recognizer.save(folder / "recognizer.pkl")
    (folder / "gestures.json").write_text(json.dumps(profile.gestures, indent=2))


def delete_gesture(profile, name):
    for mapping in (profile.recognizer.examples, profile.recognizer.prototypes, profile.recognizer.radii):
        mapping.pop(name, None)
    profile.gestures["gestures"] = [g for g in profile.gestures["gestures"] if g["name"] != name]
