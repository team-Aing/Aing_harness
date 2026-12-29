# M1 Analyzer CLI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Status:** Approved on 2026-12-29. Execution: superpowers:executing-plans.

**Goal:** A command that reads a local Git clone and reports the stacks, tools, and signals of each directory, with evidence.

**Architecture:** A pure core takes a `Snapshot` (file list plus selected contents) and returns an `Analysis`. A separate Git adapter builds the snapshot from committed objects, so the working tree is never read and no target code runs. In M5 the API will build the same `Snapshot` from GitHub.

**Tech Stack:** Python 3.12, uv workspace, pytest, ruff, PyYAML, packaging.

**Spec:** `spec.md` sections 6, 11, 13, and 14, as amended in v3.

## Global Constraints

- "The analyzer and recommender take plain data and make no network calls."
- "Never execute code from target repositories." Parse with `ast`, `json`, `tomllib`, and `yaml.safe_load` only.
- "Never report missing evidence as proof that a stack is absent."
- `torch` alone never produces `training_code`.
- Paths are POSIX style and relative to the repository root. The root unit is `.`.
- Output is deterministic: sort units, findings, evidence, and warnings.
- `MAX_SOURCE_FILES_PER_UNIT = 40` and `MAX_FILE_BYTES = 1_048_576`.
- Must work on Windows, macOS, and Linux. Manage dependencies with `uv` only.

## Review Focus

1. A broken `pyproject.toml` or `package.json`: keep analyzing and add a warning. (Task 4)
2. `model.train()` in PyTorch, which only sets a mode: must not count as a YOLO training call. (Task 3)
3. Python 2 syntax or a corrupt notebook: skip that file with a warning. (Task 3, Task 4)
4. Non-ASCII file names, symlinks, and submodules in a clone: names stay intact, links are not followed. (Task 5)
5. An empty repository or a path that is not a Git repository: a short error and exit code 2, no traceback. (Task 5)

## Changes after review

- `parse_dependencies` returns `Dependencies(names, unread, includes)`, and `CodeFacts` has `skipped_cells`. Spec section 6.3 requires warnings for everything left out.
- `units.py` also exports `is_repository_path`. Invalid paths are skipped with a warning.

## Vocabulary

These are the only names the analyzer may output. Labels use the same names.

| Kind | Names |
| --- | --- |
| Stacks | `python`, `fastapi`, `pytorch`, `ultralytics`, `transformers`, `peft`, `embeddings`, `vector-db`, `llm-api`, `typescript`, `react`, `nextjs`, `nestjs`, `java`, `kotlin`, `spring`, `rust` |
| Tools | `ruff`, `eslint`, `oxlint`, `prettier`, `jest`, `gradle`, `ktlint`, `spotless` |
| Signals | `training_code`, `dataset_config`, `model_serving`, `notebooks` |

## Files

| File | Responsibility |
| --- | --- |
| `pyproject.toml` | uv workspace, dev tools, pytest and ruff settings |
| `packages/analyzer/pyproject.toml` | Package `aing-analyzer`, script `aing-analyze` |
| `packages/analyzer/src/aing_analyzer/models.py` | Plain data types |
| `.../units.py` | Ignore rules, unit discovery, file ownership |
| `.../dependencies.py` | Dependency names from each file format |
| `.../rules.py` | Tables mapping packages and files to findings |
| `.../code_signals.py` | Imports and training calls from Python and notebooks |
| `.../analyze.py` | `select_files` and `analyze` |
| `.../git_source.py` | Snapshot from a local clone |
| `.../cli.py` | Arguments, JSON output, exit codes |
| `evals/analyzer/measure.py` | Precision and recall |
| `evals/analyzer/labels/*.json` | Hand labels |
| `tests/analyzer/` | Tests, with fixtures as in-memory snapshots |

---

### Task 1: Workspace, data types, and unit discovery

**Files:** Create both `pyproject.toml` files, `models.py`, `units.py`, `__init__.py`, `tests/analyzer/conftest.py`, `tests/analyzer/test_units.py`.

