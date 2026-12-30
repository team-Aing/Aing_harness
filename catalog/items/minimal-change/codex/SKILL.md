---
name: minimal-change
description: Use when implementing a fix or small feature that should leave the smallest complete diff, especially in a large or unfamiliar codebase. Do not use when the goal is restructuring existing code (refactor-safely) or the request still needs to be specified (planning).
---
# Minimal change

Smallest means the least new code and surface that fully solves the task, not the fewest lines
typed.

## 1. Pin down done

State the required behavior and how you will check it. For a bug, reproduce it first.

## 2. Look for what already exists

Stop at the first that works:

1. Nothing to write: the feature exists, or a config option or flag does it.
2. Code in this repository. Search by behavior and by domain words, and check utility and
   shared modules and how sibling features solve the same thing.
3. The language or framework already in use, at the locked version.
4. A dependency already declared in the manifest. Do not rely on one that is only transitive.
5. New code.

A new dependency needs the user's approval; say what it replaces and what it adds.

## 3. Put the change in the right place

- Find every caller of what you are about to change.
- Fix where the wrong value or decision originates. One guard in a shared function beats
  copies at each call site, but check that every caller wants the new behavior.
- A small patch in the wrong layer is not minimal: it leaves the other paths broken.

## 4. Keep the diff narrow

- No renames, reformatting, import sorting or cleanup of nearby code. If a formatter rewrites
  a whole file, limit it to your lines or tell the user.
- No new option, parameter, interface or abstraction for a single current use.
- No handling for states that the code cannot reach.
- Keep input validation at trust boundaries, error handling that prevents data loss, security
  checks and accessibility. Size is never a reason to drop these.
- Do not edit generated or vendored files; change their source.

## 5. Verify and trim

- Run the check from step 1 and the relevant project tests. Non-trivial logic gets a test that
  fails without the change.
- Read `git diff` line by line. Each hunk must be needed for the task; remove the rest,
  including debug output and your own unused helpers or imports.
- Revert only edits you made. Leave the user's other changes alone.

Report what changed and what you reused, problems noticed but left alone, any known limit of
the simple approach and when it would need replacing, and what was not tested.
