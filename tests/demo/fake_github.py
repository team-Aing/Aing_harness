"""In-memory GitHubApi and OAuth for tests and the demo server. Never used by apps/api."""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from urllib.parse import urlencode

from aing_github.models import GitHubError, NewFile, PullRequest, Repo, Tree, TreeEntry, User
from aing_github.oauth import Token

Files = dict[str, tuple[str, str]]  # path -> (mode, blob sha)


def blob_sha(content: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()


@dataclass
class Pull:
    number: int
    base: str
    branch: str
    commit: str
    files: tuple[NewFile, ...]
    title: str
    body: str
    merged: bool = False


@dataclass
class FakeRepo:
    repo: Repo
    branches: dict[str, str] = field(default_factory=dict)
    commits: dict[str, Files] = field(default_factory=dict)
    blobs: dict[str, bytes] = field(default_factory=dict)
    pulls: list[Pull] = field(default_factory=list)


class FakeGitHub:
    def __init__(
        self,
        user: User | None = None,
        pull_url: str = "http://localhost:3000/demo-pr/{}",
        auto_merge: bool = False,
    ) -> None:
        self._user = user or User(1, "demo", "")
        self._pull_url = pull_url
        self._auto_merge = auto_merge
        self._repos: dict[tuple[str, str], FakeRepo] = {}
        self._pull_count = 0
        # Set to make every call fail.
        self.failure: Exception | None = None

    def add_repo(
        self, owner: str, name: str, files: dict[str, str | bytes], can_write: bool = True
    ) -> FakeRepo:
        """An empty `files` gives a repository without commits."""
        fake = FakeRepo(Repo(owner, name, True, "main", can_write))
        self._repos[owner.lower(), name.lower()] = fake
        if files:
            self.push(owner, name, "main", files)
        return fake

    def push(self, owner: str, name: str, branch: str, files: dict[str, str | bytes]) -> str:
        fake = self.fake(owner, name)
        new = [
            NewFile(path, "100644", text.encode() if isinstance(text, str) else text)
            for path, text in files.items()
        ]
        fake.branches[branch] = self._commit(fake, fake.branches.get(branch), new)
        return fake.branches[branch]

    def fake(self, owner: str, name: str) -> FakeRepo:
        return self._repos[owner.lower(), name.lower()]

    def read(self, owner: str, name: str, path: str, branch: str = "main") -> bytes:
        fake = self.fake(owner, name)
        return fake.blobs[fake.commits[fake.branches[branch]][path][1]]

    def merge(self, owner: str, name: str, number: int) -> None:
        fake = self.fake(owner, name)
        pull = next(pull for pull in fake.pulls if pull.number == number)
        fake.branches[pull.base] = self._commit(fake, fake.branches[pull.base], pull.files)
        pull.merged = True

    def user(self) -> User:
        self._check()
        return self._user

    def repos(self) -> list[Repo]:
        self._check()
        return [fake.repo for fake in self._repos.values()]

    def repo(self, owner: str, name: str) -> Repo:
        self._check()
        if (owner.lower(), name.lower()) not in self._repos:
            raise GitHubError(404, "The repository is not available")
        return self.fake(owner, name).repo

    def tree(self, repo: Repo, branch: str) -> Tree:
        self._check()
        fake = self.fake(repo.owner, repo.name)
        if not fake.branches:
            raise GitHubError(409, "Git Repository is empty.")
        if branch not in fake.branches:
            raise GitHubError(404, "Branch not found")
        commit = fake.branches[branch]
        entries = tuple(
            TreeEntry(path, mode, sha, len(fake.blobs[sha]))
            for path, (mode, sha) in sorted(fake.commits[commit].items())
        )
        return Tree(commit, False, entries, ())

    def blob(self, repo: Repo, sha: str) -> bytes:
        self._check()
        return self.fake(repo.owner, repo.name).blobs[sha]

    def recent_pull_titles(self, repo: Repo) -> list[str]:
        self._check()
        return [pull.title for pull in reversed(self.fake(repo.owner, repo.name).pulls)]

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
        self._check()
        fake = self.fake(repo.owner, repo.name)
        if branch in fake.branches:
            raise GitHubError(422, "Reference already exists")
        fake.branches[branch] = self._commit(fake, base_commit, files)
        self._pull_count += 1
        number = self._pull_count
        fake.pulls.append(
            Pull(number, base_branch, branch, fake.branches[branch], tuple(files), title, body)
        )
        if self._auto_merge:
            self.merge(repo.owner, repo.name, number)
        return PullRequest(number, self._pull_url.format(number), branch)

    def _commit(self, fake: FakeRepo, parent: str | None, files: Sequence[NewFile]) -> str:
        tree = dict(fake.commits.get(parent, {}))
        for file in files:
            sha = blob_sha(file.content)
            fake.blobs[sha] = file.content
            tree[file.path] = (file.mode, sha)
        commit = hashlib.sha1(repr((parent, sorted(tree.items()))).encode()).hexdigest()
        fake.commits[commit] = tree
        return commit

    def _check(self) -> None:
        if self.failure:
            raise self.failure


class FakeOAuth:
    """Signs in without GitHub: the authorize step goes straight back to the callback."""

    def __init__(self, callback_url: str) -> None:
        self._callback_url = callback_url
        self.challenge = ""
        self.verifier = ""
        self.expires_in = 3600
        self.failure: Exception | None = None

    def authorize_url(self, state: str, code_challenge: str) -> str:
        self.challenge = code_challenge
        return f"{self._callback_url}?{urlencode({'code': 'demo', 'state': state})}"

    def exchange(self, code: str, code_verifier: str) -> Token:
        if self.failure:
            raise self.failure
        self.verifier = code_verifier
        return Token("demo-token", self.expires_in)
