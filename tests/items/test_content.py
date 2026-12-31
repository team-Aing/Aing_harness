import json
import re
import tomllib
from pathlib import Path

import pytest
import yaml
from aing_analyzer.rules import SIGNALS, STACKS, TOOLS

CATALOG = Path(__file__).parents[2] / "catalog"
ITEMS = CATALOG / "items"
# id, kind, scope, area, then every requirement (`a|b` needs one of them).
TABLE = """
planning                      skill repo workflow -
git-commit                    skill repo workflow -
write-pr                      skill repo workflow -
write-issue                   skill repo workflow -
resolve-reviews               skill repo workflow -
handle-feedback               skill repo workflow -
review-diff                   skill repo workflow -
minimal-change                skill repo workflow -
refactor-safely               skill repo workflow -
systematic-debugging          skill repo workflow -
verification-before-completion skill repo workflow -
security-checklist            skill repo workflow -
find-skill                    skill repo workflow -
docker                        skill repo workflow -
api-design                    skill repo workflow -
github-actions                skill repo workflow github-actions
test                          skill repo testing -
write-test                    skill repo testing -
tdd                           skill repo testing -
test-quality                  skill repo testing -
property-based-testing        skill repo testing -
contradiction-finder          agent repo general -
doc-polisher                  agent repo general -
prompt-polisher               agent repo general -
silent-failure-hunter         agent repo general -
web-researcher                agent repo general -
secret-guard                  hook  repo guard -
command-guard                 hook  repo guard -
weight-guard                  hook  repo guard -
notebook-clean                hook  repo guard notebooks
database                      rule  repo rules -
documentation                 rule  repo rules -
openapi                       rule  repo rules -
report-style                  rule  repo rules -
test-policy                   rule  repo rules -
fastapi-arch                  skill unit python fastapi
python-patterns               skill unit python python
python-testing                skill unit python python
ruff                          hook  unit python ruff
java-spring-arch              skill unit jvm java spring
kotlin-spring-arch            skill unit jvm kotlin spring
kotlin-convention-validator   agent unit jvm kotlin
kotlin-test-fixer             agent unit jvm kotlin
ktlint                        hook  unit jvm ktlint
spotless                      hook  unit jvm spotless
gradle-test                   hook  unit jvm gradle
kotlin-spring-conventions     rule  unit jvm kotlin spring
nestjs-arch                   skill unit web nestjs
nextjs-arch                   skill unit web nextjs
react-patterns                skill unit web react
accessibility-check           skill unit web react|nextjs
frontend-convention-validator agent unit web react|nextjs
api-contract                  skill repo web react|nextjs
e2e-check                     skill unit web react|nextjs
eslint                        hook  unit web eslint
oxlint                        hook  unit web oxlint
prettier                      hook  unit web prettier
jest                          hook  unit web jest
ts-check                      hook  unit web typescript
rust-patterns                 skill unit rust rust
rust-testing                  skill unit rust rust
rustfmt                       hook  unit rust rust
clippy                        hook  unit rust rust
dataset-check                 skill unit data training_code
leakage-checker               agent unit data pytorch training_code
ml-experiment                 rule  unit training training_code
pytorch-training              skill unit training pytorch training_code
ultralytics-finetune          skill unit training ultralytics training_code
transformers-finetune         skill unit training transformers|peft training_code
training-diagnoser            agent unit training training_code
rag-pipeline                  skill unit llm embeddings|vector-db
llm-app                       skill unit llm llm-api
model-eval                    skill unit evaluation training_code
model-serving                 skill unit deployment model_serving
vision-inference              skill unit deployment opencv|mediapipe
db-migration                  skill unit data database
model-release                 skill unit deployment training_code
"""
EXPECTED = {row.split()[0]: row.split()[1:] for row in TABLE.strip().splitlines()}
FILES = {
    "skill": ["claude/SKILL.md", "codex/SKILL.md"],
    "agent": ["claude/agent.md", "codex/agent.toml"],
    "rule": ["claude/rule.md"],
    "hook": ["hook.mjs"],
}
# Hooks that check an edit, and hooks that check the whole project once the agent stops.
EDIT_HOOKS = {"ruff", "ktlint", "spotless", "eslint", "oxlint", "prettier", "rustfmt"}
STOP_HOOKS = {"gradle-test", "jest", "ts-check", "clippy"}
WRITING_AGENTS = {"doc-polisher", "prompt-polisher", "kotlin-test-fixer"}
# Unit paths may hold letters, digits, spaces and ._-/@+() only.
SCOPES = ["`ml`, `my api/(v2)@x+y_z-1.0`", "the whole repository"]
PRESENT = sorted(p.name for p in ITEMS.iterdir())
TEXT_FILES = sorted(p for p in ITEMS.rglob("*") if p.suffix in (".md", ".toml"))


def load_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def frontmatter(text):
    match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", text, re.DOTALL)
    assert match, "missing frontmatter"
    return yaml.safe_load(match[1]), match[2]


def requirements(names):
    requires = {"all_stacks": [], "any_stacks": [], "tools": [], "signals": []}
    for name in names:
        if name == "-":
            continue
        if "|" in name:
            requires["any_stacks"] = name.split("|")
        elif name in STACKS:
            requires["all_stacks"].append(name)
        else:
            requires["tools" if name in TOOLS else "signals"].append(name)
    assert set(requires["signals"]) <= SIGNALS
    return requires


def hook_trigger(item_id):
    if item_id in EDIT_HOOKS:
        # Codex reports edits as `apply_patch` and accepts the other two names as aliases.
        return {"event": "PostToolUse", "matcher": "Edit|Write|apply_patch"}, ["tool-hook.mjs"]
    if item_id in STOP_HOOKS:
        return {"event": "Stop", "matcher": "*"}, ["tool-hook.mjs"]
    return {"event": "PreToolUse", "matcher": "Bash|PowerShell"}, ["shell.mjs", "commit.mjs"]


