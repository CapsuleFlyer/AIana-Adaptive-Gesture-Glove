"""Evaluate calibrated windows: held-out people and within-person few-shot learning.

Synthetic inputs test this script only. They cannot establish glove accuracy.
"""
import argparse
import csv
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")  # figures work in tests and on machines without a display
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.dummy import DummyClassifier  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, confusion_matrix, f1_score  # noqa: E402
from sklearn.model_selection import StratifiedKFold  # noqa: E402
from sklearn.neighbors import KNeighborsClassifier  # noqa: E402
from sklearn.svm import SVC  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aiana.models import PrototypeRecognizer  # noqa: E402
from aiana.models.features import window_features  # noqa: E402
from aiana.preprocessing import load_npz  # noqa: E402

REJECTED = "(rejected)"
MODELS = ("knn", "svm", "random_forest", "prototype")
METRICS = ("accuracy", "macro_f1", "false_activation_rate")
FIELDS = ("protocol", "model", "user", "shots", "draw", *METRICS,
          "accuracy_std", "macro_f1_std", "false_activation_rate_std", "n_test", "n_idle", "status")


def score(y, predictions):
    """Accuracy/F1 exclude idle. FAR is a fraction of idle CLIPS, not per minute."""
    predictions = np.asarray(predictions, dtype=str)
    active = y != "idle"
    idle = ~active
    return dict(
        accuracy=float(accuracy_score(y[active], predictions[active])) if active.any() else np.nan,
        macro_f1=float(f1_score(y[active], predictions[active], labels=np.unique(y[active]),
                               average="macro", zero_division=0)) if active.any() else np.nan,
        false_activation_rate=float(np.mean(~np.isin(predictions[idle], ["idle", REJECTED])))
        if idle.any() else np.nan,
        n_test=int(active.sum()), n_idle=int(idle.sum()), status="ok")


def fit_prototype(X, y):
    model = PrototypeRecognizer()
    for name in np.unique(y):
        model.enroll(str(name), X[y == name])
    return model


def prototype_predictions(model, X):
    return [model.predict(window)[0] or REJECTED for window in X]


def predict_model(name, X, features, y, train, test):
    if name == "prototype":
        return prototype_predictions(fit_prototype(X[train], y[train]), X[test])
    if name == "knn":
        model = KNeighborsClassifier(n_neighbors=min(3, len(train)))
    elif name == "svm":
        # SVC needs two classes. A one-class fold can only predict its sole label.
        model = SVC() if len(np.unique(y[train])) > 1 else DummyClassifier(strategy="most_frequent")
    else:
        model = RandomForestClassifier(n_estimators=100, random_state=0)
    model.fit(features[train], y[train])
    return model.predict(features[test])


def mean_row(rows, protocol, model, user="mean", shots=""):
    result = dict(protocol=protocol, model=model, user=user, shots=shots, draw="", status="ok",
                  n_test=sum(r["n_test"] for r in rows), n_idle=sum(r["n_idle"] for r in rows))
    for metric in METRICS:
        values = np.asarray([r[metric] for r in rows], dtype=float)
        values = values[np.isfinite(values)]
        result[metric] = float(values.mean()) if len(values) else np.nan
        result[metric + "_std"] = float(values.std()) if len(values) else np.nan
    return result


def make_splits(y, users):
    unique = np.unique(users)
    if len(unique) > 1:
        return "LOPO", [(user, np.flatnonzero(users != user), np.flatnonzero(users == user))
                        for user in unique]
    print("LOPO is impossible with one user; using 5-fold stratified within-user splits.")
    _, counts = np.unique(y, return_counts=True)
    if counts.min() < 5:
        raise ValueError("5-fold stratified evaluation needs at least 5 clips per gesture")
    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=0)
    return "stratified_5fold", [(f"{unique[0]}/fold{i + 1}", train, test)
                               for i, (train, test) in enumerate(splitter.split(np.zeros(len(y)), y))]


