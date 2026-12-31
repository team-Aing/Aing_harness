import pytest
from aing_analyzer.models import Analysis, Evidence, Unit
from aing_catalog.models import Catalog, Item, Requires
from aing_recommender.models import Recommendation
from aing_recommender.recommend import recommend


def unit(path, stacks=(), tools=(), signals=(), weak=()):
    evidence = tuple(
        Evidence(name, f"{path}/file", "weak" if name in weak else "strong")
        for name in (*stacks, *tools, *signals)
    )
    return Unit(path, tuple(stacks), tuple(tools), tuple(signals), evidence)


def item(item_id="alpha", scope="unit", **requires):
    requires = Requires(**{key: tuple(value) for key, value in requires.items()})
    return Item(item_id, "skill", "1.0.0", "area", ("claude",), "Summary.", scope, requires)


def run(items, *units):
    catalog = Catalog("1.0.0", {entry.id: entry for entry in items})
    return recommend(catalog, Analysis("sha", False, units, ()))


def one(entry, *units) -> Recommendation:
    (result,) = run([entry], *units)
    return result


@pytest.mark.parametrize(
    ("field", "kind", "name"),
    [
        ("all_stacks", "stacks", "python"),
        ("any_stacks", "stacks", "python"),
        ("tools", "tools", "ruff"),
        ("signals", "signals", "training_code"),
    ],
)
def test_each_requirement_kind_met_and_unmet(field, kind, name):
    entry = item(**{field: [name]})

    met = one(entry, unit("ml", **{kind: [name]}))
    assert met == Recommendation(
        "alpha", "strong", ("ml",), (Evidence(name, "ml/file", "strong"),), ()
    )

    unmet = one(entry, unit("ml"))
    assert unmet == Recommendation("alpha", "not_applicable", (), (), (name,))


def test_requirement_is_checked_against_its_own_kind():
    result = one(item(tools=["ruff"]), unit("ml", stacks=["ruff"]))

    assert result.level == "not_applicable"


def test_weak_evidence_gives_possible():
    entry = item(all_stacks=["python", "fastapi"])

    result = one(entry, unit("api", stacks=["python", "fastapi"], weak=["fastapi"]))

    assert result.level == "possible"
    assert result.units == ("api",)


def test_any_strong_member_of_a_group_is_enough():
    entry = item(any_stacks=["react", "nextjs"])

    result = one(entry, unit("web", stacks=["react", "nextjs"], weak=["react"]))

    assert result.level == "strong"
    assert [e.finding for e in result.evidence] == ["nextjs", "react"]


def test_only_units_of_the_best_level_are_listed():
    entry = item(all_stacks=["python"])

    result = one(
        entry,
        unit("c", stacks=["python"]),
        unit("b", stacks=["python"], weak=["python"]),
        unit("a", stacks=["python"]),
        unit("d"),
    )

    assert result.level == "strong"
    assert result.units == ("a", "c")
    assert [e.file for e in result.evidence] == ["a/file", "c/file"]


def test_requirements_are_not_combined_across_units():
    entry = item(all_stacks=["python", "react"])

    result = one(entry, unit("a", stacks=["python"]), unit("b", stacks=["react"]))

    assert result.level == "not_applicable"


def test_repo_scope_has_no_units():
    result = one(item(scope="repo", tools=["ruff"]), unit("."), unit("ml", tools=["ruff"]))

    assert result.level == "strong"
    assert result.units == ()
    assert result.evidence == (Evidence("ruff", "ml/file", "strong"),)


@pytest.mark.parametrize(("scope", "units"), [("unit", (".", "ml")), ("repo", ())])
def test_neutral_item_is_possible(scope, units):
    result = one(item(scope=scope), unit("ml"), unit("."))

    assert result == Recommendation("alpha", "possible", units, (), ())


def test_missing_names_the_closest_unit():
    entry = item(all_stacks=["python", "pytorch"], tools=["ruff"], signals=["training_code"])

    result = one(entry, unit("a"), unit("b", stacks=["python", "pytorch"], tools=["ruff"]))

    assert result.missing == ("training_code",)


def test_unmet_any_group_is_one_entry():
    entry = item(any_stacks=["react", "nextjs"], tools=["jest"])

    result = one(entry, unit("."))

    assert result.missing == ("react|nextjs", "jest")


@pytest.mark.parametrize("units", [(), (unit("."),)])
def test_empty_repository(units):
    results = run([item("neutral"), item("needs", all_stacks=["rust"])], *units)

    assert [(r.item_id, r.level, r.missing) for r in results] == [
        ("neutral", "possible", ()),
        ("needs", "not_applicable", ("rust",)),
    ]


def test_results_are_ordered_by_level_then_id():
    items = [
        item("e", all_stacks=["rust"]),
        item("d"),
        item("c", all_stacks=["python"]),
        item("b"),
        item("a", all_stacks=["python"]),
        item("aa", all_stacks=["java"]),
    ]

    results = run(items, unit(".", stacks=["python"]))

    assert [r.item_id for r in results] == ["a", "c", "b", "d", "aa", "e"]
