---
name: ultralytics-finetune
description: Use when preparing data for, fine-tuning, validating or exporting an Ultralytics YOLO model (detect, segment, pose, OBB, classify). Do not use for hand-written PyTorch loops (pytorch-training), language models (transformers-finetune), general data quality review (dataset-check) or serving the model (model-serving).
---
# Ultralytics YOLO fine-tuning

Scope: {{scope}}. Change training, data config and export code only inside this scope.

## 1. Read the project first

- Find the locked `ultralytics` version. Argument names, defaults and model families change
  often. Check an argument in the installed package (`yolo cfg` prints the defaults) or in docs
  for that version before using it.
- Read the dataset YAML, training scripts or commands, and earlier run folders (`args.yaml`,
  `results.csv`). Keep the model family and size already used unless the user asks to change.

## 2. Dataset

- Detect, segment, pose and OBB use a YAML with `path`, `train`, `val`, optional `test`, and
  `names` (ids from 0). Read the resolved paths in the log: a relative `path` may be resolved
  against the Ultralytics datasets directory setting, not against your current folder.
- The label file is found by replacing the `images` folder in the image path with `labels` and
  the extension with `.txt`. A wrong layout turns images into background without stopping.
- Classify takes a folder (`train/<class>/`, `val/<class>/`), not this YAML.
- One row per object, coordinates divided by image width or height (0 to 1):
  - detect: `class cx cy w h`
  - segment: `class x1 y1 x2 y2 x3 y3 ...`
  - pose: `class cx cy w h` then `x y` or `x y visibility` per keypoint; the YAML needs
    `kpt_shape`, and `flip_idx` when left and right keypoints swap under a mirror
  - OBB: `class x1 y1 x2 y2 x3 y3 x4 y4`
- Before training, check the scan line in the log: images found, backgrounds, corrupt. Compare
  with the expected counts, and look at the saved `train_batch*.jpg` and label plots.

## 3. Training settings

- Start from pretrained weights of the same task (the plain, `-seg`, `-pose`, `-obb` or `-cls`
  variant). A `.yaml` model file alone starts from random weights.
- `imgsz`: judge from object size after resizing. Small objects may vanish at the default.
- `batch=-1` sizes the batch to GPU memory on a single GPU only. With several GPUs set a number
  divisible by the GPU count. Record the batch actually used.
- `optimizer=auto` picks learning rate and momentum itself and ignores `lr0` and `momentum`.
  To tune them, name the optimizer.
- `freeze` helps with little data; compare against an unfrozen run on validation.
- Check augmentations that change the meaning, some of them on by default: `fliplr` and
  `flipud` for text, arrows or left/right classes, color jitter when color is the label.
- `close_mosaic` turns mosaic off for the last epochs. With fewer epochs than planned, check
  that it still falls inside the run.
- On Windows, call training under `if __name__ == "__main__":`.
- Ask before long or paid runs.

## 4. Runs and resume

- Take the run folder from the log or the returned object; do not assume `runs/detect/train`.
- Resume an interrupted run by loading its `last.pt` and calling `train(resume=True)`. Resume
  cannot raise `epochs` or continue a finished run. For more training, start a new run from
  `best.pt`.

## 5. Validate

- Report per-class metrics and instance counts, not only mean mAP. In `metrics.box.maps`,
  classes absent from the split hold the overall mean; use `ap_class_index`.
- `best.pt` is chosen on the training `val` split. Keep `test` for one final
  `val(split="test")`.
- Do not pass a high `conf` to `val`: it cuts the precision-recall curve and lowers mAP. Pick
  the deployment threshold from the validation F1 or PR curves, per class if the costs differ,
  and pass it to prediction explicitly.

## 6. Export and parity

1. Export to the target runtime. Precision arguments were renamed between versions (`half` and
   `int8` versus `quantize`), so check the locked one. INT8 needs representative calibration data.
2. Run `val` on both `best.pt` and the exported file, same split, `imgsz` and `rect=False`.
3. Compare per-class metrics, and predictions on a few images at the deployment threshold.
4. Check who does NMS: the exported graph or the serving code. It depends on the head and the
   export arguments.

## 7. License and report

Ultralytics states that its code and the models trained with it are AGPL-3.0 unless an
Enterprise License is held. Tell the user before this goes into a closed or networked product;
do not decide the legal question yourself. Report the version, command, run folder, per-class
results, parity differences and every step you did not run.