def test_catalog_version():
    assert load_yaml(CATALOG / "catalog.yaml") == {"version": "0.4.0"}


@pytest.mark.parametrize("item_id", PRESENT)
def test_item_metadata(item_id):
    kind, scope, area, *names = EXPECTED[item_id]
    item = load_yaml(ITEMS / item_id / "item.yaml")
    assert (item["id"], item["kind"], item["scope"], item["area"]) == (item_id, kind, scope, area)
    assert item["version"] == "0.1.0"
    assert item["platforms"] == (
        ["claude", "antigravity"] if kind == "rule" else ["claude", "codex", "antigravity"]
    )
    assert re.search("[가-힣]", item["summary"]) and len(item["summary"]) <= 70
    assert item["conflicts"] == []
    # Set only after a person has used the item in that tool.
    assert item["verified_with"] == {"claude_code": None, "codex": None, "antigravity": None}
    assert item["requires"] == requirements(names)
    trigger, shared = hook_trigger(item_id) if kind == "hook" else (None, [])
    assert item.get("hook") == trigger
    assert item["shared"] == shared
    found = {p.relative_to(ITEMS / item_id).as_posix() for p in (ITEMS / item_id).rglob("*.*")}
    assert found == {"item.yaml", *FILES[kind]}


@pytest.mark.parametrize("scope", [None, *SCOPES])
@pytest.mark.parametrize("path", TEXT_FILES, ids=lambda p: p.relative_to(ITEMS).as_posix())
def test_text_files_parse(path, scope):
    text = path.read_text(encoding="utf-8")
    item_id = path.parent.parent.name
    if path.name == "rule.md":
        return check_rule(item_id, text)
    has_scope = EXPECTED[item_id][1] == "unit"
    assert ("{{scope}}" in text) == has_scope and "{{paths}}" not in text
    if scope:
        text = text.replace("{{scope}}", scope)
        assert "{{" not in text
    if path.suffix == ".toml":
        data = tomllib.loads(text)
        assert set(data) == {"name", "description", "developer_instructions"}
        body = data["developer_instructions"]
    else:
        data, body = frontmatter(text)
        if path.name == "agent.md":
            check_tools(item_id, data["tools"].split(", "))
        else:
            assert set(data) == {"name", "description"}
    assert data["name"] == item_id
    # Says when to use it and when not to.
    assert data["description"].startswith("Use ") and " not " in data["description"]
    assert len(data["description"]) <= 400
    if has_scope:
        assert (scope or "{{scope}}") in body
    assert 30 <= len(body.strip().splitlines()) <= 120


def check_tools(item_id, tools):
    known = {"Read", "Glob", "Grep", "Bash", "Edit", "Write", "WebSearch", "WebFetch"}
    assert set(tools) <= known
    assert ("Edit" in tools) == (item_id in WRITING_AGENTS)


def check_rule(item_id, text):
    if EXPECTED[item_id][1] == "unit":
        data, text = frontmatter(text.replace("{{paths}}", json.dumps(["ml/**"])))
        assert data == {"paths": ["ml/**"]}
    elif text.startswith("---"):
        data, text = frontmatter(text)
        assert set(data) == {"paths"} and data["paths"]
    assert "{{" not in text
    # Rules cost context in every session, so they stay short.
    assert 8 <= len(text.strip().splitlines()) <= 50


@pytest.mark.parametrize("item_id", [i for i in PRESENT if EXPECTED[i][0] in ("skill", "agent")])
def test_both_platforms_say_the_same(item_id):
    first, second = (
        (ITEMS / item_id / name).read_text(encoding="utf-8") for name in FILES[EXPECTED[item_id][0]]
    )
    if EXPECTED[item_id][0] == "agent":
        data, body = frontmatter(first)
        codex = tomllib.loads(second)
        assert codex["description"] == data["description"]
        first, second = body.strip(), codex["developer_instructions"].strip()
    assert first == second


def test_descriptions_are_different():
    descriptions = [
        frontmatter(p.read_text(encoding="utf-8"))[0]["description"]
        for p in TEXT_FILES
        if p.parent.name == "claude" and p.name != "rule.md"
    ]
    assert len(set(descriptions)) == len(descriptions)


@pytest.mark.parametrize("path", sorted((CATALOG / "presets").glob("*.yaml")), ids=lambda p: p.stem)
def test_preset(path):
    preset = load_yaml(path)
    assert set(preset) == {"name", "description", "items"}
    assert re.search("[가-힣]", preset["name"] + preset["description"])
    assert preset["items"] and set(preset["items"]) <= set(EXPECTED)


def test_presets_exist():
    names = {p.stem for p in (CATALOG / "presets").glob("*.yaml")}
    assert names == {
        "vision-training",
        "language-model-training",
        "rag",
        "model-serving",
        "full-stack-ai",
    }


def test_every_planned_item_exists():
    assert set(PRESENT) == set(EXPECTED)


@pytest.mark.parametrize("path", sorted(CATALOG.rglob("*.mjs")), ids=lambda p: p.parent.name)
def test_scripts_use_only_node_and_the_shared_modules(path):
    text = path.read_text(encoding="utf-8")
    assert "{{" not in text
    sources = re.findall(r"""from "([^"]+)";""", text)
    assert "require(" not in text and "import(" not in text
    for source in sources:
        assert re.fullmatch(r"node:[\w/]+|\.\./\.\./shared/[\w-]+\.mjs|\./[\w-]+\.mjs", source)
