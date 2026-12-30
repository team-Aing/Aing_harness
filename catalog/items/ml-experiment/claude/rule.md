---
paths: {{paths}}
---
# ML experiments

## Before a run

- State the question, the one thing that changes from the baseline run, and the metric that
  decides. Change one thing per run; if several must change together, call it one bundle and
  draw no conclusion about its parts.
- Ask the user before starting a long, multi-GPU or paid job. Give the command, the estimated
  time and cost, and how you estimated them. Do a short smoke run first.

## Record with every run

Use the project's tracker or run folder. Do not add a new tracking tool without approval.

- the resolved config, after defaults and command line overrides
- the seed or seeds
- the Git commit, and the diff if the tree is dirty
- the data version: a tag, or a hash of the file list
- library and CUDA versions, hardware, and the base checkpoint revision
- metrics, and where the weights are

Never record tokens or secrets.

## Comparing runs

- Tune and select on validation data. Never choose a setting, threshold, epoch or checkpoint
  by looking at test results. Run the test set once, after the choices are fixed.
- Compare against a baseline measured with the same data, preprocessing and evaluation code.
- Do not call a difference an improvement from one seed when it is within seed-to-seed spread.
  Run several seeds, or say the result is from a single run.
- If the data, split or metric code changed, old numbers are not comparable. Rerun the baseline.

## Keeping history

- Keep failed, diverged and worse runs with a note on what happened. Do not overwrite or delete
  run folders or checkpoints without approval.
- Report every run of a comparison, not only the best one.
