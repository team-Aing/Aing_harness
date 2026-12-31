---
name: git-commit
description: Use when committing changes, splitting mixed work into several commits, or naming a branch in this repository. Do not use to open a pull request or write its description (write-pr does that), or to rewrite history that is already pushed.
---
# Git commit

## 1. See everything first

```
git status --porcelain -uall
git diff
git diff --cached
git branch --show-current
```

- Untracked files do not appear in `git diff`. Read them before deciding about them.
- Something already staged may be the user's own selection. Ask before adding to it or
  unstaging it.
- A merge, rebase or cherry-pick in progress changes what a commit means. Say so and ask.

## 2. Follow the repository's convention

- Read `git log -30 --format='%h %s'` and a few full bodies with `git log -5 --format=%B`.
- Read the contributing guide, commit lint config and commit template if present.
- Match the language, prefix and scope style, tense, length, issue references and trailers.
  A written rule wins over the log.

## 3. Split by concern

- One commit answers one "why". Separate behavior changes, refactors, formatting, dependency
  updates and generated files when they can stand alone.
- Keep together what must change together: code with its tests, a manifest with its lock file.
- Order commits so each one builds by itself.
- To split hunks within one file without an interactive prompt, save `git diff -- <file>` to a
  patch outside the repository, keep only the wanted hunks, then run
  `git apply --cached --recount <patch>`. The working file is not changed.

## 4. Leave out what does not belong

- Stage by explicit path. Do not use `git add -A`, `git add .` or `git commit -a`.
- Exclude changes you did not make for this task unless the user says otherwise.
- Never commit `.env` files, keys, tokens, credentials, model weights, datasets, dumps or local
  settings. Check the staged content for secrets, not only the file names.
- If a secret is already in a commit, stop and tell the user. A later deletion does not remove
  it, and the secret needs rotating.

## 5. Commit and check

- Review `git diff --cached` immediately before each commit.
- Pass a multi-line message with `git commit -F -` or a message file, to avoid quoting damage.
- If a commit hook fails, the commit did not happen. Fix the cause. Do not use `--no-verify`
  without approval, and do not `--amend` as if the commit existed.
- If a hook rewrote files, review and stage them again.
- Run `git status` and `git log --stat` over the new commits to confirm their contents.

## 6. Branches and limits

- Name branches as existing ones are named (`git branch -a`). Create one before committing if
  you are on the default or a protected branch.
- Ask before pushing, amending, rebasing, resetting or discarding changes.

Report each commit's hash and subject, the files left uncommitted and why, and which tests or
checks were not run.
