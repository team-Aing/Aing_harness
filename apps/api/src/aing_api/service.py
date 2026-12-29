"""Analysis, preview, and pull request creation for one repository."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from aing_analyzer.analyze import analyze, select_files
from aing_analyzer.models import Analysis, FileEntry, Snapshot
from aing_analyzer.units import assign_files
from aing_catalog.models import Catalog
from aing_github.models import GitHubApi, NewFile, PullRequest, Repo, Tree
from aing_pr_engine.describe import pr_body, pr_title
from aing_pr_engine.models import BaseFile, BaseTree, Plan, Selection
from aing_pr_engine.plan import build_plan
from aing_recommender.models import Recommendation
from aing_recommender.recommend import recommend

_BLOB_READERS = 8


class ServiceError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def analyze_repository(
    github: GitHubApi, catalog: Catalog, owner: str, name: str, branch: str | None
) -> tuple[str, Analysis, tuple[Recommendation, ...]]:
    repo = github.repo(owner, name)
    branch = branch or repo.default_branch
    analysis = analyze(_snapshot(github, repo, github.tree(repo, branch)))
    return branch, analysis, recommend(catalog, analysis)


def preview(
    github: GitHubApi,
    catalog: Catalog,
    owner: str,
    name: str,
    branch: str,
    selection: Selection,
) -> Plan:
    repo = github.repo(owner, name)
    return _plan(github, catalog, repo, github.tree(repo, branch), selection)


def open_pull_request(
    github: GitHubApi,
    catalog: Catalog,
    owner: str,
    name: str,
    branch: str,
    selection: Selection,
    base_sha: str,
    digest: str,
) -> PullRequest:
    repo = github.repo(owner, name)
    if not repo.can_write:
        raise ServiceError("no_write_access", "You cannot write to this repository.")
    tree = github.tree(repo, branch)
    if tree.commit != base_sha:
        raise ServiceError("base_changed", "The base branch changed. Preview again.")
    plan = _plan(github, catalog, repo, tree, selection)
    if plan.digest != digest:
        raise ServiceError("preview_changed", "The changes differ from the preview. Preview again.")
    if plan.conflicts:
        raise ServiceError("unresolved_conflict", "Choose to keep or replace every conflict.")
    if not plan.writes:
        raise ServiceError("no_changes", "There is nothing to change.")
    return github.create_pull_request(
        repo,
        branch,
        plan.base_sha,
        f"harness/{datetime.now(UTC):%Y%m%d-%H%M%S}",
        [NewFile(change.path, change.mode, change.content) for change in plan.writes],
        pr_title(github.recent_pull_titles(repo)),
        pr_body(plan, catalog, selection),
    )


def _plan(
    github: GitHubApi, catalog: Catalog, repo: Repo, tree: Tree, selection: Selection
) -> Plan:
    base = BaseTree(
        commit=tree.commit,
        truncated=tree.truncated,
        files={file.path: BaseFile(file.sha, file.mode) for file in tree.files},
        other_paths=frozenset(tree.other_paths),
    )
    plan = build_plan(
        catalog, base, lambda path: github.blob(repo, base.files[path].sha), selection
    )
    # The analyzer's units depend on file paths only, so no contents are needed here.
    known = assign_files(base.files).keys()
    if unknown := sorted({unit for item in selection.items for unit in item.units} - known):
        raise ServiceError("invalid_unit", f"Not a directory with its own stack: {unknown[0]}")
    return plan


def _snapshot(github: GitHubApi, repo: Repo, tree: Tree) -> Snapshot:
    files = tuple(FileEntry(file.path, file.size) for file in tree.files)
    shas = {file.path: file.sha for file in tree.files}
    selected = select_files(files)
    with ThreadPoolExecutor(_BLOB_READERS) as pool:
        texts = pool.map(lambda path: _text(github.blob(repo, shas[path])), selected)
        contents = {
            path: text for path, text in zip(selected, texts, strict=True) if text is not None
        }
    return Snapshot(tree.commit, files, tree.truncated, contents)


def _text(content: bytes) -> str | None:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