**Interfaces — Produces:**

```python
Strength = Literal["strong", "weak"]

@dataclass(frozen=True)
class FileEntry:
    path: str
    size: int

@dataclass(frozen=True)
class Snapshot:
    commit: str
    files: tuple[FileEntry, ...]
    truncated: bool
    contents: Mapping[str, str]

@dataclass(frozen=True)
class Evidence:
    finding: str
    file: str
    strength: Strength

@dataclass(frozen=True)
class Unit:
    path: str
    stacks: tuple[str, ...]
    tools: tuple[str, ...]
    signals: tuple[str, ...]
    evidence: tuple[Evidence, ...]

@dataclass(frozen=True)
class Analysis:
    commit: str
    partial: bool
    units: tuple[Unit, ...]
    warnings: tuple[str, ...]
    def to_dict(self) -> dict[str, object]: ...

# units.py
def is_ignored(path: str) -> bool: ...
def assign_files(paths: Iterable[str]) -> dict[str, tuple[str, ...]]: ...  # unit path -> its files
```

- [x] **Step 1: Create the workspace.** The root project is non-packaged (`[tool.uv] package = false`), requires Python `>=3.12`, depends on `aing-analyzer` through `[tool.uv.sources]` with `workspace = true`, has a `dev` group with `pytest` and `ruff`, and sets the pytest `pythonpath` to `["evals/analyzer"]` so that Task 6 can import `measure`. The analyzer uses a `src` layout and depends on `pyyaml` and `packaging`. Run `uv sync`. Expected: exit code 0 and a `uv.lock`.
- [x] **Step 2: Write the failing tests.** `conftest.py` provides a `make_snapshot(files: dict[str, str], truncated=False)` fixture that returns a `Snapshot` with commit `"0" * 40`.

```python
def test_each_dependency_file_makes_a_unit():
    units = assign_files(["README.md", "frontend/package.json", "frontend/src/a.ts", "ml/pyproject.toml", "ml/train.py"])
    assert units == {
        ".": ("README.md",),
        "frontend": ("frontend/package.json", "frontend/src/a.ts"),
        "ml": ("ml/pyproject.toml", "ml/train.py"),
    }

def test_python_without_dependency_file_uses_top_level_directory():
    assert "ml" in assign_files(["package.json", "ml/src/train.py"])

def test_python_stays_in_root_when_root_declares_python():
    assert set(assign_files(["pyproject.toml", "ml/train.py"])) == {"."}

def test_python_inside_a_nested_unit_stays_there():
    assert set(assign_files(["apps/web/package.json", "apps/web/tools/gen.py"])) == {".", "apps/web"}

def test_ignored_directories():
    assert is_ignored("web/node_modules/x/package.json")
    assert is_ignored(".venv/lib/a.py")
    assert not is_ignored("src/builder/a.py")

def test_empty_repository_still_has_a_root_unit():
    assert assign_files([]) == {".": ()}
```

- [x] **Step 3: Run** `uv run pytest tests/analyzer/test_units.py -v`. Expected: FAIL on import.
- [x] **Step 4: Implement** `models.py` and `units.py`. Ignored directory names, matched as whole path parts: `node_modules`, `.venv`, `venv`, `site-packages`, `__pycache__`, `dist`, `build`, `target`, `.next`, `vendor`, `third_party`. Unit marker files: `pyproject.toml`, `requirements*.txt`, `setup.py`, `environment.yml`, `environment.yaml`, `package.json`, `Cargo.toml`, `build.gradle`, `build.gradle.kts`, `pom.xml`. The first five are the Python markers. A `.py` or `.ipynb` file whose nearest unit is the root moves to a unit named after its first directory when the root has no Python marker.
- [x] **Step 5: Run** the same tests, then `uv run ruff check .`. Expected: PASS and no lint errors.
- [x] **Step 6: Commit** `feat(analyzer): add workspace and unit discovery`.

