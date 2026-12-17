# Recorded coverage inputs

`observations.json` records the joint outcome of the two 95% intervals. Each row names a cohort, replication type, loss type, outcome and positive multiplicity. The four outcomes are neither interval includes the target, confidence interval only, prediction interval only, and both. These multiplicities count prediction records, not models, independent families, runs, or decision-rule questions. Boundaries in the original inclusion test were inclusive.

The three cohorts are primary public two-dimensional predictions, secondary two-dimensional corpora, and the held-out two-dimensional ladder. `seed-mean` labels the held-out ladder or targets with multiple observed seeds; `single` labels the rest. `digitised`, `training` and `validation` distinguish target loss sources. Each record contributes once to its cohort total, once to that cohort's replication breakdown, and once to its loss-type breakdown. Do not sum those three views together.

The reader sums each count into the appropriate denominator and into the confidence and prediction numerators implied by its joint outcome. It then compares every cohort and stratum to the separate `reference.json` projection from the frozen v9 analysis summary. The reference is not a producer input.

Only grouped outcomes are included. There are no raw tables, data acquisition scripts, family or task names, predictions, model weights or training records. The package does not recompute interval endpoints, quantify fresh uncertainty, replay sequential decisions, or reproduce the complete paper.
