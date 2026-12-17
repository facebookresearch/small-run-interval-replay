# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

"""Recount recorded prediction- and confidence-interval coverage."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

MANIFEST = "TREE.json"
FILES = (
    ".github/workflows/reader.yml",
    "CODE_OF_CONDUCT.md",
    "CONTRIBUTING.md",
    "DATA.md",
    "LICENSE",
    "README.md",
    "observations.json",
    "reference.json",
    "replay.py",
    "test_replay.py",
)
ROOT = Path(__file__).absolute().parent
MAX_FILE = 32_768
COHORTS = frozenset(("public_2d", "secondary_corpora_2d", "held_out_ladder_2d"))
REPLICATION = frozenset(("single", "seed-mean"))
LOSSES = frozenset(("digitised", "training", "validation"))
OUTCOMES = {
    "neither": (0, 0),
    "confidence_only": (1, 0),
    "prediction_only": (0, 1),
    "both": (1, 1),
}


class ReplayError(ValueError):
    pass


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unique_object(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise ReplayError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def decode(data: bytes) -> Any:
    return json.loads(data, object_pairs_hook=unique_object)


@contextmanager
def directory(name: str | Path, parent: int | None = None) -> Iterator[int]:
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def read_member(parent: int, name: str) -> bytes:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(before.st_mode)
            or stat.S_IMODE(before.st_mode) != 0o644
            or before.st_nlink != 1
            or not 0 < before.st_size <= MAX_FILE
        ):
            raise ReplayError(f"invalid type, mode, link count or size: {name}")
        data = stream.read(MAX_FILE + 1)
        after = os.fstat(stream.fileno())
        if len(data) != before.st_size or before.st_mtime_ns != after.st_mtime_ns:
            raise ReplayError(f"member changed while reading: {name}")
    return data


def require_names(parent: int, names: set[str]) -> None:
    found = set(os.listdir(parent))
    if found != names:
        raise ReplayError(f"inventory mismatch: missing={sorted(names-found)} extra={sorted(found-names)}")


def inventory(root: Path) -> dict[str, bytes]:
    names = {name for name in FILES if "/" not in name} | {MANIFEST}
    with directory(root) as top:
        require_names(top, names | {".github"})
        snapshot = {name: read_member(top, name) for name in sorted(names)}
        with directory(".github", top) as github:
            require_names(github, {"workflows"})
            with directory("workflows", github) as workflow:
                require_names(workflow, {"reader.yml"})
                snapshot[".github/workflows/reader.yml"] = read_member(workflow, "reader.yml")
    return snapshot


def render_manifest(snapshot: dict[str, bytes]) -> bytes:
    files = [
        {"path": name, "bytes": len(snapshot[name]), "sha256": sha(snapshot[name])}
        for name in FILES
    ]
    return (json.dumps({"schema": 1, "files": files}, indent=2) + "\n").encode()


def verify(root: Path, pin: str) -> dict[str, bytes]:
    if not re.fullmatch(r"[0-9a-f]{64}", pin):
        raise ReplayError("expected a lowercase SHA-256 manifest pin")
    snapshot = inventory(root)
    manifest = snapshot.pop(MANIFEST)
    if sha(manifest) != pin:
        raise ReplayError("manifest pin mismatch")
    if manifest != render_manifest(snapshot):
        raise ReplayError("manifest inventory or member digest mismatch")
    return snapshot


def counts_by_stratum(data: bytes) -> dict[str, dict[str, dict[str, int]]]:
    value = decode(data)
    if not isinstance(value, dict) or set(value) != {"joint_counts"}:
        raise ReplayError("expected joint_counts only")
    rows = value["joint_counts"]
    if not isinstance(rows, list) or not rows:
        raise ReplayError("empty or invalid joint count table")
    results: dict[str, dict[str, dict[str, int]]] = {}
    seen: set[tuple[str, str, str, str]] = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 5 or any(type(item) is not str for item in row[:4]):
            raise ReplayError("invalid joint count row")
        cohort, repl, loss, outcome, n = row
        if cohort not in COHORTS or repl not in REPLICATION or loss not in LOSSES or outcome not in OUTCOMES:
            raise ReplayError("unknown cohort, stratum or outcome")
        key = (cohort, repl, loss, outcome)
        if key in seen or type(n) is not int or not 0 < n <= 10_000:
            raise ReplayError("duplicate joint cell or invalid multiplicity")
        seen.add(key)
        ci, pi = OUTCOMES[outcome]
        by_stratum = results.setdefault(cohort, {})
        for stratum in ("all", f"rep={repl}", f"loss={loss}"):
            cell = by_stratum.setdefault(stratum, {"ci95": 0, "pi95": 0, "n": 0})
            cell["ci95"] += n * ci
            cell["pi95"] += n * pi
            cell["n"] += n
    if set(results) != COHORTS:
        raise ReplayError("missing cohort")
    return results


def replay(snapshot: dict[str, bytes]) -> dict[str, dict[str, dict[str, int]]]:
    obtained = counts_by_stratum(snapshot["observations.json"])
    expected = decode(snapshot["reference.json"])
    if json.dumps(obtained, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ReplayError("recorded coverage comparison mismatch")
    return obtained


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "replay"))
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    try:
        snapshot = verify(ROOT, args.manifest_sha256)
        result: dict[str, Any] = {"files": len(snapshot) + 1, "manifest_sha256": args.manifest_sha256}
        if args.action == "replay":
            result["coverage"] = replay(snapshot)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
