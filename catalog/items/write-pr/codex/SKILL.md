---
name: write-pr
description: Use when preparing or opening a pull request, or rewriting its title, body or labels. Do not use to make commits (git-commit), to file follow-up work (write-issue), or to answer review comments on an open PR (resolve-reviews).
---
# Write a pull request

## 1. Establish what is in it

- Find the base branch: the user's word, then the branch's existing PR (`gh pr view`), then the
  default branch (`gh repo view --json defaultBranchRef`). Stacked branches have another base.
- Fetch it, then read `git log <base>..HEAD` and `git diff <base>...HEAD` (three dots).
- Describe the diff, not your memory of the session. Reverted experiments are not changes.
- `git status`: uncommitted work is not in the PR. Point it out.
- Flag unrelated commits, merge noise, secrets and large or generated files before going on.

## 2. Follow the repository

- Look for a template: `pull_request_template.md` in `.github/`, the root or `docs/`, or a
  `PULL_REQUEST_TEMPLATE/` directory. Fill every section; write why one does not apply.
- Read recent merged PRs with `gh pr list --state merged --limit 10 --json title,body,labels`.
  Match title form and language. With squash merges the title becomes the commit subject.
- Use only labels that `gh label list` shows, chosen the way recent PRs use them.

## 3. Write the body

- Why: the problem, in terms a reviewer without your context understands.
- What changed: behavior first. Do not restate the file list.
- Decisions and trade-offs the reviewer should challenge, and where to start reading.
- Call out breaking changes, migrations, new dependencies, config or environment variables,
  and deploy order.
- Verification: the exact commands you ran and their results. Say what was not run. Tick a
  template checkbox only if it is true.
- Screenshots for visible changes if you have real ones; otherwise say they are missing.
- Use `Closes #n` only when merging fully resolves the issue, else `Refs #n`. Confirm the
  number with `gh issue view`.
- No secrets, internal URLs or personal data copied from logs.

## 4. Publish with approval

Show the title, body, labels, base and head, and draft or ready. Ask before pushing and before
creating or editing the PR. Approval for one does not cover later pushes.

- Check `gh pr view` first. If a PR exists, update it with `gh pr edit` and keep anything
  people added to the body by hand.
- Push with `git push -u <remote> <branch>`. Never force push without explicit approval.
- Create with `gh pr create --base <base> --title <title> --body-file <file>`, adding
  `--draft` or `--label` as agreed. Write the body file outside the repository.
- Do not merge or enable auto-merge.

Report the PR URL or the drafted text, the check status if you looked, and what is unverified.
