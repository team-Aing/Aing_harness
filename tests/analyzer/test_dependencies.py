import pytest
from aing_analyzer.dependencies import DependencyParseError, parse_dependencies


@pytest.mark.parametrize(
    "path, text, expected",
    [
        (
            "pyproject.toml",
            '[project]\ndependencies = ["Torch>=2", "fastapi[standard]"]',
            {"torch", "fastapi"},
        ),
        (
            "pyproject.toml",
            '[project.optional-dependencies]\nml = ["ultralytics"]',
            {"ultralytics"},
        ),
        (
            "pyproject.toml",
            '[dependency-groups]\ndev = ["ruff", {include-group = "x"}]',
            {"ruff"},
        ),
        (
            "pyproject.toml",
            '[tool.poetry.dependencies]\npython = "^3.12"\ntorch = "*"',
            {"torch"},
        ),
        (
            "requirements-dev.txt",
            "-r base.txt\n# note\nSentence_Transformers==3.0  # x\npeft @ git+https://e.com/p",
            {"sentence-transformers", "peft"},
        ),
        (
            "environment.yml",
            "dependencies:\n  - pytorch=2.1\n  - pip:\n    - ultralytics",
            {"pytorch", "ultralytics"},
        ),
        (
            "package.json",
            '{"dependencies": {"next": "15"}, "devDependencies": {"@nestjs/cli": "11"}}',
            {"next", "@nestjs/cli"},
        ),
        ("setup.py", "raise SystemExit", set()),
        ("requirements.txt", "torch==2.1 --hash=sha256:abc\n???\n", {"torch"}),
    ],
)
def test_parse_dependencies(path, text, expected):
    assert parse_dependencies(path, text) == expected


@pytest.mark.parametrize(
    "path, text",
    [
        ("package.json", "{"),
        ("package.json", "[]"),
        ("package.json", '{"dependencies": 3}'),
        ("pyproject.toml", "= bad"),
        ("pyproject.toml", "project = 1"),
        ("environment.yml", "a: ["),
    ],
)
def test_malformed_file_raises(path, text):
    with pytest.raises(DependencyParseError):
        parse_dependencies(path, text)
