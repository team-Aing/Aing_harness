---
name: verification-before-completion
description: Use when you are about to say work is done, fixed, passing or ready, or before a commit or pull request that implies it. Do not use to choose which tests a change needs (that is testing work), to judge code quality or security (that is review), or for answers that claim nothing about code or system state.
---
# Verification before completion

A claim about code needs output from a command run after the last edit. Reading the code, an
earlier run or another agent's report is not that evidence.

## 1. List the claims

Write down each thing you are about to assert, including implied ones ("done" implies it builds
and the requested behavior works). Compare the list with the original request, item by item.

## 2. Match each claim to proof

Take commands from CI workflows, the README, task runner and package scripts; do not invent them.

| Claim | Proof |
| --- | --- |
| Tests pass | The test run, with the number of tests that ran and were skipped |
| Bug fixed | The original reproduction failed before the change and succeeds after it |
| Builds, types, lint | Each command itself. One passing does not imply another |
| A service or UI works | A request or interaction against a process started after the change |
| A script or migration works | A run on disposable data, then inspecting the result |
| Delegated work is complete | The diff and your own run, not the delegate's summary |

Ask before a proof that costs money, takes long, deletes data or touches a shared system.

## 3. Run and read

- Read the whole result and the exit code. A pipe such as `test | tail` reports the last
  command's status. Use `set -o pipefail` or run without the pipe.
- Check that your code was exercised. Zero collected tests, a filter that matched nothing, a
  cached result, a stale build output or an old server process all look like success.
- A new test that never failed proves little. See it fail once without the fix.
- Count warnings, skips and retries that are new since before the change.
- Check `git status` and the diff for untracked files the change needs, leftover debug code and
  edits you did not intend. A local pass can depend on a file that will not be committed.

## 4. When a check fails

Say so with the failing output. Fix it and rerun every proof the fix could affect. Do not weaken,
skip or delete a check to get a pass without the user's approval. To call a failure pre-existing,
show it on the base revision without discarding uncommitted work.

## 5. Report

- Verified: each claim with its command and result.
- Not verified: what was not run, why (no credentials, hardware, network), and the command the
  user can run.
- Changed from the request: anything skipped, reduced or assumed.

Use "should work" only under "Not verified".
