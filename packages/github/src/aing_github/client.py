import base64
from collections.abc import Iterator, Sequence
from typing import Any
from urllib.parse import quote

import httpx

from .http import read_json, send
from .models import GitHubError, NewFile, PullRequest, Repo, Tree, TreeEntry, User

API_URL = "https://api.github.com"
_PAGE_SIZE = 100
_REGULAR_FILE_MODES = ("100644", "100755")


class GitHub:
    """GitHubApi with the user access token of a GitHub App."""

    def __init__(self, token: str, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(timeout=20)
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def user(self) -> User:
        data = self._get("/user")
        return User(data["id"], data["login"], data["avatar_url"])

    def repos(self) -> list[Repo]:
        repos = []
        for installation in self._installations():
            try:
                repos += self._installation_repos(installation["id"])
            except GitHubError as error:
                # A suspended installation or one behind SSO must not hide the others.
                if error.status != 403:
                    raise
        return repos

    def repo(self, owner: str, name: str) -> Repo:
        for installation in self._installations():
            if installation["account"]["login"].lower() != owner.lower():
                continue
            for repo in self._installation_repos(installation["id"]):
                if repo.name.lower() == name.lower():
                    return repo
        raise GitHubError(404, "The repository is not available")

    def tree(self, repo: Repo, branch: str) -> Tree:
        ref = self._get(f"{_repo_path(repo)}/git/ref/heads/{_quoted(branch)}")
        commit = ref["object"]["sha"]
        data = self._get(
            f"{_repo_path(repo)}/git/trees/{_quoted(self._tree_sha(repo, commit))}?recursive=1"
        )
        files, other_paths = [], []
        for entry in data["tree"]:
            if entry["type"] == "blob" and entry["mode"] in _REGULAR_FILE_MODES:
                files.append(TreeEntry(entry["path"], entry["mode"], entry["sha"], entry["size"]))
            elif entry["type"] != "tree":
                other_paths.append(entry["path"])
        return Tree(commit, data["truncated"], tuple(files), tuple(other_paths))

    def blob(self, repo: Repo, sha: str) -> bytes:
        data = self._get(f"{_repo_path(repo)}/git/blobs/{_quoted(sha)}")
        return base64.b64decode(data["content"])

    def recent_pull_titles(self, repo: Repo) -> list[str]:
        pulls = self._get(f"{_repo_path(repo)}/pulls?state=all&per_page=30")
        return [pull["title"] for pull in pulls]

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
        root = _repo_path(repo)
        base_tree = self._tree_sha(repo, base_commit)
        entries = [
            {
                "path": file.path,
                "mode": file.mode,
                "type": "blob",
                "sha": self._new_blob(repo, file),
            }
            for file in files
        ]
        tree = self._post(f"{root}/git/trees", {"base_tree": base_tree, "tree": entries})
        commit = self._post(
            f"{root}/git/commits",
            {"message": title, "tree": tree["sha"], "parents": [base_commit]},
        )
        self._post(f"{root}/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit["sha"]})
        try:
            pull = self._post(
                f"{root}/pulls",
                {"title": title, "head": branch, "base": base_branch, "body": body},
            )
        except Exception:
            self._delete_branch(repo, branch)
            raise
        return PullRequest(pull["number"], pull["html_url"], branch)

    def _installations(self) -> Iterator[dict[str, Any]]:
        return self._pages("/user/installations", "installations")

    def _installation_repos(self, installation_id: int) -> Iterator[Repo]:
        path = f"/user/installations/{int(installation_id)}/repositories"
        for data in self._pages(path, "repositories"):
            yield Repo(
                owner=data["owner"]["login"],
                name=data["name"],
                private=data["private"],
                default_branch=data["default_branch"],
                can_write=bool(data.get("permissions", {}).get("push")) and not data["archived"],
            )

    def _pages(self, path: str, key: str) -> Iterator[dict[str, Any]]:
        page = 1
        while True:
            items = self._get(f"{path}?per_page={_PAGE_SIZE}&page={page}")[key]
            yield from items
            if len(items) < _PAGE_SIZE:
                return
            page += 1

    def _tree_sha(self, repo: Repo, commit: str) -> str:
        return self._get(f"{_repo_path(repo)}/git/commits/{_quoted(commit)}")["tree"]["sha"]

    def _new_blob(self, repo: Repo, file: NewFile) -> str:
        content = base64.b64encode(file.content).decode()
        payload = {"content": content, "encoding": "base64"}
        return self._post(f"{_repo_path(repo)}/git/blobs", payload)["sha"]

    def _delete_branch(self, repo: Repo, branch: str) -> None:
        try:
            self._send("DELETE", f"{_repo_path(repo)}/git/refs/heads/{_quoted(branch)}")
        except GitHubError:
            pass  # The failure that led here matters more.

    def _get(self, path: str) -> Any:
        return read_json(self._send("GET", path))

    def _post(self, path: str, payload: dict[str, object]) -> Any:
        return read_json(self._send("POST", path, json=payload))

    def _send(self, method: str, path: str, **options: Any) -> httpx.Response:
        return send(self._client, method, API_URL + path, headers=self._headers, **options)


def _repo_path(repo: Repo) -> str:
    return f"/repos/{_quoted(repo.owner)}/{_quoted(repo.name)}"


def _quoted(value: str) -> str:
    """Quote a path, one segment at a time. Dot segments would be resolved by the client."""
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise GitHubError(404, "Not found")
    return "/".join(quote(part, safe="@+") for part in parts)
