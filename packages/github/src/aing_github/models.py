from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


class GitHubError(RuntimeError):
    """GitHub refused or failed a request. `status` is GitHub's HTTP status, or 0 for no answer."""

    def __init__(self, status: int, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


@dataclass(frozen=True)
class User:
    id: int
    login: str
    avatar_url: str


@dataclass(frozen=True)
class Repo:
    owner: str
    name: str
    private: bool
    default_branch: str
    can_write: bool


@dataclass(frozen=True)
class TreeEntry:
    path: str
    mode: str
    sha: str
    size: int


@dataclass(frozen=True)
class Tree:
    """Regular files only. Symlinks and submodules appear in `other_paths`."""

    commit: str
    truncated: bool
    files: tuple[TreeEntry, ...]
    other_paths: tuple[str, ...]


@dataclass(frozen=True)
class NewFile:
    path: str
    mode: str
    content: bytes


@dataclass(frozen=True)
class PullRequest:
    number: int
    url: str
    branch: str


class GitHubApi(Protocol):
    def user(self) -> User: ...

    def repos(self) -> list[Repo]:
        """Repositories that both the user and the installed App can reach."""
        ...

    def repo(self, owner: str, name: str) -> Repo:
        """One repository from the same set as `repos`. Raises GitHubError(404) otherwise."""
        ...

    def tree(self, repo: Repo, branch: str) -> Tree: ...

    def blob(self, repo: Repo, sha: str) -> bytes: ...

    def recent_pull_titles(self, repo: Repo) -> list[str]: ...

    def create_pull_request(
        self,
        repo: Repo,
        base_branch: str,
        base_commit: str,
        branch: str,
        files: Sequence[NewFile],
        title: str,
        body: str,
    ) -> PullRequest:
        """Create one tree, one commit, one branch, and one PR. Never touch the base branch."""
        ...