### Task 2: Dependency parsing and rules

**Files:** Create `dependencies.py`, `rules.py`, `tests/analyzer/test_dependencies.py`, `tests/analyzer/test_rules.py`.

**Interfaces — Produces:**

```python
class DependencyParseError(ValueError): ...
def parse_dependencies(path: str, text: str) -> frozenset[str]: ...
def findings_for_package(name: str) -> frozenset[str]: ...
def findings_for_file(path: str, text: str | None) -> frozenset[str]: ...  # config files and build plugins
STACKS: frozenset[str]; TOOLS: frozenset[str]; SIGNALS: frozenset[str]
```

- [x] **Step 1: Write the failing tests.**

```python
@pytest.mark.parametrize("path, text, expected", [
    ("pyproject.toml", '[project]\ndependencies = ["Torch>=2", "fastapi[standard]"]', {"torch", "fastapi"}),
    ("pyproject.toml", '[project.optional-dependencies]\nml = ["ultralytics"]', {"ultralytics"}),
    ("pyproject.toml", '[dependency-groups]\ndev = ["ruff", {include-group = "x"}]', {"ruff"}),
    ("pyproject.toml", '[tool.poetry.dependencies]\npython = "^3.12"\ntorch = "*"', {"torch"}),
    ("requirements-dev.txt", "-r base.txt\n# note\nSentence_Transformers==3.0  # x\npeft @ git+https://e.com/p", {"sentence-transformers", "peft"}),
    ("environment.yml", "dependencies:\n  - pytorch=2.1\n  - pip:\n    - ultralytics", {"pytorch", "ultralytics"}),
    ("package.json", '{"dependencies": {"next": "15"}, "devDependencies": {"@nestjs/cli": "11"}}', {"next", "@nestjs/cli"}),
])
def test_parse_dependencies(path, text, expected):
    assert parse_dependencies(path, text) == expected

@pytest.mark.parametrize("path, text", [("package.json", "{"), ("package.json", "[]"), ("pyproject.toml", "= bad")])
def test_malformed_file_raises(path, text):
    with pytest.raises(DependencyParseError):
        parse_dependencies(path, text)

def test_file_findings():
    assert "ruff" in findings_for_file(".ruff.toml", None)
    assert "ruff" in findings_for_file("pyproject.toml", "[tool.ruff]\nline-length = 100")
    assert "ruff" not in findings_for_file("pyproject.toml", '[project]\nname = "x"')
    assert {"kotlin", "spring", "gradle"} <= findings_for_file("build.gradle.kts", 'plugins { kotlin("jvm")\n id("org.springframework.boot") }')
    assert "ktlint" not in findings_for_file("build.gradle", "// id 'org.jlleitschuh.gradle.ktlint'")
    assert "rust" in findings_for_file("Cargo.toml", None)
    assert "dataset_config" in findings_for_file("data.yaml", "train: a\nval: b\nnames: [x]")
    assert "dataset_config" not in findings_for_file("config.yaml", "train: a")
```

- [x] **Step 2: Run** `uv run pytest tests/analyzer/test_dependencies.py tests/analyzer/test_rules.py -v`. Expected: FAIL on import.
- [x] **Step 3: Implement.** Normalize Python names by PEP 503. Skip a requirement line that `packaging` cannot parse. `setup.py` returns an empty set because reading it properly would mean executing it. Read `pom.xml` and Gradle files as text, without an XML parser, after removing comments. Package table:

| Finding | Packages |
| --- | --- |
| `fastapi` | `fastapi` |
| `pytorch` | `torch`, `pytorch` |
| `ultralytics` / `transformers` / `peft` | same name |
| `embeddings` | `sentence-transformers`, `fastembed` |
| `vector-db` | `chromadb`, `faiss-cpu`, `faiss-gpu`, `qdrant-client`, `pinecone`, `weaviate-client`, `pgvector`, `pymilvus` |
| `llm-api` | `openai`, `anthropic`, `google-genai`, `google-generativeai`, `ollama`, `litellm`, `@anthropic-ai/sdk`; any name starting with `langchain` or `@ai-sdk/` |
| `typescript`, `react`, `eslint`, `oxlint`, `prettier`, `jest` | same name |
| `nextjs` / `nestjs` | `next` / `@nestjs/core` |

