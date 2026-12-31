"""The real catalog against small repositories: each kind of project gets its own items."""

from pathlib import Path

import pytest
from aing_analyzer.analyze import analyze
from aing_analyzer.models import FileEntry, Snapshot
from aing_catalog.loader import load_catalog
from aing_recommender.recommend import recommend

TRAIN = """import torch

for x, y in loader:
    optimizer.zero_grad()
    loss = criterion(model(x), y)
    loss.backward()
    optimizer.step()
"""


def project(*dependencies, **files):
    names = ", ".join(f'"{name}"' for name in dependencies)
    manifest = f'[project]\nname = "app"\ndependencies = [{names}]\n'
    return {"pyproject.toml": manifest} | {f"{name}.py": text for name, text in files.items()}


REPOSITORIES = {
    "vision": project("torch", "ultralytics", train=TRAIN),
    "language": project("torch", "transformers", "peft", train=TRAIN),
    "rag": project("fastapi", "sentence-transformers", "chromadb", "openai", main="import openai"),
    "camera": {"main.py": "import cv2\nimport mediapipe\n", "requirements.txt": "mediapipe\n"},
    "web": {"package.json": '{"dependencies": {"next": "16.0.0", "react": "19.0.0"}}'},
}

STRONG = {
    "vision": {"ultralytics-finetune", "pytorch-training", "dataset-check"},
    "language": {"transformers-finetune", "pytorch-training", "dataset-check"},
    "rag": {"rag-pipeline", "llm-app", "fastapi-arch"},
    "camera": {"vision-inference"},
    "web": {"nextjs-arch", "e2e-check", "api-contract", "react-patterns", "accessibility-check"},
}


@pytest.fixture(scope="module")
def strong():
    catalog = load_catalog(Path(__file__).parents[2] / "catalog")
    result = {}
    for name, files in REPOSITORIES.items():
        entries = tuple(FileEntry(path, len(text)) for path, text in files.items())
        analysis = analyze(Snapshot("0" * 40, entries, False, files))
        found = recommend(catalog, analysis)
        result[name] = {entry.item_id for entry in found if entry.level == "strong"}
    return result


@pytest.mark.parametrize("name", REPOSITORIES)
def test_each_repository_gets_its_own_items(strong, name):
    others = set().union(*(items for key, items in STRONG.items() if key != name)) - STRONG[name]
    assert STRONG[name] <= strong[name]
    assert not others & strong[name]
