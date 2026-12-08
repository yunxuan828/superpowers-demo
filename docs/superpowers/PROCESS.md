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

### Not done (as of the end of phase 2)

- `superpowers:using-git-worktrees` and
  `superpowers:finishing-a-development-branch` were not run: there is one
  branch (`main`), nothing to merge, and pushing was forbidden.
- Nothing was pushed, and `pip install -e .` was not run (no network); the
  `todo` console script declared in `pyproject.toml` is therefore untested.
  `python -m todo_cli` is covered by a subprocess test.
- `.process-logs/` was never staged or modified.

## Codex review round 1

An independent reviewer (Codex) reviewed all eight commits up to `4affdc8`
and reported 1 High, 4 Medium and 3 Low findings plus a note on the repository.
The user set the scope: fix High and Medium, fix two of the Low findings, the
third optional, and use the simplest option for symlinks (refuse them).

Skills invoked by the controlling session, which did this round itself with
no subagents:

| Skill | Used for |
|---|---|
| `superpowers:receiving-code-review` | Checking each finding against the code before acting on it |
| `superpowers:test-driven-development` | Regression tests first, watched failing, then the fixes |

**Verification of the findings.** Every claim was turned into a test and run
against the unchanged code first. All of them reproduced: 34 new or changed
tests failed (69 passed), each for the reason the review gave — for example
the planted symlink's target was overwritten with the JSON, the `0600` check
saw `0644`, `2026-W50-4` was accepted, and the escaped surrogate and the
5000-digit integer produced `UnicodeEncodeError` / `ValueError` tracebacks. No
finding was rejected as wrong.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | High | Fixed temp name `<name>.tmp` is written through a planted symlink | Fixed: `tempfile.mkstemp` in the target directory (unpredictable name, exclusive create), written through the open descriptor, removed on failure. The stale-`.tmp` test was replaced by two regressions: planted symlink and its target stay intact; a failed replace keeps the original and leaves no temp file. Spec decision 30 |
| 2 | Medium | A `0600` data file becomes `0644` after a save | Fixed: the data file is always `0600` after a save. Spec decision 31 |
| 3 | Medium | Load follows a symlinked data file, save replaces the link | Fixed the way the user chose: both refuse a symlink, existing or dangling, with `is a symbolic link; use the path of the real file`. Spec decision 32 |
| 4 | Medium | Escaped lone surrogates, oversized integers (and deep nesting) crash instead of giving `cannot read` | Fixed: `load` checks the parsed document can be re-encoded as UTF-8 (covers keys and extra fields) and turns the parser's `ValueError` / `RecursionError` into `StoreError`. CLI tests assert exit 1, one stderr line, file unchanged. Spec decision 33 |
| 5 | Medium | Duplicate ids make `done` / `remove` ambiguous | Fixed: ids must be positive and unique, `next_id` positive. This reverses the phase-2 final review's "leave". Spec decision 33 |
| 6 | Low | `--due` accepts ISO week dates on newer Pythons | Fixed: the value must equal the parsed date's `isoformat()`; the length check became redundant and was removed. Spec decision 35 |
| 7 | Low | A path under a regular file is treated as an empty list | Fixed: it is now a `cannot read` error. This reverses a phase-1 plan choice (decision 34). The old "cannot write" test relied on that behaviour, so it was replaced by one that uses a read-only directory; that replacement passed before any code change, because the write-error path already worked |
| 8 | Low | `done` searches the list twice | Not changed (the user marked it optional). The cost is negligible and changing `mark_done`'s return type would alter the store interface and its tests for no visible gain. Spec decision 36 |
| 9 | Note | `.process-logs/` is only partly ignored | Not changed, on the user's instruction: the directory is not committed and `.gitignore` stays as it is |
| 10 | Note | Codex could run only 9 of 71 tests (its sandbox had no writable temp directory) | Not a code problem; the full suite runs here |

One addition beyond the review: `cli.main` now also reports a `StoreError`
raised by `save` as `cannot write`, so the symlink refusal cannot surface as a
traceback if a link appears between load and save. No test reaches that
branch through the CLI, because `load` refuses the link first; `save`'s own
refusal is tested at the store level.

Known limits of the fixes: only the data file itself is checked for being a
symlink, not its parent directories, and the check-then-write is not atomic
(the final `os.replace` does not follow a link, so a late-planted link is
replaced rather than written through). A file that was deliberately
group- or world-readable becomes `0600` on the next save.

**Result:** commit `56bb8cc`. After it:

```
$ PYTHONPATH=src /workspace/superpowers-demo-venv/bin/python -m pytest -q
........................................................................ [ 69%]
...............................                                          [100%]
103 passed in 0.25s
```

At the time of that commit no independent re-review had been done; Codex
re-reviewed it in round 2 below.

## Codex review round 2

