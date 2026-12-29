from aing_analyzer.units import assign_files, is_ignored


def test_each_dependency_file_makes_a_unit():
    units = assign_files(
        [
            "README.md",
            "frontend/package.json",
            "frontend/src/a.ts",
            "ml/pyproject.toml",
            "ml/train.py",
        ]
    )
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
    units = assign_files(["apps/web/package.json", "apps/web/tools/gen.py"])
    assert set(units) == {".", "apps/web"}


def test_ignored_directories():
    assert is_ignored("web/node_modules/x/package.json")
    assert is_ignored(".venv/lib/a.py")
    assert not is_ignored("src/builder/a.py")


def test_empty_repository_still_has_a_root_unit():
    assert assign_files([]) == {".": ()}


def test_undeclared_python_directory_owns_all_its_files():
    units = assign_files(["package.json", "ml/data.yaml", "ml/ruff.toml", "ml/src/train.py"])
    assert units == {
        ".": ("package.json",),
        "ml": ("ml/data.yaml", "ml/ruff.toml", "ml/src/train.py"),
    }


def test_paths_outside_the_repository_are_dropped():
    assert assign_files(["/x.py", "", ".", "../b.py", "a.md"]) == {".": ("a.md",)}