A `ruff` dependency without configuration is not a finding, because spec section 6.2 names configuration as the evidence. Other file evidence: `tsconfig.json`, `eslint.config.*`, `.eslintrc*`, `.oxlintrc.json`, `.prettierrc*`, `prettier.config.*`, `jest.config.*`, and `.ipynb` (`notebooks`). In Gradle and Maven files, match the Spring group `org.springframework`, the Kotlin plugins, and the `ktlint` and `spotless` plugin names. Gradle reports `java` for a `java` or `java-library` plugin. Maven reports `java` unless the Kotlin plugin is present.
- [x] **Step 4: Run** the same tests. Expected: PASS.
- [x] **Step 5: Commit** `feat(analyzer): map dependencies and config files to findings`.

### Task 3: Python code signals

**Files:** Create `code_signals.py`, `tests/analyzer/test_code_signals.py`.

**Interfaces — Produces:**

```python
class SourceParseError(ValueError): ...
@dataclass(frozen=True)
class CodeFacts:
    imports: frozenset[str]   # top-level module names
    has_training: bool
def read_code(path: str, text: str) -> CodeFacts: ...  # .py and .ipynb
```

- [x] **Step 1: Write the failing tests.**

```python
@pytest.mark.parametrize("code, expected", [
    ("import torch\nloss.backward()\noptimizer.step()", True),
    ("import torch\nmodel = torch.load('m.pt')\nmodel.eval()", False),
    ("import torch\nmodel.train()", False),
    ("import gym\nenv.step(action)", False),
    ("from ultralytics import YOLO\nm = YOLO('a.pt')\nm.train(data='d.yaml')", True),
    ("from ultralytics import YOLO\nYOLO('a.pt').train(data='d.yaml')", True),
    ("from ultralytics import YOLO\nYOLO('a.pt').predict('x.jpg')", False),
    ("from transformers import Trainer\nTrainer(model=m).train()", True),
    ("import transformers\nt = transformers.Trainer(model=m)\nt.train()", True),
    ("from transformers import pipeline\npipeline('text-generation')", False),
    ("# loss.backward()\nx = 'import torch'", False),
])
def test_training_detection(code, expected):
    assert read_code("a.py", code).has_training is expected

def test_notebook_reads_code_cells_and_skips_magics():
    nb = {"cells": [{"cell_type": "markdown", "source": ["import wrong"]},
                    {"cell_type": "code", "source": ["%pip install torch\n", "!ls\n", "import torch\n", "loss.backward()"]}]}
    facts = read_code("a.ipynb", json.dumps(nb))
    assert facts == CodeFacts(imports=frozenset({"torch"}), has_training=True)

@pytest.mark.parametrize("path, text", [("a.py", "print 'python 2'"), ("a.ipynb", "{"), ("a.ipynb", "[]")])
def test_unreadable_source_raises(path, text):
    with pytest.raises(SourceParseError):
        read_code(path, text)
```

- [x] **Step 2: Run** `uv run pytest tests/analyzer/test_code_signals.py -v`. Expected: FAIL on import.
- [x] **Step 3: Implement** with `ast.parse`. Training means one of: `.backward()` in a file that imports `torch`; `.step()` on a name containing `optim` in such a file; `.train()` or `.fit()` on an object built from a class whose name ends in `Trainer` and that comes from `transformers`, `trl`, `lightning`, or `pytorch_lightning`; `.train()` on an object built from `ultralytics.YOLO`. Convert `SyntaxError`, `ValueError`, `RecursionError`, and `MemoryError` to `SourceParseError`. Parse each notebook cell separately, and raise only when every non-empty code cell fails.
- [x] **Step 4: Run** the same tests. Expected: PASS.
- [x] **Step 5: Commit** `feat(analyzer): detect training code without executing it`.

