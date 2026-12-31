from aing_analyzer.analyze import analyze, select_files
from aing_analyzer.models import Analysis, Evidence, FileEntry, Snapshot, Unit


def unit(result: Analysis, path: str) -> Unit:
    return next(unit for unit in result.units if unit.path == path)


def test_monorepo_separates_web_and_training(make_snapshot):
    result = analyze(
        make_snapshot(
            {
                "frontend/package.json": '{"dependencies": {"next": "15", "react": "19"}}',
                "ml/pyproject.toml": (
                    '[project]\ndependencies = ["torch", "ultralytics"]\n[tool.ruff]'
                ),
                "ml/train.py": "from ultralytics import YOLO\nYOLO('a.pt').train(data='d.yaml')",
            }
        )
    )
    assert unit(result, "frontend").stacks == ("nextjs", "react")
    assert unit(result, "ml").stacks == ("python", "pytorch", "ultralytics")
    assert unit(result, "ml").tools == ("ruff",)
    assert unit(result, "ml").signals == ("training_code",)


def test_inference_only_torch_is_serving_not_training(make_snapshot):
    files = {"requirements.txt": "torch\nfastapi", "app.py": "import torch\nmodel.eval()"}
    assert unit(analyze(make_snapshot(files)), ".").signals == ("model_serving",)


def test_web_and_inference_in_different_units_is_not_serving(make_snapshot):
    files = {"api/requirements.txt": "fastapi", "ml/requirements.txt": "torch"}
    assert all(unit.signals == () for unit in analyze(make_snapshot(files)).units)


def test_rag_project(make_snapshot):
    files = {"requirements.txt": "chromadb\nsentence-transformers\nopenai"}
    result = analyze(make_snapshot(files))
    assert {"embeddings", "vector-db", "llm-api"} <= set(unit(result, ".").stacks)


def test_undeclared_import_is_weak(make_snapshot):
    result = analyze(make_snapshot({"train.py": "import torch\nloss.backward()"}))
    assert unit(result, ".").stacks == ("python", "pytorch")
    assert Evidence("pytorch", "train.py", "weak") in unit(result, ".").evidence
    assert Evidence("training_code", "train.py", "strong") in unit(result, ".").evidence


def test_undeclared_faiss_import_is_a_vector_db(make_snapshot):
    result = analyze(make_snapshot({"search.py": "import faiss"}))
    assert "vector-db" in unit(result, ".").stacks


def test_declared_dependency_needs_no_weak_evidence(make_snapshot):
    result = analyze(make_snapshot({"requirements.txt": "torch", "a.py": "import torch"}))
    assert unit(result, ".").evidence == (
        Evidence("python", "requirements.txt", "strong"),
        Evidence("pytorch", "requirements.txt", "strong"),
    )


def test_dataset_config_is_found(make_snapshot):
    files = {"pyproject.toml": "", "configs/coco.yaml": "train: a\nval: b\nnames: [x]"}
    assert unit(analyze(make_snapshot(files)), ".").signals == ("dataset_config",)


def test_training_calls_in_tests_do_not_count(make_snapshot):
    files = {"pyproject.toml": "", "tests/test_a.py": "import torch\nloss.backward()"}
    assert unit(analyze(make_snapshot(files)), ".").signals == ()


def test_empty_repository(make_snapshot):
    result = analyze(make_snapshot({}))
    assert result.units == (Unit(".", (), (), (), ()),) and not result.partial


def test_truncated_list_is_partial_with_warning(make_snapshot):
    result = analyze(make_snapshot({"a.md": ""}, truncated=True))
    assert result.partial and result.warnings


def test_broken_files_warn_and_do_not_stop(make_snapshot):
    files = {"package.json": "{", "bad.py": "print 'x'", "Cargo.toml": ""}
    result = analyze(make_snapshot(files))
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


def test_selected_file_without_content_warns():
    snapshot = Snapshot("0" * 40, (FileEntry("package.json", 2),), False, {})
    assert any("package.json" in w for w in analyze(snapshot).warnings)


def test_everything_left_out_is_reported(make_snapshot):
    files = {
        "requirements.txt": "torch==latest\n-r deps/base.txt\n-r requirements-dev.txt",
        "requirements-dev.txt": "fastapi",
        "setup.py": "setup(install_requires=['torch'])",
        "a.ipynb": '{"cells": [{"cell_type": "code", "source": "x = 1"},'
        ' {"cell_type": "code", "source": "print 1"}]}',
        "/x.py": "",
    }
    warnings = analyze(make_snapshot(files)).warnings
    for text in ("requirements.txt: 1", "deps/base.txt", "setup.py", "a.ipynb", "/x.py"):
        assert any(text in warning for warning in warnings), text
    assert not any("requirements-dev.txt" in warning for warning in warnings)


def test_warnings_never_contain_dependency_lines(make_snapshot):
    files = {"requirements.txt": "git+https://user:secret@e.com/x"}
    assert not any("secret" in w for w in analyze(make_snapshot(files)).warnings)


def test_opencv_is_recognized_by_its_import_name():
    files = {"main.py": "import cv2\nimport mediapipe as mp\n"}
    entries = tuple(FileEntry(path, len(text)) for path, text in files.items())
    (unit,) = analyze(Snapshot("0" * 40, entries, False, files)).units
    assert {"opencv", "mediapipe"} <= set(unit.stacks)
