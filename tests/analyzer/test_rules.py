import time

import pytest
from aing_analyzer.dependencies import DependencyParseError
from aing_analyzer.rules import SIGNALS, STACKS, TOOLS, findings_for_file, findings_for_package


def test_file_findings():
    assert "ruff" in findings_for_file(".ruff.toml", None)
    assert "ruff" in findings_for_file("pyproject.toml", "[tool.ruff]\nline-length = 100")
    assert "ruff" not in findings_for_file("pyproject.toml", '[project]\nname = "x"')
    assert {"kotlin", "spring", "gradle"} <= findings_for_file(
        "build.gradle.kts", 'plugins { kotlin("jvm")\n id("org.springframework.boot") }'
    )
    assert "ktlint" not in findings_for_file(
        "build.gradle", "// id 'org.jlleitschuh.gradle.ktlint'"
    )
    assert "rust" in findings_for_file("Cargo.toml", None)
    assert "dataset_config" in findings_for_file("data.yaml", "train: a\nval: b\nnames: [x]")
    assert "dataset_config" not in findings_for_file("config.yaml", "train: a")


def test_github_actions_needs_a_workflow_at_the_repository_root():
    assert findings_for_file(".github/workflows/ci.yml", None) == {"github-actions"}
    assert findings_for_file(".github/dependabot.yml", None) == set()
    assert findings_for_file("vendor/x/.github/workflows/ci.yml", None) == set()


def test_jvm_languages():
    assert "java" in findings_for_file("build.gradle", "plugins { id 'java' }")
    assert "java" not in findings_for_file("build.gradle.kts", 'plugins { kotlin("jvm") }')
    assert findings_for_file("pom.xml", "<artifactId>spring-boot</artifactId>") == {"java"}
    assert findings_for_file("pom.xml", "<!-- org.springframework -->") == {"java"}
    assert findings_for_file(
        "pom.xml", "<groupId>org.springframework.boot</groupId> kotlin-maven-plugin"
    ) == {"kotlin", "spring"}


@pytest.mark.parametrize(
    "name, expected",
    [
        ("torch", {"pytorch"}),
        ("langchain-openai", {"llm-api"}),
        ("@ai-sdk/anthropic", {"llm-api"}),
        ("next", {"nextjs"}),
        ("opencv-python-headless", {"opencv"}),
        ("@mediapipe/tasks-vision", {"mediapipe"}),
        ("alembic", {"database"}),
        ("@prisma/client", {"database"}),
        ("ruff", set()),
        ("left-pad", set()),
    ],
)
def test_package_findings(name, expected):
    assert findings_for_package(name) == expected


def test_vocabulary_has_no_overlap():
    assert len(STACKS | TOOLS | SIGNALS) == len(STACKS) + len(TOOLS) + len(SIGNALS) == 33


@pytest.mark.parametrize("tag", ["!!bool maybe", "!!int ''", "!!timestamp x"])
def test_invalid_yaml_tags_raise_a_parse_error(tag):
    with pytest.raises(DependencyParseError):
        findings_for_file("data.yaml", f"a: {tag}")


@pytest.mark.parametrize(
    "name, text",
    [
        ("build.gradle", "\n" * 1_000_000),
        ("build.gradle", "/* " * 300_000),
        ("build.gradle", "// " * 300_000),
        ("build.gradle", "\"' " * 300_000),
        ("pom.xml", "<!-- " * 200_000),
    ],
)
def test_large_build_files_are_read_quickly(name, text):
    start = time.perf_counter()
    findings_for_file(name, text)
    assert time.perf_counter() - start < 2


def test_globs_and_urls_in_strings_are_not_comments():
    text = "include '**/*.java'\nurl 'https://e.com'; id 'org.springframework.boot'\nx '**/gen'"
    assert "spring" in findings_for_file("build.gradle", text)


def test_huge_toml_number_raises_a_parse_error():
    with pytest.raises(DependencyParseError):
        findings_for_file("pyproject.toml", "x = " + "1" * 5000)
