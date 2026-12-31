---
name: pytorch-training
description: Use when writing, changing or reviewing a PyTorch training or fine-tuning loop, checkpoint saving, or training resume. Do not use for inference-only or serving code, data exploration, or training in other frameworks.
---
# PyTorch training

Scope: {{scope}}. Change training code only inside this scope. Read elsewhere when it is imported.

## 1. Read the project before writing

Do not assume a layout, a version or a default. Read what exists:

- The README and any docs on how training is launched.
- The dependency file and lock file for the PyTorch, CUDA and Lightning or Accelerate versions.
  Use only APIs that exist in the locked version.
- Training configs (YAML, TOML, JSON, argparse or dataclass defaults).
- The current training script, dataset class, model definition and evaluation code.

If a trainer library owns the loop, configure it instead of writing a second loop.
Report what you found and what you could not find before changing behavior.
Keep the project's config system, logging tool and naming.

## 2. Training loop

Check each point in the code and cite the line:

1. `model.train()` is set before training and `model.eval()` before validation, and training
   mode is restored after validation.
2. Validation and test run under `torch.inference_mode()` or `torch.no_grad()`.
3. `optimizer.zero_grad()` runs once per optimizer step, not once per micro-batch when
   gradients are accumulated.
4. With accumulation, the loss is divided so the gradient matches one large batch. Handle the
   last incomplete group of the epoch: step it or drop it on purpose.
5. With AMP, the forward pass and loss run under `torch.autocast`. `backward()` is outside it.
6. With `GradScaler` (float16): `scale(loss).backward()`, then `unscale_` before gradient
   clipping, then `scaler.step`, then `scaler.update`. bfloat16 does not need a scaler.
7. The scheduler steps in the unit it was configured for (optimizer step or epoch), after the
   optimizer.
8. Logged losses use `.item()` or `.detach()`, so graphs are not kept alive.
9. In distributed runs, the sampler gets `set_epoch`, only rank 0 writes files, and metrics are
   reduced across ranks.

## 3. Seeds and configuration

- Seed `random`, NumPy, `torch` and CUDA from one configured value.
- Give the `DataLoader` a seeded `generator` and a `worker_init_fn` when workers use randomness.
- Enable deterministic algorithms only if the project asks for it, and state the speed cost.
- At run start, save the resolved configuration (after command line overrides), the seed, the
  Git commit and dirty state, the library versions and the dataset version or file list hash.
- Never write tokens or other secrets into that record.

## 4. Checkpoints

A checkpoint that can resume training holds all of:

- model state (unwrap DDP or compiled wrappers consistently)
- optimizer, scheduler and scaler state
- global step, epoch and position inside the epoch
- RNG state for `random`, NumPy, `torch` and each CUDA device
- best metric so far and the resolved configuration

Write to a temporary file and rename it, so an interrupted save does not destroy the last good
checkpoint. Load with `map_location` and, for state dicts, `weights_only=True`. NumPy and Python
RNG states may need an explicit safe-globals allowlist. Do not turn the check off for a file
from an unknown source. Keep checkpoints out of Git.

## 5. Verify resume

Saving is not proof. Run a short comparison when the hardware allows it:

1. Train N+M steps from a fixed seed and record the loss at each step.
2. Train N steps, save, start a new process, load, and train M more steps.
3. Compare the last M losses and the learning rates. They should match within the tolerance
   expected for nondeterministic kernels. A jump at step N means some state was not restored.

## 6. Smoke test: overfit one batch

Before a long run, train on one fixed batch with augmentation and dropout off for a few hundred
steps. The loss should approach zero (or the known floor for the loss function). If it does not,
check labels, the loss input shape and type, frozen parameters, the learning rate and whether
gradients are non-zero. Put this behind a flag or a test so it does not change normal runs.

## 7. Test set

- Choose hyperparameters, thresholds, checkpoints and early stopping on validation data only.
- Run the test set once, after those choices are fixed. If it influenced a choice, say that the
  reported test number is no longer an unbiased estimate.
- If there is no validation split, say so and propose one before tuning.

## 8. Report

State what changed, which checks you ran with their output, which you could not run (no GPU, no
data) and why, and any remaining risk. Do not claim a run succeeded if you did not run it.
Ask before starting a long or paid training job.
