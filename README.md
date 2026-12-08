# todo

A small command-line todo list. Python 3.9+, standard library only.

This repository is also a worked example of the superpowers workflow; see
[docs/superpowers/PROCESS.md](docs/superpowers/PROCESS.md).

## Usage

Run from a checkout:

```
PYTHONPATH=src python3 -m todo_cli <command>
```

or install it (`pip install -e .`) and use the `todo` command.

```
todo add "Buy milk"                    # Added 1: Buy milk
todo add "Write report" --due 2026-12-10
todo list                              # pending todos (default)
todo list --all                        # or --done / --pending
todo done 1                            # Done 1: Buy milk
todo remove 2                          # Removed 2: Write report
todo clear-done                        # Cleared 1 done todo(s)
```

`list` prints one line per todo:

```
  1 [x] Buy milk
  2 [ ] Write report (due 2026-12-10)
```

Text that starts with `-` needs the usual separator: `todo add -- -urgent`.

### Where the data lives

One JSON file, chosen in this order:

1. `--file PATH` (before the command: `todo --file work.json list`)
2. the `TODO_FILE` environment variable
3. `~/.todo.json`

Writes are atomic (temporary file, then rename), and the data file is kept
owner-only (`0600`). A file that cannot be parsed is reported and never
overwritten. The data file must not be a symbolic link — point `--file` or
`TODO_FILE` at the real file instead.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | unknown id, or the data file cannot be read or written |
| 2 | usage error (bad arguments, invalid `--due` date, empty text) |

## Running the tests

pytest is the only test dependency. No install step is needed; `pyproject.toml`
puts `src` on the path.

```
python3 -m pytest
```
