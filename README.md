# Small-run interval coverage replay

This reader recounts how often a recorded 95% confidence interval and a recorded 95% prediction interval contained the target in *Deciding From Small Runs*. It covers three recorded two-dimensional cohorts and the original replication and loss-type breakdowns. It does not refit a model, calibrate a decision rule or show that either interval attains 95% coverage on new data.

## Run the reader

Use Linux and CPython 3.12. Nothing needs to be installed or downloaded. Start in a clean extraction of the reader, not a Git working copy. The files must have mode `0644`. Set `READER_PIN` to the SHA-256 of `TREE.json` from the reviewed source or an independently obtained receipt.

```sh
python3.12 -I -B replay.py verify --manifest-sha256 "$READER_PIN"
python3.12 -I -B replay.py replay --manifest-sha256 "$READER_PIN"
python3.12 -I -B -c 'import sys, unittest; sys.path.insert(0, "."); unittest.main(module="test_replay", verbosity=2)'
python3.12 -I -B replay.py verify --manifest-sha256 "$READER_PIN"
```

A successful replay prints the two numerators (`ci95`, `pi95`) and their shared denominator (`n`) for each cohort or stratum. To get a rate, divide by that same stratum's `n`. The program exits nonzero if the package is incomplete, a pin is wrong or the reconstructed counts disagree with the frozen reference. The workflow checks the extracted commit against its own manifest; pin the manifest independently to verify identity against a particular review.

See [DATA.md](DATA.md) for the input and comparison contract. This is an internal review candidate, not a release. The code license does not establish release or anonymous reviewer access.

## License

The reader code uses the MIT license in [LICENSE](LICENSE).
