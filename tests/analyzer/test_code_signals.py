import json

import pytest
from aing_analyzer.code_signals import CodeFacts, SourceParseError, read_code


@pytest.mark.parametrize(
    "code, expected",
    [
        ("import torch\nloss.backward()\noptimizer.step()", True),
        ("import torch\nself.optim.step()", True),
        ("import torch\nmodel = torch.load('m.pt')\nmodel.eval()", False),
        ("import torch\nmodel.train()", False),
        ("import gym\nenv.step(action)", False),
        ("from ultralytics import YOLO\nm = YOLO('a.pt')\nm.train(data='d.yaml')", True),
        ("from ultralytics import YOLO\nYOLO('a.pt').train(data='d.yaml')", True),
        ("from ultralytics import YOLO\nYOLO('a.pt').predict('x.jpg')", False),
        ("from transformers import Trainer\nTrainer(model=m).train()", True),
        ("import transformers\nt = transformers.Trainer(model=m)\nt.train()", True),
        ("import lightning as L\nself.t = L.Trainer()\nself.t.fit(m)", True),
        ("from transformers import pipeline\npipeline('text-generation')", False),
        ("# loss.backward()\nx = 'import torch'", False),
    ],
)
def test_training_detection(code, expected):
    assert read_code("a.py", code).has_training is expected


def notebook(*cells: str) -> str:
    return json.dumps({"cells": [{"cell_type": "code", "source": cell} for cell in cells]})


def test_notebook_reads_code_cells_and_skips_magics():
    source = ["%pip install torch\n", "!ls\n", "import torch\n", "loss.backward()"]
    nb = {
        "cells": [
            {"cell_type": "markdown", "source": ["import wrong"]},
            {"cell_type": "code", "source": source},
        ]
    }
    facts = read_code("a.ipynb", json.dumps(nb))
    assert facts == CodeFacts(imports=frozenset({"torch"}), has_training=True)


def test_notebook_shares_names_between_cells_and_tolerates_a_broken_one():
    text = notebook("from ultralytics import YOLO\nm = YOLO('a')", "print 'x'", "m.train(data='d')")
    assert read_code("a.ipynb", text).has_training


def test_notebook_ignores_cells_in_other_languages():
    assert read_code("a.ipynb", notebook("%%bash\nimport torch")).imports == frozenset()


@pytest.mark.parametrize(
    "path, text",
    [
        ("a.py", "print 'python 2'"),
        ("a.py", "x = " + "(" * 5000),
        ("a.ipynb", "{"),
        ("a.ipynb", "[]"),
        ("a.ipynb", notebook("print 'x'")),
    ],
)
def test_unreadable_source_raises(path, text):
    with pytest.raises(SourceParseError):
        read_code(path, text)


def test_fallback_imports_are_all_kept():
    code = "try:\n    import tomllib as t\nexcept ImportError:\n    import tomli as t"
    assert read_code("a.py", code).imports == {"tomllib", "tomli"}


def test_notebook_magic_inside_a_block_keeps_the_cell():
    cell = "import torch\nif fresh:\n    !pip install x\nloss.backward()"
    facts = read_code("a.ipynb", notebook(cell))
    assert facts.has_training
    assert facts.skipped_cells == 0


def test_skipped_notebook_cells_are_counted():
    assert read_code("a.ipynb", notebook("import torch", "print 'x'")).skipped_cells == 1
