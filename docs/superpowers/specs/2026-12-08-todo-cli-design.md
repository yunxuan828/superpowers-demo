# `todo` CLI — Design

Date: 2026-12-08
Status: approved (the product setting was confirmed up front; every open point
was decided autonomously and is recorded under
[Decisions (made autonomously)](#decisions-made-autonomously))

## Intent

A small command-line todo list, `todo`, built as a worked example of the
superpowers workflow (brainstorm → spec → plan → TDD implementation → review).
The tool has to be real enough to exercise the workflow — persistence, error
paths, a testable seam — and small enough that the whole thing can be read in
one sitting.

## Goals

- Five commands: `add`, `list`, `done`, `remove`, `clear-done`.
- Todos persist in one JSON file; writes are atomic.
- Python 3 standard library only at runtime; pytest for tests.
- Runnable as `python -m todo_cli`.
- Every behaviour in this document is covered by a test.

## Non-goals

- Editing a todo's text or due date, un-completing a todo, priorities, tags,
  search, sorting options, colours, overdue highlighting.
- Concurrent use by several processes (no file locking).
- Schema migration, import/export, sync.
- Publishing to PyPI.

## Anti-goals

- Losing or silently overwriting the user's data. A file the tool cannot
  understand is never rewritten.
- Abstraction beyond what five commands need (no plugin system, no storage
  interface, no class hierarchy).

## Constraints

- Runtime: Python ≥ 3.9, standard library only (`argparse`, `json`, `pathlib`,
  `datetime`, plus `os`/`sys` for the environment, exit codes and streams).
- Tests: pytest.
- Layout: `src/todo_cli/` package, `tests/`, `pyproject.toml`.

## Approaches

**A. One module.** Everything in `src/todo_cli/__main__.py`. Fewest files, but
the logic can only be tested through argument parsing and captured output, and
the file mixes three concerns.

**B. Two modules: `store.py` + `cli.py` (chosen).** `store.py` holds loading,
atomic saving and the five operations as plain functions on plain dicts.
`cli.py` holds argparse, path resolution, output formatting and exit codes.
`__main__.py` is a two-line shim. Each half is testable on its own: the store
with a `tmp_path` file, the CLI by calling `main(argv)` and capturing output.

**C. Layered: dataclass model + repository class + service + CLI.** The
conventional "proper" structure. For five commands over one JSON file it is
mostly ceremony, and it breaks the YAGNI constraint.

**Chosen: B.** It is the smallest structure that still gives a clean seam
between "what happens to the data" and "how the user talks to it". A is
harder to test; C is over-built.

## Design

### Layout

```
pyproject.toml
src/todo_cli/__init__.py     # empty apart from a docstring
src/todo_cli/__main__.py     # from .cli import main; raise SystemExit(main())
src/todo_cli/store.py        # data file + operations
src/todo_cli/cli.py          # argparse, output, exit codes
tests/test_store.py
tests/test_cli.py
```

`pyproject.toml` uses the setuptools backend with the `src` layout, declares
the console script `todo = "todo_cli.cli:main"`, and sets
`[tool.pytest.ini_options] pythonpath = ["src"]` so `pytest` works from a
fresh checkout without installing the package.

### Data file

Path, highest priority first:

1. `--file PATH`
2. environment variable `TODO_FILE` (ignored when empty)
3. `~/.todo.json`

Format (UTF-8, `indent=2`, `ensure_ascii=False`, trailing newline):

```json
{
  "next_id": 3,
  "todos": [
    {"id": 1, "text": "Buy milk", "done": false, "due": "2026-12-10"},
    {"id": 2, "text": "Write report", "done": true, "due": null}
  ]
}
```

- `id`: positive integer, assigned from `next_id`, which then increments. Ids
  are never reused, even after `remove` or `clear-done`.
- `due`: `"YYYY-MM-DD"` or `null`.
- `todos` stays in insertion order, which is also ascending id order.

Loading:

- File does not exist, or exists but is empty or whitespace-only → empty state
  `{"next_id": 1, "todos": []}`. Nothing is written until a command changes
  something.
- File exists but cannot be read, is not valid UTF-8 JSON, or fails any of the
  checks below → `StoreError` with a one-line reason. The file is left
  untouched.
  - top level is an object with an integer `next_id` and a list `todos`
  - every todo is an object with integer `id`, string `text`, boolean `done`,
    and `due` that is a string or `null`
  - `next_id` is positive and greater than every existing `id`
  - every `id` is positive and no two todos share one
  - every string and key in the file can be written back as UTF-8 (a JSON
    escape such as `"\ud800"` cannot), and the JSON parser accepts every value
    (no absurdly long integers, no nesting beyond the recursion limit)

  (`bool` does not count as an integer here. Unknown extra keys are kept as
  they are.)
- The path is a symbolic link (dangling or not), or lies under something that
  is not a directory → `StoreError`. Both `load` and `save` refuse symlinks.
  If the symlink check itself fails (for example the parent directory is not
  accessible), that is a `StoreError` too.

Saving (atomic): write the JSON to a temporary file in the same directory as
the target, then `os.replace()` it over the target. The temporary file is made
with `tempfile.mkstemp` — an unpredictable name (`<name>.XXXXXXXX.tmp`),
created exclusively and owner-only (`0600`) — and is deleted if anything fails
before the replace. The data file therefore always ends up `0600`. The parent
directory is created if missing. Only commands that change state save. If the
data cannot be serialised (a number too large for Python to print), `save`
raises `StoreError` before creating anything, and the CLI reports it as
`cannot write`.

### `store.py` interface

```python
class StoreError(Exception): ...          # unreadable / malformed data file
class TodoNotFound(Exception): ...        # carries the missing id

def load(path: Path) -> dict
def save(path: Path, data: dict) -> None
def add(data: dict, text: str, due: str | None = None) -> dict   # the new todo
def mark_done(data: dict, todo_id: int) -> bool   # False if it was already done
def remove(data: dict, todo_id: int) -> dict      # the removed todo
def clear_done(data: dict) -> int                 # how many were removed
def select(data: dict, which: str) -> list[dict]  # "pending" | "done" | "all"
```

The operations mutate `data` in place and do no I/O; `load`/`save` are the
only functions that touch the filesystem. `mark_done` and `remove` raise
`TodoNotFound` for an unknown id.

### Commands

`--file` is a top-level option and goes before the command:
`todo [--file PATH] <command> ...`. Running `todo` with no command is a usage
error (argparse usage message, exit 2).

| Command | Behaviour | stdout |
|---|---|---|
| `add <text> [--due YYYY-MM-DD]` | Appends a pending todo. `text` is one argument (quote it); every run of whitespace, newlines included, becomes one space and the ends are stripped. | `Added 3: Buy milk` |
| `list [--all \| --done \| --pending]` | Shows matching todos in id order. Default is `--pending`. The three flags are mutually exclusive. | see below |
| `done <id>` | Marks the todo done. Already done → no change, still exit 0. | `Done 3: Buy milk` / `Already done 3: Buy milk` |
| `remove <id>` | Deletes the todo, done or not. | `Removed 3: Buy milk` |
| `clear-done` | Deletes every done todo. | `Cleared 2 done todo(s)` (also with 0) |

`list` output, one line per todo — id right-aligned to width 3, checkbox,
text, optional due date:

```
  1 [ ] Buy milk (due 2026-12-10)
  2 [x] Write report
```

When nothing matches, `list` prints `No todos.` and exits 0.

### Errors and exit codes

| Situation | stderr | Exit |
|---|---|---|
| Success | — | 0 |
| Unknown id for `done` / `remove` | `todo: no todo with id 7` | 1 |
| Data file unreadable or malformed | `todo: cannot read <path>: <reason>` | 1 |
| Data file cannot be written (`OSError`) | `todo: cannot write <path>: <reason>` | 1 |
| Bad usage: unknown command, missing argument, non-integer id, `--due` not a real `YYYY-MM-DD` date, empty/whitespace-only text, text that is not valid UTF-8, two list flags | argparse usage message | 2 |

`--due` and `text` are validated with argparse `type=` callables, so bad
values get argparse's standard message and exit code 2. `--due` must parse
with `datetime.date.fromisoformat` *and* equal the parsed date's
`isoformat()`, so `2026-02-30`, `20261210` and the ISO week date `2026-W50-4`
are all rejected.

`main(argv: list[str] | None = None) -> int` returns the exit code for 0 and 1;
argparse raises `SystemExit(2)` itself for usage errors.

### Testing

- `tests/test_store.py`: operations on in-memory dicts; `load`/`save` against
  `tmp_path` (missing file, round trip, each malformed-file case, non-ASCII text, no
  temporary file left behind — also after a failed replace —, a symlink
  planted at the old fixed temp name is not written through, `0600`
  permissions, symlinked data file refused, parent directory created).
- `tests/test_cli.py`: call `main([...])` with `--file` pointing into
  `tmp_path`, assert on exit code and `capsys` output; path precedence using
  `monkeypatch` for `TODO_FILE` and `HOME`; one `python -m todo_cli`
  subprocess smoke test.
- No test touches the real `~/.todo.json`.

## Decisions (made autonomously)

The product setting was confirmed by the user in advance, with the instruction
to settle everything else without asking. Each call below is mine, not
something the user agreed to line by line.

| # | Decision | Reason |
|---|---|---|
| 1 | Approach B: `store.py` + `cli.py`. | Smallest split that keeps data logic testable without going through argparse. See Approaches. |
| 2 | Todos are plain dicts, not dataclasses. | They go straight to and from JSON; a model class would add conversion code and nothing else. |
| 3 | Ids come from a stored `next_id` and are never reused. | With `max(id)+1`, removing the newest todo and adding another hands out the same id again, so a stale `todo done 3` hits the wrong item. One extra field avoids it. |
| 4 | `list` defaults to pending only. | The everyday question is "what's left?". `--all` and `--done` cover the rest. `--pending` exists only to make the default explicit. |
| 5 | List order is id order; no sorting by due date. | Predictable and free. Sorting options are not in the setting (YAGNI). |
| 6 | No `created_at` / `done_at` timestamps. | No command shows or uses them. They would also force clock injection in tests. |
| 7 | `--due` is stored and displayed only; no overdue marker. | Not in the setting; needs "today" and therefore a clock seam. Easy to add later. |
| 8 | `add` takes the text as one quoted argument. | Matches `add <text>` in the setting and avoids ambiguity with `--due`. |
| 9 | Empty or whitespace-only text is a usage error (exit 2). | An empty todo is never intended. |
| 10 | `done` on an already-done todo succeeds (exit 0) with an "Already done" message. | The end state is what the user asked for; failing would break scripts for no benefit. |
| 11 | `remove` and `clear-done` do not ask for confirmation. | Interactive prompts complicate scripting and tests; the commands are explicit. |
| 12 | Unknown id → exit 1; usage errors → exit 2. | Follows the common convention and argparse's own exit code. |
| 13 | A malformed data file is an error and is never overwritten. | Treating it as empty would destroy the user's data on the next write. |
| 14 | A missing data file is an empty list, and read-only commands do not create it. | First run should just work; `list` should not leave files behind. |
| 15 | Precedence `--file` > `TODO_FILE` > `~/.todo.json`; an empty `TODO_FILE` counts as unset. | Explicit flag beats ambient environment beats default. |
| 16 | `--file` is a top-level option placed before the command. | One definition instead of repeating it on five subparsers. |
| 17 | Temp file is `<name>.tmp` beside the target, replaced with `Path.replace`. | Same directory guarantees the same filesystem, so the rename is atomic. A fixed name is enough because concurrent use is a non-goal. |
| 18 | No `fsync` before the rename. | Guards against crashes mid-write, which is the stated requirement; power-loss durability is out of scope for a demo tool. |
| 19 | JSON written with `ensure_ascii=False`, UTF-8, `indent=2`. | The file stays human-readable, including non-ASCII text. |
| 20 | No `version` field in the file. | Schema migration is a non-goal; add it when a second format exists. |
| 21 | Console script `todo` declared in `pyproject.toml` in addition to `python -m todo_cli`. | One line, and it makes the tool's stated name real after `pip install -e .`. |
| 22 | pytest `pythonpath = ["src"]` instead of requiring an editable install. | Tests run from a fresh checkout with only pytest installed. |
| 23 | Python ≥ 3.9. | Oldest version where everything used here works with `from __future__ import annotations`; nothing needs newer. |
| 24 | The spec is not committed in this phase. | The user asked for no commits in phase 1 (spec + plan), which overrides the usual "commit the spec" step. The restriction was stated for phase 1 only, so the plan keeps its per-task commit steps, but whoever executes it must have the user's go-ahead to commit first. |
| 25 | `load` validates the shape of every todo and that `next_id` is above every id (raised by the builder check). | A hand-edited file with a bad entry should give the documented `cannot read` error, not a traceback, and a low `next_id` would hand out a duplicate id, which decision 3 exists to prevent. |
| 26 | `.process-logs/` is not part of the project and is never staged. | It was in the repo before this work and is not ours; commits name their files explicitly instead of `git add -A`. |
| 27 | A zero-byte or whitespace-only data file counts as an empty list (found while planning). | `touch` and `mktemp` produce such files and they hold nothing that could be lost, so refusing them only gets in the way. |
| 28 | Whitespace runs inside todo text (newlines, tabs, repeated spaces) collapse to one space (added after the final code review, phase 2). | `list` promises one line per todo; a stored newline broke that. Costs a user any deliberate double spaces or tabs. |
| 29 | Text that cannot be encoded as UTF-8 is a usage error, exit 2 (added after the final code review, phase 2). | A stray non-UTF-8 byte on the command line otherwise crashed `save` with a traceback and left a `.tmp` file behind. |
| 30 | The temporary file comes from `tempfile.mkstemp` instead of the fixed `<name>.tmp`, and is removed on failure (Codex review round 1; supersedes decision 17's fixed name). | A fixed name is opened with a plain write, which follows a symlink planted at that name and truncates whatever it points to. |
| 31 | The data file is always owner-only (`0600`) after a save (Codex review round 1). | The replacement used to take umask-default permissions, so a private `0600` file became world-readable on the first change. Always-`0600` is simpler than copying the old mode and is the right default for personal notes. Costs anyone who deliberately shared the file their group/other bits. |
| 32 | A data-file path that is a symbolic link is refused by both `load` and `save`, with a clear error (Codex review round 1; the user chose this over resolving the link). | Reading followed the link while saving replaced it, leaving two diverging copies. Costs dotfile-manager users, who must point `--file`/`TODO_FILE` at the real file. |
| 33 | `load` also rejects ids that are not positive or not unique, a non-positive `next_id`, text that cannot be re-encoded as UTF-8, and values the JSON parser chokes on (Codex review round 1; reverses the phase-2 "leave" on duplicate and non-positive ids). | Duplicate ids made `done`/`remove` act on whichever came first; the others crashed with a traceback instead of the documented `cannot read` error. |
| 34 | A path under a regular file (`somefile/todo.json`) is a `cannot read` error, not an empty list (Codex review round 1; reverses the phase-1 plan's choice). | `list` printed `No todos.` and exited 0 for a path that can never hold a data file. |
| 35 | `--due` must round-trip through `date.isoformat()` (Codex review round 1). | Python 3.11+ parses week dates such as `2026-W50-4`, which are exactly 10 characters and slipped past the length check. |
| 36 | `mark_done` still returns `bool`; `done` looks the todo up a second time (Codex review round 1, declined). | The lookup is over a handful of items; changing the return type would ripple through the store interface and its tests for no user-visible gain. |
| 37 | A failing symlink check (`is_symlink()` raising `OSError`) is a `StoreError` (Codex review round 2). | With an inaccessible parent directory the check added in decision 32 raised `PermissionError` outside the read-error handler and produced a traceback. |
| 38 | A `next_id` that can no longer be written is reported by `save` as `cannot write`, exit 1, file unchanged; there is no upper bound on `next_id` at load (Codex review round 2; the user asked for the simplest fix). | A `next_id` of 4300 nines loads, but the next `add` makes a 4301-digit number that `json.dumps` refuses. Catching that at serialisation covers every such value, whatever the interpreter's digit limit is. A load-time cap would need a second rule to stop the tool writing a file it then refuses to read. Such a file still lists and completes todos; only `add` fails, until `next_id` is edited by hand. |
| 39 | Known limit, not fixed: the data file's name can be at most about 242 bytes on a filesystem with 255-byte names (Codex review round 2). | The random temp name is 13 bytes longer than the file name, where the old `.tmp` suffix was 4. A longer name still reads but fails to save with a clean `cannot write` (name too long). Nobody names a todo file that. |
| 40 | Known limit, not fixed: the final mode is `0600` *minus the process umask* (Codex review round 2). | `mkstemp` asks for `0600` and the umask can strip owner bits; with umask `0777` the file ends up `0000`. That is what the user's umask asks for, and overriding it with `fchmod` would be the surprising behaviour. Decision 31's "always `0600`" holds for any umask that leaves the owner's read/write bits alone. |
| 41 | Known limit, not fixed: the symlink check and the read/replace that follow it are separate steps (Codex review round 2). | Someone who can modify the directory between the two can still redirect a read, or have a late-planted link replaced on save (its target is left intact). Closing the read side needs `O_NOFOLLOW`, which is not portable; anyone with that access to the directory can already replace the file outright. The check exists to stop accidental divergence (decision 32), not as a security boundary. |

## Left to the builder

- Exact argparse help strings and docstrings.
- Private helper names inside `store.py` and `cli.py`.
- How tests are grouped within the two test files.
