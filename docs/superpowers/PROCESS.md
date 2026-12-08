# Process record — `todo` CLI

What actually happened while building this example with the superpowers
plugin (version 7.0.2), phase by phase: which skill ran, what it produced,
which reviews were done and what they found.

## Phase 1 — design and plan (no code, no commits)

| Step | Skill | Output |
|---|---|---|
| Session start | `superpowers:using-superpowers` (loaded automatically by the plugin's session hook) | — |
| Design | `superpowers:brainstorming` | `docs/superpowers/specs/2026-12-08-todo-cli-design.md` |
| Plan | `superpowers:writing-plans` | `docs/superpowers/plans/2026-12-08-todo-cli.md` |

Notes:

- The user had fixed the product setting in advance and asked for no
  questions, so the brainstorming conversation was replaced by autonomous
  decisions. They are listed with reasons in the spec's "Decisions (made
  autonomously)" section (27 at the end of phase 1).
- Three approaches were compared (single module; `store.py` + `cli.py`;
  layered with classes). The two-module one was chosen.
- **Builder check** (part of brainstorming): a fresh subagent read the spec as
  someone who had to plan from it. It came back with two questions — whether
  the "no commits" rule outlived phase 1, and how deeply `load` should
  validate the data file. Both were settled in the spec (decisions 24–26).
- **Plan self-review** (part of writing-plans): found and fixed three problems
  before anything was built — a test that assumed argparse rejects
  `"-5 apples"` (it does not, because of the space), wrong expected test
  counts, and a `NotADirectoryError` case that had been placed in the wrong
  task. It also added decision 27 (an empty data file counts as an empty list).

## Phase 2 — implementation

Skills invoked by the controlling session:

| Skill | Used for |
|---|---|
| `superpowers:subagent-driven-development` | Executing the plan: one fresh implementer subagent per task, one reviewer subagent per task, one whole-branch review at the end |
| `superpowers:requesting-code-review` | Loaded before the first review; its `code-reviewer.md` template was used for the final whole-branch review |
| `superpowers:verification-before-completion` | Final run of the whole suite before claiming completion |

Skill invoked by the subagents:

| Skill | Used by |
|---|---|
| `superpowers:test-driven-development` | All five implementer subagents (Tasks 1–4 and the fix wave). Each was instructed to invoke it first; asked afterwards, each confirmed it had called the skill as its first action. This is their own statement — the controlling session cannot see subagent tool calls — and the RED/GREEN output in their reports is the supporting evidence |

### Setup

- Pre-flight scan of the plan (required by subagent-driven-development): each
  task checked against itself and against the tasks it shares files or
  interfaces with. No conflicts found.
- Deviations from the skill's defaults, each a recorded ruling:
  - The skill's helper scripts (`sdd-workspace`, `task-brief`,
    `review-package`) were not permitted to run in this environment. The
    workspace was created by hand, implementers read their task section
    straight from the plan file, and reviewers fetched the diff with
    `git diff BASE..HEAD`.
  - Work was committed on `main` with no worktree or feature branch, because
    the repository had no commits to branch from and the user had authorised
    committing here.
  - `.gitignore` got a fourth line, `.process-logs/*.err`, at the user's
    request.
  - Tests were run with the user-supplied virtualenv
    (`/workspace/superpowers-demo-venv/bin/python -m pytest`, pytest 9.2.0)
    instead of the plan's `python3 -m pytest`.

### Tasks

Implementers and task reviewers ran on the Sonnet model. Every implementer
report contains RED (failing run before the code) and GREEN (passing run
after) output.

| Task | Commit | RED → GREEN | Task review (spec / quality) |
|---|---|---|---|
| 1. Project skeleton and in-memory operations | `53710d4` | ImportError on `todo_cli.store` → 8 passed | ✅ / Approved — 0 Critical, 0 Important, 3 Minor |
| 2. Loading and atomic saving | `5e75dc7` | 25 failed, 8 passed → 33 passed | ✅ / Approved — 0 Critical, 0 Important, 3 Minor |
| 3. CLI: path resolution, `add`, `list` | `64c2ab7` | ImportError on `cli` → 51 passed | ✅ / Approved — 0 Critical, 0 Important, 2 Minor |
| 4. CLI: `done`, `remove`, `clear-done`, errors, `python -m` | `8b28076` | 15 failed, 53 passed → 68 passed | ✅ / Approved — 0 Critical, 0 Important, 3 Minor |

