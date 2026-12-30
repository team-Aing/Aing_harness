---
name: model-serving
description: Use when building, changing or reviewing code that serves model inference - an API, worker or batch service - including loading, batching, concurrency, latency and memory. Do not use for training, calling a hosted LLM API (llm-app), or publishing weights and model cards (model-release).
---
# Model serving

Scope: {{scope}}. Change serving code only inside this scope.

## 1. Read first

Find the server framework, inference runtime and versions, how it is launched (process and
thread counts), target hardware, expected load and latency goal, and the training preprocessing.
Keep the existing runtime. If there is no latency or load goal, ask for one.

## 2. Loading

- Load once per process at startup, not per request. Each worker process holds its own copy, so
  count workers times model memory against the GPU and RAM.
- Pin the model version or hash. Do not download "latest" at startup.
- Prefer safetensors or an exported graph. Pickle files run code when loaded: load only trusted
  ones, keep `torch.load` at `weights_only=True`, and ask before enabling remote model code.
- PyTorch: `model.eval()` and `torch.inference_mode()` around inference. The mode context is per
  thread, so put it in the function that runs the model.
- Warm up with realistic shapes before reporting ready.

## 3. Same behavior as training

Share or port the exact preprocessing and postprocessing: resize and padding, color order,
scaling, tokenizer, label mapping, thresholds. Add a test that sends fixed inputs through the
server and compares with the evaluation code within a stated tolerance.

## 4. Concurrency and batching

- Blocking inference inside `async def` stops the whole event loop, health checks included. Run
  it in a thread or process pool, or a sync handler, or a separate inference worker.
- A thread pool allows many simultaneous GPU calls. Bound them with a queue or semaphore.
- On CPU, workers times runtime threads should not exceed the cores available to the container.
- Batch only if measurements show a gain: set a maximum size and wait time, and check that
  padding does not change results. For LLMs, prefer the batching of an existing serving engine.

## 5. Limits and failure

- Limit body size, image pixels after decoding, sequence length, items per request and
  generated tokens. Reject with a clear client error.
- Bound the queue and reject when full. Set timeouts, and stop work for abandoned requests.
- On GPU out-of-memory, fail that request and keep or restart the worker on purpose.
- Liveness says the process runs. Readiness says the model is loaded and warm.
- Do not log raw inputs that may hold personal data.
- Return the model version in the response or a header, and log it with latency.

## 6. Measure

Load test the running server with the project's tool, or a small script, at expected and peak
concurrency with realistic inputs, after warm-up. Report throughput, error rate, p50, p95, p99,
peak memory, hardware and settings. Include queue time. When timing GPU code directly, call
`torch.cuda.synchronize()` around the timed part. Never load test production or paid
infrastructure without approval.

## 7. Report

State what changed, the parity test result, measurements before and after, and what was not
tested, such as the real hardware.
