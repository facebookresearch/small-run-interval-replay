# Contributing to Small-Run Interval Replay

Please follow our [Code of Conduct](CODE_OF_CONDUCT.md). Fixes to the offline
reader, its tests, and its documentation are welcome.

## Keep the replay offline

Recount the shipped joint outcomes only. Do not add row-level predictions, family or task identifiers, model weights, source data, or a workflow that refits or recalibrates a model.

Keep recorded observations separate from the frozen comparison. Do not change
an outcome or denominator to make a test pass. If the replay and record
disagree, describe the difference rather than overwriting either one.

## Propose a change

1. Start from `main`. Include tests and update the documentation for changed behavior.
2. Update `TREE.json` for changed or new reader files, then run the
   verification, replay, and tests in the [README](README.md) from a clean archive.
3. Follow the surrounding code style and complete the [Meta Contributor License
   Agreement](https://code.facebook.com/cla) if you have not already done so.

For a reader bug, include the revision, Python version, and steps using only
shipped files. Do not post private records. For security bugs, follow the
[Meta Bug Bounty reporting process](https://www.facebook.com/whitehat/) instead
of filing a public issue.

Contributions to this reader use the root [LICENSE](LICENSE).

Adapted from the Meta open source contribution guide and the Gate Delivery
Control Replay contribution notes.