No task needed a fix round. The Minor findings were deferred to the final
review. In Task 4, two new tests (`test_non_integer_id_is_a_usage_error`)
already passed at the RED stage, because argparse also exits 2 for an unknown
command; the implementer reported this and kept the tests.

Where a task reviewer said it could not verify something from the diff alone
(files staged, test counts), the controlling session checked it directly with
`git show --stat`, `git status` and a test run.

### Final whole-branch review

Range `0d228af..b71002b`, most capable model (Fable), using the
`requesting-code-review` template. The reviewer ran the suite (68 passed) and
tried the CLI by hand.

Result: **ready to merge with fixes** — 0 Critical, 2 Important, 5 Minor.

| Finding | Severity | Outcome |
|---|---|---|
| `clear-done` with nothing to clear still saved, creating or rewriting the data file (the spec says only state-changing commands save) | Important | Fixed in `2d9d033` |
| README linked to this file before it existed | Important | Resolved by writing this file |
| Text containing a byte that is not valid UTF-8 crashed `save` with a traceback and left a `.tmp` file | Minor | Fixed in `2d9d033` — now a usage error (spec decision 29) |
| A newline inside todo text broke the one-line-per-todo `list` output | Minor | Fixed in `2d9d033` — whitespace runs collapse to one space (spec decision 28) |
| Atomic replace swaps the inode, so a symlinked data file becomes a regular file and custom permissions are lost | Minor | Left; follows from spec decision 17 |
| README does not mention that an empty `TODO_FILE` is ignored | Minor | Left |
| `__main__.py` / `__init__.py` lack `from __future__ import annotations` | Minor | Left; no effect |

The seven Minor findings deferred from the task reviews were triaged by the
final reviewer: one was the `clear-done` issue above; the other six were
"leave" (`select` with an unknown filter, `remove` by equality, non-positive or
duplicate ids in hand-edited files, `_due` control flow, `done` re-scanning the
list, write-error reason only prefix-tested).

Things the reviewer set aside as out of scope, accepted as such: no tilde
expansion for a quoted `TODO_FILE="~/x"`; `BrokenPipeError` on
`todo list | head`; no home directory; pathological JSON; no read-only
directory test; no `fsync` or locking.

**Fix wave:** one implementer subagent (Sonnet), TDD: 3 new tests failed, 68
passed → 71 passed. Commit `2d9d033`.

**Scoped re-review of the fix wave** (Sonnet, range `b71002b..2d9d033`): all
three fixes confirmed, no new defects. Approved.

### Verification

`superpowers:verification-before-completion`: the controlling session ran the
whole suite itself after the fix wave:

```
$ /workspace/superpowers-demo-venv/bin/python -m pytest -v
...
============================== 71 passed in 0.22s ==============================
```

38 tests in `tests/test_cli.py`, 33 in `tests/test_store.py`, no warnings.

### Files produced in phase 2

| File | Written by |
|---|---|
| `pyproject.toml`, `.gitignore`, `src/todo_cli/__init__.py` | Task 1 |
| `src/todo_cli/store.py`, `tests/test_store.py` | Tasks 1–2 |
| `src/todo_cli/cli.py`, `tests/test_cli.py` | Tasks 3–4, fix wave |
| `src/todo_cli/__main__.py` | Task 4 |
| `README.md` | Controlling session |
| `docs/superpowers/PROCESS.md` (this file); spec decisions 28–29 | Controlling session |

### Commits

```
0d228af docs: add todo CLI design spec and implementation plan
53710d4 feat: project skeleton and in-memory todo operations
5e75dc7 feat: load and atomically save the todo data file
64c2ab7 feat: todo CLI with add and list
8b28076 feat: done, remove, clear-done, error reporting and python -m entry point
b71002b docs: add README with usage and test instructions
2d9d033 fix: clear-done no-op does not write; todo text is one valid UTF-8 line
```

followed by the commit that adds this file.

### Not done

- `superpowers:using-git-worktrees` and
  `superpowers:finishing-a-development-branch` were not run: there is one
  branch (`main`), nothing to merge, and pushing was forbidden.
- Nothing was pushed, and `pip install -e .` was not run (no network); the
  `todo` console script declared in `pyproject.toml` is therefore untested.
  `python -m todo_cli` is covered by a subprocess test.
- `.process-logs/` was never staged or modified.
