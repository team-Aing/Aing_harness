---
name: model-eval
description: Use when measuring, comparing or reporting the quality of a trained model - choosing metrics, baselines, per-class or per-slice results, thresholds, calibration, error analysis. Do not use to debug a training run from its curves (training-diagnoser), check raw data (dataset-check) or find split leakage (leakage-checker).
---
# Model evaluation

Scope: {{scope}}. Change evaluation code only inside this scope.

## 1. Define the decision

Ask or read what the model decides and which mistake costs more. Choose one primary metric and
the limits others must meet, before looking at results. Read the existing evaluation code and
earlier reports, and keep their definitions unless wrong; if you change one, rerun the old model.

- Imbalanced classes: accuracy hides failures. Use per-class precision and recall, and a
  precision-recall view.
- State the averaging (macro, micro, weighted), IoU thresholds, `k`, and text normalization.
- Test metric code on a tiny case with a hand-computed answer. Check the label id mapping.

## 2. Baselines

Compare with what the model must beat: majority class or mean, a simple model or rule, the
pretrained model before fine-tuning, and the currently deployed model. All use the same
examples and scoring code.

## 3. Run it correctly

- Same preprocessing as training, without random augmentation; the same tokenizer and template.
- Evaluation mode, no gradients. Count the examples scored: dropped last batches, skipped errors
  and duplicated samples in distributed evaluation change the number.
- Choose thresholds, checkpoints, prompts and postprocessing on validation. Run test once,
  after that. If test results lead to a change, say the number is now optimistic.

## 4. Break it down

- Per class and per meaningful slice (source, device, language, length, object size, group),
  each with its count. Say when a count is too small to conclude anything.
- Uncertainty: bootstrap confidence intervals on the test examples, resampling by group (patient,
  video, document) when examples are not independent. Several training seeds measure a different
  thing, training variance; say which one you report.
- Compare two models on the same examples and look at the paired differences.
- Where scores are used as probabilities, plot reliability and fit calibration on validation.

## 5. Error analysis

Read real mistakes, not only counts. Take a seeded random sample of errors plus the most
confident ones. Group them by cause: wrong label, ambiguous, input quality, confusion between
two classes, missing context. Count each group, and name the next action for the largest.
Use validation errors to guide changes, not test errors.

## 6. Report

Make it reproducible:

- model checkpoint, commit, data version and split, command, config, seed, versions
- primary metric with interval, baselines, per-class and per-slice table
- threshold and how it was chosen
- error groups with example ids, without personal data
- what was not evaluated and where the test data differs from real use

Save it where the project keeps results. Ask before a long or paid evaluation run.
