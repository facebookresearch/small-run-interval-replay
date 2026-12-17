# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

"""Exercise the portable reader on the real recorded coverage slice."""

from __future__ import annotations

import importlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch

if TYPE_CHECKING or __package__:
    from . import replay
else:
    replay = importlib.import_module("replay")


class CoverageTest(unittest.TestCase):
    packaged_root = Path(__file__).absolute().parent

    def setUp(self) -> None:
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temp) / "reader"
        for name in (*replay.FILES, replay.MANIFEST):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((self.packaged_root / name).read_bytes())
            p.chmod(0o644)
        self.pin = replay.sha((self.root / replay.MANIFEST).read_bytes())

    def repin(self) -> str:
        manifest = replay.render_manifest(replay.inventory(self.root))
        (self.root / replay.MANIFEST).write_bytes(manifest)
        return replay.sha(manifest)

    def mutate_counts(self, *, duplicate: bool = False) -> None:
        source = self.root / "observations.json"
        table = json.loads(source.read_bytes())
        rows = table["joint_counts"]
        if duplicate:
            rows.append(rows[0])
        else:
            rows[0][-1] += 1
        source.write_text(json.dumps(table))

    def test_repeat_real_replay(self) -> None:
        first = replay.verify(self.root, self.pin)
        got = replay.replay(first)
        self.assertEqual(replay.replay(replay.verify(self.root, self.pin)), got)
        self.assertEqual(replay.verify(self.root, self.pin), first)

    def test_counts_do_not_read_the_comparand(self) -> None:
        snapshot = replay.verify(self.root, self.pin)
        actual = replay.counts_by_stratum(snapshot["observations.json"])
        original = replay.decode
        with patch.object(replay, "decode", wraps=original) as decode:
            self.assertEqual(replay.replay(snapshot), actual)
        self.assertEqual(decode.call_args_list[0].args, (snapshot["observations.json"],))
        self.assertEqual(decode.call_args_list[1].args, (snapshot["reference.json"],))
        self.assertEqual(decode.call_count, 2)

    def test_joint_outcomes_and_margins(self) -> None:
        a = ["public_2d", "seed-mean", "validation"]
        rows = [
            [*a, "neither", 1],
            [*a, "confidence_only", 2],
            [*a, "prediction_only", 4],
            [*a, "both", 8],
            ["secondary_corpora_2d", "single", "training", "both", 1],
            ["held_out_ladder_2d", "seed-mean", "validation", "neither", 1],
        ]
        got = replay.counts_by_stratum(json.dumps({"joint_counts": rows}).encode())
        self.assertEqual(
            got["public_2d"],
            dict.fromkeys(("all", "rep=seed-mean", "loss=validation"), {"ci95": 10, "pi95": 12, "n": 15}),
        )

    def test_repin_does_not_hide_denominator_change(self) -> None:
        self.mutate_counts()
        snapshot = replay.verify(self.root, self.repin())
        with self.assertRaisesRegex(replay.ReplayError, "coverage comparison mismatch"):
            replay.replay(snapshot)

    def test_duplicate_cell_and_keys(self) -> None:
        self.mutate_counts(duplicate=True)
        with self.assertRaisesRegex(replay.ReplayError, "duplicate joint cell"):
            replay.replay(replay.verify(self.root, self.repin()))
        with self.assertRaisesRegex(replay.ReplayError, "duplicate JSON key"):
            replay.counts_by_stratum(b'{"joint_counts":[],"joint_counts":[]}')

    def test_wrong_pin_and_modified_bytes(self) -> None:
        with self.assertRaisesRegex(replay.ReplayError, "manifest pin mismatch"):
            replay.verify(self.root, "0" * 64)
        self.mutate_counts()
        with self.assertRaisesRegex(replay.ReplayError, "member digest mismatch"):
            replay.verify(self.root, self.pin)

    def test_extra_and_missing_members(self) -> None:
        noise = self.root / ".github/workflows/other.yml"
        noise.touch()
        with self.assertRaisesRegex(replay.ReplayError, "inventory mismatch"):
            replay.verify(self.root, self.pin)
        noise.unlink()
        (self.root / "reference.json").unlink()
        with self.assertRaisesRegex(replay.ReplayError, "inventory mismatch"):
            replay.verify(self.root, self.pin)

    def test_hardlink_symlink_and_mode(self) -> None:
        member = self.root / "reference.json"
        other = self.root.parent / "other"
        shutil.copyfile(member, other)
        member.unlink()
        member.symlink_to(other)
        with self.assertRaises(OSError):
            replay.verify(self.root, self.pin)
        member.unlink()
        os.link(other, member)
        with self.assertRaisesRegex(replay.ReplayError, "link count"):
            replay.verify(self.root, self.pin)
        other.unlink()
        member.chmod(0o600)
        with self.assertRaisesRegex(replay.ReplayError, "mode"):
            replay.verify(self.root, self.pin)

    def test_noncanonical_manifest_is_rejected_even_repinned(self) -> None:
        path = self.root / replay.MANIFEST
        changed = path.read_bytes().replace(b'"path": "DATA.md"', b'"path": "../DATA.md"')
        self.assertNotEqual(changed, path.read_bytes())
        path.write_bytes(changed)
        with self.assertRaisesRegex(replay.ReplayError, "manifest inventory"):
            replay.verify(self.root, replay.sha(changed))
