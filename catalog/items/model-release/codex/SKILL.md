---
name: model-release
description: Use when preparing to share or publish trained weights or adapters - model card, license checks, safetensors, secret scan, versioning, Hugging Face Hub upload. Do not use for running an inference service (model-serving), measuring quality (model-eval) or releasing ordinary code packages.
---
# Model release

Scope: {{scope}}. Release only artifacts of this scope.

Preparing files is allowed. Creating a remote repository, uploading, making anything public,
tagging or announcing each needs the user's explicit approval at that step.

## 1. Identify the artifact

Name the exact files, the run that produced them (commit, config, data version) and the base
model with its revision. If the run cannot be traced, say so and put it in the card.

## 2. Licenses

Read the actual license and terms of the base model, each training dataset, and the code and
libraries involved (some, such as AGPL, reach trained models). Note commercial use limits,
attribution, naming, share-alike, gating and acceptable use terms. List conflicts and unknowns
for the user. Do not pick a license or assume one yourself.

## 3. Clean the files

- Build a fresh release folder and copy only the needed files. Exclude optimizer and scheduler
  state, checkpoints, `training_args.bin`, logs, caches, datasets and `.env`.
- Save weights as safetensors. Load the converted file and compare outputs with the original.
- Include tokenizer, chat template, preprocessor config and label mapping.
- Search every text and JSON file for tokens, keys, emails, user names and local or internal
  paths. `adapter_config.json` and `config.json` often hold the base model path.
- A model can reproduce training data. If it was trained on personal or confidential data, stop
  and ask before going further.

## 4. Model card (`README.md`)

- Metadata: license, `base_model`, datasets, language, task, as far as each is true.
- Intended use and uses that are out of scope.
- Training data: source, size, preprocessing, known gaps and biases.
- Evaluation: metric, split, per-class or per-slice numbers copied from a real run. Never invent
  or round up a number; write "not evaluated" instead.
- Limits and risks, hardware, versions, and contact if the user gives one.

## 5. Reproducible inference

Write a short example with pinned library versions and a `revision`. Run it from a clean folder
or environment against the release files, and put its real input and output in the card.

## 6. Version and upload

- Show the user the file list with sizes, the card and the target repository id.
- Check whether the repository already exists and whether it is public: a private flag only
  applies when a repository is created. Uploading to a public one publishes immediately.
- Create it private explicitly (`create_repo(..., private=True)`), then upload the release
  folder with `upload_folder` or `hf upload`. Check the commands against the installed
  `huggingface_hub`. Do not rely on a trainer's `push_to_hub` defaults.
- Use the token from the environment or login store. Never print it or write it to a file.
- Download from the Hub at the new commit hash and rerun the example.
- Tag the version and give users the commit hash to pin. Going public is a separate approval.
- A secret that was uploaded stays in history: tell the user to revoke it at once.

## 7. Report

List files, commit hash, visibility, license findings, checks run and checks not run.