### Task 4: Select files and assemble the analysis

**Files:** Create `analyze.py`, `tests/analyzer/test_analyze.py`.

**Interfaces — Consumes:** everything from Tasks 1 to 3. **Produces:**

```python
def select_files(files: Sequence[FileEntry]) -> tuple[str, ...]: ...
def analyze(snapshot: Snapshot) -> Analysis: ...
```

- [x] **Step 1: Write the failing tests.** Write the six fixtures from spec section 14 inline with `make_snapshot`. `unit(result, path)` is a local helper that returns one unit.

```python
def test_monorepo_separates_web_and_training(make_snapshot):
    result = analyze(make_snapshot({
        "frontend/package.json": '{"dependencies": {"next": "15", "react": "19"}}',
        "ml/pyproject.toml": '[project]\ndependencies = ["torch", "ultralytics"]\n[tool.ruff]',
        "ml/train.py": "from ultralytics import YOLO\nYOLO('a.pt').train(data='d.yaml')",
    }))
    assert unit(result, "frontend").stacks == ("nextjs", "react")
    assert unit(result, "ml").stacks == ("python", "pytorch", "ultralytics")
    assert unit(result, "ml").tools == ("ruff",)
    assert unit(result, "ml").signals == ("training_code",)

def test_inference_only_torch_is_serving_not_training(make_snapshot):
    result = analyze(make_snapshot({
        "requirements.txt": "torch\nfastapi", "app.py": "import torch\nmodel.eval()"}))
    assert unit(result, ".").signals == ("model_serving",)

def test_rag_project(make_snapshot):
    result = analyze(make_snapshot({"requirements.txt": "chromadb\nsentence-transformers\nopenai"}))
    assert {"embeddings", "vector-db", "llm-api"} <= set(unit(result, ".").stacks)

def test_undeclared_import_is_weak(make_snapshot):
    result = analyze(make_snapshot({"train.py": "import torch\nloss.backward()"}))
    assert Evidence("pytorch", "train.py", "weak") in unit(result, ".").evidence
    assert Evidence("training_code", "train.py", "strong") in unit(result, ".").evidence

def test_training_calls_in_tests_do_not_count(make_snapshot):
    result = analyze(make_snapshot({"pyproject.toml": "", "tests/test_a.py": "import torch\nloss.backward()"}))
    assert unit(result, ".").signals == ()

def test_empty_repository(make_snapshot):
    result = analyze(make_snapshot({}))
    assert result.units == (Unit(".", (), (), (), ()),) and not result.partial

def test_truncated_list_is_partial_with_warning(make_snapshot):
    result = analyze(make_snapshot({"a.md": ""}, truncated=True))
    assert result.partial and result.warnings

def test_broken_files_warn_and_do_not_stop(make_snapshot):
    result = analyze(make_snapshot({"package.json": "{", "bad.py": "print 'x'", "Cargo.toml": ""}))
    assert "rust" in unit(result, ".").stacks
    assert any("package.json" in w for w in result.warnings)
    assert any("bad.py" in w for w in result.warnings)

def test_source_limit_prefers_training_names_and_warns(make_snapshot):
    files = {f"a{i:03}.py": "" for i in range(50)} | {"z/train.py": "", "pyproject.toml": ""}
    snapshot = make_snapshot(files)
    chosen = [p for p in select_files(snapshot.files) if p.endswith(".py")]
    assert len(chosen) == 40 and "z/train.py" in chosen
    assert any("40" in w for w in analyze(snapshot).warnings)

def test_oversized_file_is_skipped_with_warning():
    snapshot = Snapshot("0" * 40, (FileEntry("package.json", 1_048_577),), False, {})
    assert select_files(snapshot.files) == ()
    assert any("package.json" in w for w in analyze(snapshot).warnings)
```

