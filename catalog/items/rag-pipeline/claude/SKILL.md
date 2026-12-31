---
name: rag-pipeline
description: Use when building or changing retrieval-augmented generation - document parsing, chunking, embeddings, vector search, reranking, citations - or when answers are wrong or miss documents. Do not use for LLM calls without retrieval, prompt or output handling alone (llm-app), or training an embedding or language model.
---
# RAG pipeline

Scope: {{scope}}. Change ingestion, retrieval and answering code only inside this scope.

## 1. Read the pipeline

Find the loaders, parser, splitter, embedding model and revision, vector store and index
settings, query code, prompt and the lock file. Keep the existing store and framework. Ask
before adding one, sending documents to a new outside service, or re-embedding a large corpus.

## 2. Evaluation set before changes

- Collect questions with the source document and passage that answers each. Use real questions
  from the user or logs where allowed; mark generated ones and have a person spot-check them.
- Include questions with no answer in the corpus, questions needing two passages, exact
  identifiers (codes, names), and the languages users use.
- Label source passages by document and position or quoted text, not by chunk id, so the set
  survives rechunking. Keep part of it unused while tuning.
- Run the current pipeline and save the baseline.

## 3. Measure retrieval and answers separately

- Retrieval: recall@k and MRR against the labeled passages, with k equal to what reaches the
  model. No language model is needed for this.
- Answers: correct, supported by the retrieved text, cites the right source, refuses when it
  should. If a model grades, check a sample of its grades by hand.
- For each failure, say which stage lost it: not in the corpus, parsed wrong, split, not
  retrieved, cut before the prompt, or retrieved and answered wrong.

## 4. Ingestion and index

- Read parsed output for real files: tables, columns, headers, footers and scanned pages.
- Keep title and section with each chunk, and store source, position, version and access rights.
- Measure chunk length with the embedding model's tokenizer. Text over its limit is often cut
  without an error.
- Use the same embedding model and revision for documents and queries, with the prefix,
  instruction or input type each side requires. Read the model card or API docs for this.
- Match the distance metric and normalization to the model; check how the store scores.
- A change of model, chunking or parsing builds a new, versioned index. Switch after it passes
  the evaluation, and keep the old one for rollback.
- Updated and deleted documents must update or remove their chunks.
- Approximate indexes can miss results, especially with filters. Compare against exact search
  on the evaluation questions.

## 5. Retrieval and answering

- Add hybrid search, reranking, query rewriting or larger k one at a time, and keep each only
  if it improves the numbers enough for its latency and cost.
- Enforce access control as a filter inside the retrieval query, from the authenticated user,
  never as a prompt instruction. Apply it to caches too. Test with a user who must not see a
  document.
- Retrieved text is untrusted. Delimit it, tell the model it is data, and do not let it trigger
  tools or choose links and recipients. Delimiting reduces injection but does not prevent it.
- Build citations from ids of the chunks actually supplied, and reject ids that were not.
- Define the no-answer behavior and test it. A similarity threshold must be tuned on the
  evaluation set and re-tuned after any model change.

## 6. Report

Give the baseline and new retrieval and answer numbers on the same set, its size, failures by
stage, latency and cost per query, and what was not measured.
