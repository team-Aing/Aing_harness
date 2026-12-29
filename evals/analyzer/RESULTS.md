# M1 analyzer accuracy

Measured on 2026-12-29 with the ten pinned repositories in `labels/`. Labels were committed before the first run.

| Run | True positives | False positives | Missed | Precision | Recall |
| --- | --- | --- | --- | --- | --- |
| First run | 62 | 1 | 2 | 98.4% | 96.9% |
| After one label correction | 63 | 0 | 2 | 100% | 96.9% |
| After the review fixes | 63 | 0 | 2 | 100% | 96.9% |

The first run is the M1 result. The analyzer was not changed between the first two runs. The review fixes made it safer on broken or hostile files and added warnings. The threshold is 90% precision.

## Label correction

`karpathy/nanoGPT` was labelled without `notebooks`, but its root contains `scaling_laws.ipynb` and `transformer_sizing.ipynb`. The label was wrong.

## Known misses

- `lkw-k/NEMO`: `llm-api`. The `groq` package is not in the package table.
- `lkw-k/Obot`: `embeddings`. The `flagembedding` package is not in the package table.

They stay unfixed here, because adding rules for these repositories would make the measurement meaningless.

## Limits

- Ten repositories are a small sample, and one author wrote both the rules and the labels. File lists were seen while choosing the repositories.
- Four repositories belong to the project owner, who has not checked their labels yet.
- No repository here is an inference-only `torch` project. Only a unit test covers that case.
- Python newer than the running interpreter can fail to parse. One file in `fastapi/full-stack-fastapi-template` uses Python 3.14 syntax and was skipped with a warning.

## Reproduce

Clone each repository into `.eval-cache/<owner>__<repo>` at the commit in its label file, then run:

```bash
uv run python evals/analyzer/measure.py --repos-dir .eval-cache
```