Codex re-reviewed `56bb8cc`. It confirmed the seven round-1 fixes (with the
caveats listed below as Low findings) and reported 2 Medium and 3 Low findings,
no High. The user set the scope: fix both Medium findings in the simplest way;
leave the three Low findings and record them as known limits.

Skills: `superpowers:receiving-code-review` and
`superpowers:test-driven-development`, both already loaded in this session
from round 1 and followed again; the controlling session did the work itself
with no subagents.

**Verification of the findings.** Both Medium findings were written as tests
and run against the unchanged code first: 5 new tests failed (103 passed) with
exactly the tracebacks Codex described — `PermissionError` from
`Path.is_symlink()` and `ValueError: Exceeds the limit (4300 digits)` from
`json.dumps`. The three Low findings were assessed by reading the code only;
they were not reproduced.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | Medium | `is_symlink()` raises `PermissionError` when the parent directory is inaccessible, outside the read-error handler → traceback. A regression introduced by round 1's symlink check | Fixed: the check's `OSError` becomes `StoreError`, so the CLI prints `cannot read` and exits 1. Tests at store and CLI level (`list` and `add`) use a `0000` directory. Spec decision 37 |
| 2 | Medium | A `next_id` of 4300 nines loads, then `add` pushes it past Python's int-to-string limit and `json.dumps` raises `ValueError` | Fixed the simplest way: `save` turns that `ValueError` into `StoreError` before creating anything; the CLI prints `cannot write` and exits 1 with the file unchanged. `list` on such a file still works. No upper bound was added at load. Spec decision 38 |
| 3 | Low | The random temp name shortens the longest usable data-file name from 251 to about 242 bytes | Not changed; recorded as a known limit (spec decision 39). From reading the code the failure is an `OSError` from `mkstemp`, which the CLI reports as `cannot write`; this was not tested |
| 4 | Low | With an extreme umask the final mode is stricter than `0600` (umask `0777` → `0000`) | Not changed; recorded as a known limit (spec decision 40). The tool honours the user's umask |
| 5 | Low | The symlink check and the read/replace after it are not atomic | Not changed; recorded as a known limit (spec decision 41). The check prevents accidental divergence; it is not a security boundary |

**Result:** commit `3156a31`. After it:

```
$ PYTHONPATH=src /workspace/superpowers-demo-venv/bin/python -m pytest -q
........................................................................ [ 66%]
....................................                                     [100%]
108 passed in 0.27s
```

The three new inaccessible-directory tests are skipped when the suite runs as root
or on a non-POSIX system; here they ran (108 passed, none skipped). At the
time of that commit it had not been independently re-reviewed; Codex
re-reviewed it in round 3 below.

## Codex review round 3

Codex's final re-review confirmed both round-2 Medium fixes (it checked that a
failing `is_symlink()` gives `cannot read` and an overflowing `next_id` gives
`cannot write` before anything is written, both exit 1) and found no other
substantive issue. One Low finding remained, about the tests only.

Skill: `superpowers:receiving-code-review`, loaded earlier in this session and
followed again. No production code changed, so there was no red-green cycle
for product behaviour; the finding was reproduced first instead. The
controlling session did the work itself with no subagents.

| Severity | Finding | Outcome |
|---|---|---|
| Low | The two round-2 overflow tests hard-code Python's default 4300-digit integer conversion limit, so they fail when the limit is disabled or raised, and their fixture file fails to load when it is lower | Fixed, and widened: see below |

**Verification.** Running the suite with the limit disabled
(`python -X int_max_str_digits=0 -m pytest`) gave 6 failed, 102 passed — the
two tests Codex named plus four it did not: the 5000-digit "integer too large
to load" cases added in round 1 (one in `tests/test_store.py`, three in
`tests/test_cli.py`) depend on the ambient limit in the same way. The first
attempt, with the `PYTHONINTMAXSTRDIGITS=0` environment variable, was not
permitted to run in this environment, so the `-X` option was used.

**Fix.** A new `tests/conftest.py` fixture, `int_digit_limit`, sets the limit
to 4300 with `sys.set_int_max_str_digits`, restores the previous value
afterwards, and skips the test on interpreters that have no such setting. All
six tests now use it and build their oversized numbers from the fixture's
value; the four 5000-digit cases moved out of their parametrised lists into
two tests of their own. The test count is unchanged (four cases removed, four
added).

**Result**, in the commit that adds this section:

```
$ PYTHONPATH=src /workspace/superpowers-demo-venv/bin/python -m pytest -q
........................................................................ [ 66%]
....................................                                     [100%]
108 passed in 0.29s
```

Also 108 passed with `-X int_max_str_digits=0` and with
`-X int_max_str_digits=1000`. The skip branch for interpreters without the
setting was not exercised (Python 3.13 here has it). One thing the fixture
does not cover: `test_python_dash_m_smoke` runs the CLI in a subprocess, but
it uses no large numbers, so the ambient limit does not affect it.
