import pytest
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
        ("ruff", set()),
        ("left-pad", set()),
    ],
)
def test_package_findings(name, expected):
    assert findings_for_package(name) == expected


def test_vocabulary_has_no_overlap():
    assert len(STACKS | TOOLS | SIGNALS) == len(STACKS) + len(TOOLS) + len(SIGNALS) == 29