- [x] **Step 2: Run** `uv run pytest tests/analyzer/test_analyze.py -v`. Expected: FAIL on import.
- [x] **Step 3: Implement.** `select_files` returns dependency files, configuration files that need reading, YAML files whose name contains `data` or that sit in `configs/`, `config/`, or `data/`, and up to 40 source files per unit. Order source files by: name contains `train`, `finetune`, or `fit`; then path depth; then path. Leave out source files under `tests/` or `test/`. `analyze` calls the same selection to produce its warnings, and warns about a selected file missing from `contents`. `model_serving` needs a web framework (`fastapi`, `flask`, `litestar`) and an inference library (`torch`, `onnxruntime`, `transformers`, `ultralytics`, `vllm`) declared in the same unit. Imports use the package table, with aliases `faiss` to `faiss-cpu`, `sentence_transformers` to `sentence-transformers`, and `qdrant_client` to `qdrant-client`.
- [x] **Step 4: Run** `uv run pytest -v`. Expected: PASS.
- [x] **Step 5: Commit** `feat(analyzer): assemble per-directory analysis`.

### Task 5: Local Git source and CLI

**Files:** Create `git_source.py`, `cli.py`, `tests/analyzer/test_cli.py`.

**Interfaces — Consumes:** `select_files`, `analyze`. **Produces:**

```python
class GitSourceError(RuntimeError): ...
def load_snapshot(repo: Path, ref: str = "HEAD") -> Snapshot: ...
def main(argv: Sequence[str] | None = None) -> int: ...  # aing-analyze REPO [--ref REF]
```

- [x] **Step 1: Write the failing tests.** In the test file, `git(repo, *args) -> str` runs Git and returns stripped stdout. The `git_repo(files: dict[str, str]) -> Path` fixture commits the files in `tmp_path` with a local test identity.

```python
def test_cli_prints_spec_json(git_repo, capsys):
    repo = git_repo({"ml/requirements.txt": "torch"})
    assert main([str(repo)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"commit", "partial", "units", "warnings"}
    assert len(data["commit"]) == 40

def test_reads_the_commit_not_the_working_tree(git_repo):
    repo = git_repo({"package.json": "{}"})
    (repo / "Cargo.toml").write_text("")
    assert [f.path for f in load_snapshot(repo).files] == ["package.json"]

def test_non_ascii_names_survive(git_repo):
    assert load_snapshot(git_repo({"학습/train.py": ""})).files[0].path == "학습/train.py"

def test_symlink_entries_are_skipped(git_repo):
    repo = git_repo({"a.txt": "x"})
    blob = git(repo, "hash-object", "-w", "a.txt")
    git(repo, "update-index", "--add", "--cacheinfo", f"120000,{blob},package.json")
    git(repo, "commit", "-m", "link")
    assert [f.path for f in load_snapshot(repo).files] == ["a.txt"]

def test_not_a_repository_and_no_commits(tmp_path, capsys):
    assert main([str(tmp_path)]) == 2
    git(tmp_path, "init")
    assert main([str(tmp_path)]) == 2
    assert "Traceback" not in capsys.readouterr().err

def test_ref_cannot_be_an_option(git_repo):
    assert main([str(git_repo({"a": ""})), "--ref=--help"]) == 2
```

- [x] **Step 2: Run** `uv run pytest tests/analyzer/test_cli.py -v`. Expected: FAIL on import.
- [x] **Step 3: Implement** with `subprocess.run` and argument lists, never a shell. Resolve the ref with `git rev-parse --verify --end-of-options <ref>^{commit}`, list with `git ls-tree -r -z --long`, and read with `git cat-file --batch`. Set `GIT_NO_LAZY_FETCH=1` and `GIT_TERMINAL_PROMPT=0` so a partial clone cannot trigger network access. Keep only modes `100644` and `100755`. Leave a file that is not UTF-8 out of `contents`. Write UTF-8 to stdout on Windows.
- [x] **Step 4: Run** `uv run pytest -v` and `uv run ruff check .`. Then run `uv run aing-analyze .` in this repository. Expected: PASS, and JSON whose root unit contains `python` and `ruff`.
- [x] **Step 5: Commit** `feat(analyzer): add local Git CLI`.

