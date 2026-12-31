import json

import pytest

ITEM = "notebook-clean"
OUTPUT = {"output_type": "stream", "name": "stdout", "text": ["secret-value\n"]}


def cell(outputs=(), count=None, kind="code"):
    base = {"cell_type": kind, "metadata": {}, "source": ["print(1)"]}
    if kind == "code":
        base |= {"outputs": list(outputs), "execution_count": count}
    return base


def notebook(*cells):
    return json.dumps({"cells": list(cells), "metadata": {}, "nbformat": 4}, indent=1)


CLEAN = notebook(cell(), cell(kind="markdown"))
DIRTY = notebook(cell([OUTPUT], 1), cell(count=2), cell(), cell(kind="markdown"))


def stage(repo, name, text):
    repo.write(name, text)
    repo.git("add", "-f", "--", name)


def commit(repo, command="git commit -m x", tool="Bash"):
    return repo.shell(ITEM, command, tool)


def test_blocks_outputs_and_counts(repo):
    stage(repo, "nb/train run.ipynb", DIRTY)
    code, err = commit(repo)
    assert code == 2
    assert "nb/train run.ipynb (2 cells)" in err and "secret-value" not in err
    assert "nbstripout" in err and "nbconvert --clear-output --inplace" in err
    assert "git add" in err


@pytest.mark.parametrize(
    "text",
    [
        notebook(cell([OUTPUT])),
        notebook(cell(count=1)),
        notebook(cell(count=0)),
        "\ufeff" + notebook(cell(count=3)),
        json.dumps(
            {
                "nbformat": 3,
                "worksheets": [
                    {
                        "cells": [
                            {"cell_type": "code", "input": "1", "outputs": [], "prompt_number": 4}
                        ]
                    }
                ],
            }
        ),
        json.dumps(
            {
                "nbformat": 3,
                "worksheets": [
                    {"cells": [{"cell_type": "code", "input": "1", "outputs": [OUTPUT]}]}
                ],
            }
        ),
    ],
)
def test_blocks_each_kind_of_leftover(repo, text):
    stage(repo, "a.ipynb", text)
    code, err = commit(repo)
    assert code == 2 and "a.ipynb (1 cell)" in err


@pytest.mark.parametrize(
    "text",
    [
        CLEAN,
        notebook(),
        "{",
        "",
        "null",
        "[1]",
        '{"cells": 3}',
        '{"cells": [null, 1, "x"]}',
        '{"worksheets": [null]}',
    ],
)
def test_allows_clean_and_broken_notebooks(repo, text):
    stage(repo, "a.ipynb", text)
    assert commit(repo)[0] == 0


def test_other_json_files_are_ignored(repo):
    stage(repo, "a.json", DIRTY)
    assert commit(repo) == (0, "")


@pytest.mark.parametrize(
    "command,tool",
    [
        ("git add . && git commit -m x", "Bash"),
        ("git add .; git commit -m x", "PowerShell"),
    ],
)
def test_checks_what_the_command_line_would_add(repo, command, tool):
    repo.write("a.ipynb", DIRTY)
    assert commit(repo, command, tool)[0] == 2


def test_allow_list_and_broken_settings(repo):
    stage(repo, "docs/demo.ipynb", DIRTY)
    repo.write(".harness.local.json", '{"notebookClean": {"allow": ["docs/demo.ipynb"]}}')
    assert commit(repo) == (0, "")
    repo.write(".harness.local.json", "{")
    code, err = commit(repo)
    assert code == 2 and ".harness.local.json" in err


@pytest.mark.parametrize("name", ["nbstripout", "strip-notebook-output"])
def test_a_configured_strip_filter_is_trusted(repo, name):
    repo.write(".gitattributes", f"*.ipynb filter={name}\n")
    repo.write("a.ipynb", DIRTY)
    # Configured after the file is written, so Git does not run it while the test stages.
    repo.git("add", "a.ipynb")
    repo.git("config", f"filter.{name}.clean", "nbstripout")
    assert commit(repo) == (0, "")


def test_filter_attribute_without_configuration_blocks(repo):
    repo.write(".gitattributes", "*.ipynb filter=nbstripout\n")
    stage(repo, "a.ipynb", DIRTY)
    code, err = commit(repo)
    assert code == 2 and "nbstripout --install" in err


def test_an_unrelated_filter_does_not_count(repo):
    repo.write(".gitattributes", "*.ipynb filter=lfs\n")
    stage(repo, "a.ipynb", DIRTY)
    repo.git("config", "filter.lfs.clean", "git-lfs clean -- %f")
    assert commit(repo)[0] == 2


@pytest.mark.parametrize("command", ["git status", "cat a.ipynb", "git commit --dry-run"])
def test_ignores_commands_that_do_not_commit(repo, command):
    stage(repo, "a.ipynb", DIRTY)
    assert commit(repo, command) == (0, "")


@pytest.mark.parametrize("stdin", ["", "not json", "[]", "null", '{"tool_input": {"command": 3}}'])
def test_malformed_input_never_blocks(repo, stdin):
    stage(repo, "a.ipynb", DIRTY)
    code, err = repo.raw(ITEM, stdin)
    assert code == 0 and "    at " not in err
