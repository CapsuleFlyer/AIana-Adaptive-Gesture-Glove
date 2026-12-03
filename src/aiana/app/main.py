"""Run from the repo: PYTHONPATH=src python -m aiana.app.main --user user01 --source fake."""
import argparse
import copy
import json
import time

from aiana.acquisition import PuppetSource, ReplaySource, SerialSource, Windower, resample_window
from aiana.actions import ActionDispatcher
from aiana.actions.laptop import run_laptop_action
from aiana.actions.speech import speak
from aiana.models import Normalizer, PrototypeRecognizer

from .profile import ROOT, delete_gesture, load_profile, save_profile, valid_name
from .runtime import Debouncer, SampleBuffer, record_clip


def calibrate(profile, source):
    if profile.recognizer.examples:
        answer = input("Recalibration clears taught examples because their scale changes. Continue? [y/N] ")
        if answer.lower() != "y":
            return
    opened = record_clip(source, "open")
    fist = record_clip(source, "fist")
    # fit raises a clear per-sensor error if any flex sensor barely moved.
    normalizer = Normalizer().fit(opened, fist)
    profile.normalizer = normalizer
    profile.recognizer = PrototypeRecognizer()
    print("Calibration saved. Teach idle first (relaxed natural movement).")


def choose_action(name, config):
    if name in ("idle", config.get("confirm_gesture", "confirm"), config.get("cancel_gesture", "cancel")):
        return None  # These are control labels, not phrases/shortcuts.
    while True:
        kind = input("Action: speak phrase or laptop shortcut? [s/l] ").strip().lower()
        if kind == "s":
            phrase = input("Phrase: ").strip()
            if phrase:
                return dict(name=name, type="speak", phrase=phrase)
        elif kind == "l":
            shared = json.loads((ROOT / "configs" / "gestures.json").read_text())
            actions = sorted({g["action"] for g in shared["gestures"] if g["type"] == "laptop"})
            print("Available: " + ", ".join(actions))
            action = input("Action value: ").strip()
            if action in actions:
                confirm = input("Require confirm gesture? [y/N] ").lower() == "y"
                return dict(name=name, type="laptop", action=action, needs_confirm=confirm)
        print("Choose a valid action and a nonempty phrase or listed shortcut.")


def teach(profile, source):
    if profile.normalizer is None:
        print("Calibrate first.")
        return
    print("Recommended first: idle, with relaxed natural hand movement, five examples.")
    name = input("Gesture name (lowercase letters, digits, hyphens): ").strip()
    if not valid_name(name):
        print("Invalid gesture name.")
        return
    while True:
        windows = []
        for number in range(5):
            print(f"Example {number + 1}/5")
            raw = record_clip(source, name)
            windows.append(profile.normalizer.transform(resample_window(raw)))
        # Enrollment only touches a candidate until the user chooses keep.
        candidate = copy.deepcopy(profile.recognizer)
        result = candidate.enroll(name, windows)
        print(result.warning or "No conflict detected.")
        choice = input("[k]eep / [r]e-teach / [d]iscard: ").strip().lower()
        while choice not in ("k", "r", "d"):
            choice = input("Choose k, r or d: ").strip().lower()
        if choice == "d":
            return
        if choice == "r":
            continue
        action = choose_action(name, profile.gestures)
        profile.recognizer = candidate
        profile.gestures["gestures"] = [g for g in profile.gestures["gestures"] if g["name"] != name]
        if action:
            profile.gestures["gestures"].append(action)
        print(f"Kept {name}. For confirmed actions, also teach confirm and cancel.")
        return


def list_delete(profile):
    for name, examples in profile.recognizer.examples.items():
        print(f"{name}: {len(examples)} examples")
    name = input("Delete which gesture? (Enter to keep all): ").strip()
    if name in profile.recognizer.examples:
        delete_gesture(profile, name)
        print(f"Deleted {name}")


def live(profile, source, speech_mode):
    if profile.normalizer is None or not profile.recognizer.examples:
        print("Calibrate and teach at least one gesture first.")
        return
    sequence = []
    if isinstance(source, PuppetSource):
        names = input("Fake gesture sequence, comma separated (Enter: all taught gestures): ")
        sequence = [n.strip() for n in names.split(",") if n.strip()] or list(profile.recognizer.examples)
        source.set_gesture(sequence[0])
    dispatcher = ActionDispatcher(profile.gestures, lambda text: speak(text, mode=speech_mode), run_laptop_action)
    windower, debouncer = Windower(100, 10), Debouncer()
    changed, index, previous = time.monotonic(), 0, None
    print("Live mode; Ctrl+C returns to the menu. Fake gestures change every 4 seconds.")
    try:
        with SampleBuffer(source) as buffer:
            while True:
                if sequence and time.monotonic() - changed >= 4:
                    index = (index + 1) % len(sequence)
                    source.set_gesture(sequence[index])
                    changed = time.monotonic()
                sample = buffer.take(1, timeout=5)[0]
                if previous is not None and sample.seq != previous + 1:
                    windower.reset()
                    debouncer.update(None)
                previous = sample.seq
                raw = windower.push(sample)
                if raw is None:
                    continue
                result = profile.recognizer.explain(profile.normalizer.transform(resample_window(raw)))
                print(f"\r{result['best_gesture']}  {result['confidence']:.2f}  {result['reason']:<20}",
                      end="", flush=True)
                accepted = result["best_gesture"] if result["reason"] == "accepted" else None
                fired = debouncer.update(accepted)
                if fired:
                    print("\n" + dispatcher.handle(fired))
                    # Speech may block. Discard queued older samples before resuming.
                    buffer.clear()
                    windower.reset()
    except KeyboardInterrupt:
        print("\nBack to menu.")
    except EOFError:
        print("\nReplay ended. Back to menu.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", required=True)
    parser.add_argument("--source", choices=["fake", "serial", "replay"], default="fake")
    parser.add_argument("--port")
    parser.add_argument("--replay")
    parser.add_argument("--speech", choices=["mic", "speakers", "print"], default="print")
    args = parser.parse_args()
    if not valid_name(args.user):
        parser.error("--user must use lowercase letters, digits and hyphens")
    if args.source == "replay" and not args.replay:
        parser.error("--replay file.csv is required for replay")
    source = (PuppetSource() if args.source == "fake" else
              SerialSource(args.port) if args.source == "serial" else
              ReplaySource(args.replay, realtime=True))
    profile = load_profile(args.user)
    print("Teach idle first. Fake readings are MADE UP and do not measure glove accuracy.")
    while True:
        try:
            choice = input("\n1 Calibrate | 2 Teach | 3 List/delete | 4 Live | 5 Test speech | 0 Quit\n> ")
            if choice == "0":
                return
            if choice == "1":
                calibrate(profile, source)
            elif choice == "2":
                teach(profile, source)
            elif choice == "3":
                list_delete(profile)
            elif choice == "4":
                live(profile, source, args.speech)
            elif choice == "5":
                speak(input("Phrase: "), mode=args.speech)
            else:
                print("Choose 0 through 5.")
            save_profile(args.user, profile)
        except EOFError:
            print("\nInput ended.")
            return
        except KeyboardInterrupt:
            print("\nCancelled; returning to menu (0 to quit).")
        except (ValueError, RuntimeError, TimeoutError, OSError, ImportError) as exc:
            print(f"Error: {exc}")


if __name__ == "__main__":
    main()
