---
name: llm-app
description: Use when adding or changing code that calls a language model - prompts, model choice, structured output, retries, streaming, tool use, cost logging or prompt regression tests. Do not use for retrieval, chunking or embeddings (rag-pipeline), training a model (transformers-finetune) or hosting weights (model-serving).
---
# LLM application

Scope: {{scope}}. Change model-calling code and prompts only inside this scope.

## 1. Read the project and the provider docs

Find the SDK and locked version, the existing client wrapper, prompts, config and tests. Keep
the provider and wrapper. Check model ids, parameters, limits and structured output support in
the provider's current docs or the installed SDK types, not from memory. If you could not check,
say so.

## 2. Prompts and model

- Keep prompts in versioned files or one module, with named placeholders.
- Pin the model id in config, using a dated or versioned id where offered. Never change it as a
  side effect of another task.
- Keep instructions separate from user input, files and web content: put untrusted text in its
  own message or clearly delimited block, and never splice it into the system instructions.
- Keys come from the environment or secret store. They stay on the server side.

## 3. Output

- For output that code reads, use the provider's structured output or tool schema if the model
  supports it, and still validate with the project's schema library.
- Check the stop reason first. A length cut or a refusal is not a parsing problem, and the same
  request will usually fail the same way.
- On invalid output, retry a fixed small number of times, then return a defined error.
- Valid shape is not correct content. Check ids, ranges and references against real data.
- Treat output as untrusted input: no direct use in SQL, shell, HTML or file paths.

## 4. Calls

- Set a timeout. Retry only rate limits, overload, server errors and connection failures, with
  backoff and jitter, honoring `retry-after`. Not authentication or invalid request errors.
- Many SDKs already retry. Count both layers so attempts do not multiply.
- A retry after a tool ran or a record was written must not do it twice.
- Streaming: handle errors and disconnects midway, cancel the upstream call when the client
  leaves, and do not act on partial structured output.

## 5. Tools and permissions

- Give the model only the tools the feature needs, with narrow parameters.
- Authorize each call in code as the current user. The model's arguments are not authorization.
- Require confirmation for sending, deleting, buying and publishing.
- Limit steps, total tokens and time per request.

## 6. Cost and logging

Log model id, prompt version, input, output and cached token counts, latency, retries, stop
reason and request id. Do not log prompt or response text, personal data or keys unless the
project has an approved policy for it. Take prices from config or current provider docs.

## 7. Regression before changes

- Keep a small evaluation set: normal cases, edge cases, injection attempts, past failures.
- Run it on the current version, change the prompt or model, run again, and compare per case.
  Run repeated samples where output varies.
- Ask before runs that cost real money, with an estimate of the number of calls.
- Unit tests mock the provider; the evaluation run is separate.

## 8. Report

State what changed, the before and after results, cost and latency per request, and which
behavior was not tested against the real API.