### Task 6: Measure accuracy

**Files:** Create `evals/analyzer/measure.py`, `evals/analyzer/labels/<owner>__<repo>.json`, `evals/analyzer/RESULTS.md`, `tests/analyzer/test_measure.py`. Modify `.gitignore` to add `.eval-cache/`.

**Interfaces — Produces:** `score(expected: set[Label], predicted: set[Label]) -> Score`, where `Label` is `(repo, unit, finding)` and `Score` holds `tp`, `fp`, `fn`, and `precision` and `recall` as `float | None`.

| Repository | Commit | Why |
| --- | --- | --- |
| `lkw-k/yolo26-drone-detection` | `0e96e935c0825c302cee9eea79a01e14d662840a` | Object detection |
| `lkw-k/LogTriage` | `cbc63f0bdddb2399b55bdce7c783f7cf764c7264` | Model training |
| `lkw-k/Obot` | `af1fa3a68ed94d81e14cdacfe5769a92ee06f27d` | RAG |
| `lkw-k/NEMO` | `9da9293bced93d694a43b0a099b9e703b6bc5554` | Notebooks |
| `karpathy/nanoGPT` | `3adf61e154c3fe3fca428ad6bc3818b27a3b8291` | Training with no dependency file |
| `fastapi/full-stack-fastapi-template` | `7578e890e346fad139e34ce8900fd6b72ef7ccb1` | Monorepo |
| `langchain-ai/chat-langchain` | `18650b24ecbc1e8bdede2b93baffdc582b41ab26` | LLM app with a frontend |
| `spring-petclinic/spring-petclinic-kotlin` | `a2a84574c73051783dbe6ef8dc02490a47ebc0c0` | Kotlin and Spring |
| `nestjs/typescript-starter` | `3096ee7ccefed9afab2835f903ea9ad0956d62c5` | NestJS |
| `BurntSushi/ripgrep` | `496a9db8afade4e21334133af92fabff15f7cf4e` | Rust workspace |

- [x] **Step 1: Write the failing test.**

```python
def test_score():
    a, b, c = ("r", ".", "python"), ("r", ".", "ruff"), ("r", "ml", "pytorch")
    assert score({a, b}, {a, c}) == Score(tp=1, fp=1, fn=1, precision=0.5, recall=0.5)

def test_score_without_predictions():
    assert score({("r", ".", "python")}, set()).precision is None
```

- [x] **Step 2: Run** `uv run pytest tests/analyzer/test_measure.py -v`. Expected: FAIL on import.
- [x] **Step 3: Implement** `measure.py`. It takes `--repos-dir`, reads clones that already exist, checks each pinned commit, and prints pooled precision and recall plus every false positive and false negative. It never clones.
- [x] **Step 4: Clone** the ten repositories into `.eval-cache/`, with Git LFS downloads disabled. Do not install or run anything from them.
- [x] **Step 5: Label by reading files**, before running the analyzer on any of them. Commit the labels as `test(analyzer): add hand labels`. The owner checks the labels of their own four repositories.
- [x] **Step 6: Run** `uv run python evals/analyzer/measure.py --repos-dir .eval-cache`. Record the first result in `RESULTS.md`, unedited. Expected: precision of at least 0.90, with recall reported.
- [x] **Step 7: If precision is below 0.90,** keep the first result, fix rules only for general reasons, and report the second result as "after tuning". Correct a label only when the repository proves it wrong, and list the correction. Never add a rule for one repository.
- [x] **Step 8: Commit** `docs(analyzer): report M1 accuracy`.

## Done when

- `uv run pytest` and `uv run ruff check .` pass.
- `RESULTS.md` shows the first-run precision and recall for all ten repositories.
- `superpowers:requesting-code-review` has no open important finding.