def few_shot(X, y, users, draws=10):
    """Enroll and test only on the held-out person's disjoint clips for each draw.

    This measures personalization from scratch, not a learned novel-class embedding.
    A k-shot score needs at least k+1 clips for EVERY class (including idle).
    """
    rng = np.random.default_rng(0)
    rows = []
    for shots in (1, 3, 5):
        shot_rows = []
        for user in np.unique(users):
            groups = [np.flatnonzero((users == user) & (y == name))
                      for name in np.unique(y[users == user])]
            if any(len(group) <= shots for group in groups):
                print(f"Skipping {user}, {shots}-shot: need at least {shots + 1} clips per gesture "
                      "to keep test clips separate.")
                rows.append(dict(protocol="few_shot", model="prototype", user=user, shots=shots,
                                 status="insufficient_clips"))
                continue
            user_rows = []
            for draw in range(draws):
                shuffled = [rng.permutation(group) for group in groups]
                train = np.concatenate([group[:shots] for group in shuffled])
                test = np.concatenate([group[shots:] for group in shuffled])
                predictions = prototype_predictions(fit_prototype(X[train], y[train]), X[test])
                row = dict(protocol="few_shot_draw", model="prototype", user=user, shots=shots,
                           draw=draw + 1, **score(y[test], predictions))
                rows.append(row)
                user_rows.append(row)
            rows.append(mean_row(user_rows, "few_shot", "prototype", user=user, shots=shots))
            shot_rows.extend(user_rows)
        if shot_rows:
            rows.append(mean_row(shot_rows, "few_shot", "prototype", shots=shots))
    return rows


def evaluate(data, out):
    X, y, users = data["X"], np.asarray(data["y"], dtype=str), np.asarray(data["user"], dtype=str)
    if not len(X) or len(X) != len(y) or len(X) != len(users):
        raise ValueError("Dataset must have matching, nonempty X, y and user arrays")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    print("Scores describe the input data only. Fake/synthetic scores are NOT glove results.")
    features = np.stack([window_features(window) for window in X])
    protocol, splits = make_splits(y, users)
    rows = []
    labels = [*np.unique(y), REJECTED]
    for name in MODELS:
        model_rows, truth, predicted = [], [], []
        for user, train, test in splits:
            predictions = predict_model(name, X, features, y, train, test)
            row = dict(protocol=protocol, model=name, user=user, **score(y[test], predictions))
            rows.append(row)
            model_rows.append(row)
            truth.extend(y[test])
            predicted.extend(predictions)
        rows.append(mean_row(model_rows, protocol, name))
        matrix = confusion_matrix(truth, predicted, labels=labels)
        fig, ax = plt.subplots(figsize=(8, 7))
        ConfusionMatrixDisplay(matrix, display_labels=labels).plot(ax=ax, colorbar=False, xticks_rotation=45)
        ax.set_title(f"{name}: {protocol} (input data only)")
        fig.tight_layout()
        fig.savefig(out / f"confusion_{name}.png", dpi=140)
        plt.close(fig)
    rows.extend(few_shot(X, y, users))
    with (out / "metrics.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    points = [r for r in rows if r["protocol"] == "few_shot" and r["user"] == "mean"]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.errorbar([r["shots"] for r in points], [r["accuracy"] for r in points],
                yerr=[r["accuracy_std"] for r in points], marker="o", capsize=4)
    ax.set(xlabel="Enrollment clips per gesture", ylabel="Accuracy (idle excluded)",
           title="Personalization from scratch: mean ± std across users/draws",
           xticks=[1, 3, 5], ylim=(0, 1.05))
    if len(points) < 3:
        ax.text(0.02, 0.05, "Missing points: insufficient held-out clips", transform=ax.transAxes)
    fig.tight_layout()
    fig.savefig(out / "shots_curve.png", dpi=140)
    plt.close(fig)
    print("protocol\tmodel\tuser\tshots\taccuracy\tmacro-F1\tidle clip FAR")
    for row in rows:
        if row["protocol"] != "few_shot_draw" and row["status"] == "ok":
            print(f"{row['protocol']}\t{row['model']}\t{row['user']}\t{row.get('shots', '')}\t"
                  f"{row['accuracy']:.3f}\t{row['macro_f1']:.3f}\t{row['false_activation_rate']:.3f}")
    print("Means weight users/folds equally. Few-shot std spans draws (and users for the mean row).")
    print("Idle FAR is per clip, not live false activations per minute. Missing metrics are NaN.")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data/processed/own.npz")
    parser.add_argument("--out", default="results/own")
    args = parser.parse_args()
    try:
        evaluate(load_npz(args.data), args.out)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
