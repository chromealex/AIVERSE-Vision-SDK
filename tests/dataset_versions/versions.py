"""Fingerprint a prepared snapshot. Never load, copy or deploy weights.

Use separate directories containing regular files, with identical weight names
for compatible revisions. Run from tests/dataset_versions, for example:

python3 versions.py record /tmp/v1 --model parcel-head --revision 1 \
    --weights head.pt --labels test.json --metrics score.json
python3 versions.py record /tmp/v2 --model parcel-head --revision 2 \
    --weights head.pt --labels test.json --metrics score.json --previous /tmp/v1
python3 versions.py verify /tmp/v2
python3 versions.py check-rollback /tmp/v2 /tmp/v1

The current manifest is a trusted local record. Keep it under version control.
A digest verifies file identity, not model quality or provenance of a score.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

MANIFEST = "vision-version.json"


def artifact(root, name):
    if (not isinstance(name, str) or not name or Path(name).name != name
            or name in (".", "..") or "\\" in name or ":" in name):
        raise ValueError(f"expected a plain filename: {name!r}")
    path = root / name
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise ValueError(f"missing, empty or unsafe file: {path}")
    return path


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def describe(root, model, revision, weights, labels, metrics, previous):
    if not all(isinstance(s, str) and s.strip() for s in (model, revision)):
        raise ValueError("model and revision are required")
    if not isinstance(weights, list) or not weights:
        raise ValueError("expected weight filenames")
    names = [*weights, labels, metrics]
    paths = [artifact(root, name) for name in names]
    if MANIFEST in names or len(set(names)) != len(names):
        raise ValueError("artifact filenames must be distinct")
    annotations = json.loads(paths[-2].read_bytes())
    if not isinstance(annotations, (dict, list)) or not annotations:
        raise ValueError("expected non-empty JSON annotations")
    report = json.loads(paths[-1].read_bytes())
    if not isinstance(report, dict):
        raise ValueError("expected a JSON metrics object")
    summary = report.get("summary", report)
    if not isinstance(summary, dict) or not summary or not any(
            type(x) in (float, int) for x in summary.values()):
        raise ValueError("expected a numeric metrics summary")
    for value in summary.values():
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
            raise ValueError("metrics must be finite numbers or null")
    if previous is not None and (not isinstance(previous, str) or len(previous) != 64
                                 or any(c not in "0123456789abcdef" for c in previous)):
        raise ValueError("invalid predecessor digest")
    return dict(schema="vision-version-v1", model=model, revision=revision,
                weights=sorted(weights), labels=labels, metrics=metrics, summary=summary,
                sha256={p.name: fingerprint(p) for p in paths}, previous=previous)


def encode(doc):
    return json.dumps(doc, sort_keys=True, indent=2, allow_nan=False) + "\n"


def verify(root):
    path = artifact(root, MANIFEST)
    doc = json.loads(path.read_bytes())
    fields = ("model", "revision", "weights", "labels", "metrics", "previous")
    if not isinstance(doc, dict) or not all(k in doc for k in fields):
        raise ValueError("incomplete manifest")
    actual = describe(root, *(doc[k] for k in fields))
    if encode(actual) != encode(doc):
        raise ValueError(f"snapshot does not match manifest: {root}")
    return actual


def compatible(current, prior):
    if current["model"] != prior["model"] or current["weights"] != prior["weights"]:
        raise ValueError("model or weight filenames differ")
    if current["revision"] == prior["revision"]:
        raise ValueError("revisions must differ")


def digest(doc):
    return hashlib.sha256(encode(doc).encode()).hexdigest()


def record(root, model, revision, weights, labels, metrics, previous=None):
    prior = verify(previous) if previous is not None else None
    doc = describe(root, model, revision, weights, labels, metrics,
                   digest(prior) if prior else None)
    if prior:
        compatible(doc, prior)
    with (root / MANIFEST).open("x", encoding="utf-8") as out:
        out.write(encode(doc))
    return doc


def check_rollback(root, target):
    current, prior = verify(root), verify(target)
    compatible(current, prior)
    if current["previous"] != digest(prior):
        raise ValueError("target is not the recorded predecessor")
    return dict(dry_run=True, model=current["model"], current=current["revision"],
                target=prior["revision"], target_sha256=digest(prior),
                same_labels=current["sha256"][current["labels"]] == prior["sha256"][prior["labels"]],
                current_metrics=current["summary"], target_metrics=prior["summary"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("record", "verify", "check-rollback"):
        sub = commands.add_parser(name)
        sub.add_argument("root", type=Path)
        if name == "record":
            for key in ("model", "revision", "labels", "metrics"):
                sub.add_argument("--" + key, required=True)
            sub.add_argument("--weights", nargs="+", required=True)
            sub.add_argument("--previous", type=Path)
        if name == "check-rollback":
            sub.add_argument("target", type=Path)
    args = vars(parser.parse_args())
    command = {"record": record, "verify": verify, "check-rollback": check_rollback}[args.pop("action")]
    try:
        print(encode(command(**args)), end="")
    except (OSError, ValueError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
