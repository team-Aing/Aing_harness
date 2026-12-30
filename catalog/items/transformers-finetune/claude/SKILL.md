---
name: transformers-finetune
description: Use when fine-tuning a language model with Hugging Face transformers, PEFT or TRL, including chat data formatting, LoRA or QLoRA setup, merging and saving adapters. Do not use for hand-written non-transformer PyTorch training (pytorch-training), YOLO (ultralytics-finetune) or apps calling a hosted model (llm-app).
---
# Transformers fine-tuning

Scope: {{scope}}. Change training and data code only inside this scope.

## 1. Versions first

Read the lock file for `transformers`, `peft`, `trl`, `accelerate`, `bitsandbytes` and `torch`.
Check argument names against the installed code (`inspect.signature`) before writing them.
Renames to watch for between versions:

- `evaluation_strategy` became `eval_strategy`
- trainer `tokenizer=` became `processing_class=`
- TRL `max_seq_length` became `SFTConfig.max_length`
- `torch_dtype=` became `dtype=` in `from_pretrained`
- newer releases deprecate `warmup_ratio` and rename `gradient_checkpointing`

`SFTConfig` defaults differ from `TrainingArguments` (precision, checkpointing, learning rate,
maximum length). Print the resolved config and read it.

## 2. Text to tokens

- Use the chat template of the base model, or the one the project defines. Training and
  inference must render the same format. Changing it for a chat model needs a reason.
- A rendered template string already holds special tokens. Tokenize it with
  `add_special_tokens=False`, or the BOS token can appear twice.
- Each training answer must end with the token that generation stops on.
- If `pad_token` is set to `eos_token`, a collator may mask every EOS in the labels, and the
  model never learns to stop. Use the attention or completion mask to mask only padding.
- Pad on the right for training unless the model docs say otherwise; pad on the left for
  batched generation.
- Causal LM models shift labels internally. Do not shift them yourself.
- Loss on the answer only: use a prompt-completion dataset, or TRL `assistant_only_loss`, which
  needs generation markers in the chat template.
- Truncation that keeps the start cuts off the answer. Count the examples over `max_length`
  (the TRL default may be far below the model's limit) and report how many lose their answer.
- With packing, confirm the model and collator keep examples from attending to each other.

Then decode one real batch: print the text, and separately only the tokens whose label is not
`-100`. That second string must be exactly what the model should learn. Show it to the user.

## 3. LoRA and quantization

- `target_modules` depends on module names. List them for this model and check the trainable
  parameter count with `print_trainable_parameters()`.
- Added tokens need resized embeddings, and the adapter must save the new rows. Reload and check.
- QLoRA: load with `BitsAndBytesConfig`, then `prepare_model_for_kbit_training` (TRL may do
  this for you). Keep the base revision and quantization settings with the adapter.
- To export full weights, load the base unquantized (bf16 or fp16), attach the adapter, then
  `merge_and_unload()`. Merging in 4-bit adds rounding error. Evaluate the merged model again,
  because training saw the quantized base.
- Use bf16 where the GPU supports it. With fp16, keep trainable weights in fp32.

## 4. Memory and length

- Gradient checkpointing needs `use_cache=False`; turn the cache back on for generation.
- In a custom loop with a frozen base, checkpointing may leave no gradient: call
  `enable_input_require_grads()`.
- Run one batch of the longest examples before the full run. Ask before long or paid jobs.

## 5. Save and reload

Save the adapter or model together with the tokenizer and chat template. Record the base model
id and commit hash. Load it in a fresh process and generate from a fixed prompt.

## 6. Evaluate by generation

Loss does not show format errors, repetition or runaway output. Generate on a held-out set with
the generation prompt added, using the settings intended for use. Compare with the untouched
base model on the same prompts. Count stops at the length limit, format failures and the task
metric, and read a sample of outputs.

## 7. License and report

Read the base model's license and the dataset terms; note limits on commercial use, naming or
redistribution. Report versions, config, the decoded sample, results and what was not run.
