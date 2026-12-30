---
name: refactor-safely
description: Use when changing code structure while behavior must stay identical, such as extract, inline, rename, move, split a module or remove duplication. Do not use for bug fixes or features (minimal-change), or for diagnosing a failure (systematic-debugging).
---
# Refactor safely

Behavior is fixed. Only structure changes.

## 1. Set the boundary

- State the goal and what counts as behavior here: return values, errors, side effects and
  their order, logs or metrics others parse, public names, serialized and stored formats.
- Check `git status`. Do not mix the refactor with uncommitted work; ask first.

## 2. Record a baseline

- Run the project's tests, type check and linter before editing. Write down failures that
  already exist, so they are not blamed on you or hidden later.
- Check that tests actually reach the code. A temporary deliberate break should make one fail;
  revert it afterwards.
- Where nothing fails, first write characterization tests that assert what the code does now,
  odd results included. Keep them in their own commit.
- If it cannot be tested, say so and ask before continuing.

## 3. Find the references a tool misses

Before a rename or move, search the whole repository for the old name, including:

- strings: reflection, dependency injection, dynamic imports, route and task names
- config, CI, scripts, templates, docs
- serialized data: class paths in pickles and checkpoints, JSON keys, database columns, enum
  values, queued messages

Names that outside consumers or stored data depend on stay, or keep an alias. Changing them is
a behavior change.

## 4. One step at a time

- Make one kind of transformation, such as only a move or only a rename.
- Run the relevant tests and type check after every step. On failure, undo that step and take a
  smaller one. Do not fix forward through several edits.
- Do not edit a test to make it pass. Updating an import or a renamed symbol is fine; changing
  an expected value is not.
- Move a file in one commit and edit it in the next, so history stays traceable.
- Commit each verified step if the user allows commits.

## 5. Stop when behavior would change

Duplicated code often differs in small ways: defaults, ordering, rounding, error types, null
handling. Do not pick a winner. Report the difference and ask. The same applies to a bug you
find on the way: keep it as is, note it, and fix it in a separate change once approved.

## 6. Finish

Run the full baseline again and compare. Read the whole diff for accidental changes such as a
dropped decorator, changed default, or altered initialization or import order.

Report the steps and commits, results before and after, areas no test covers, differences and
bugs found but not changed, and checks not run.
