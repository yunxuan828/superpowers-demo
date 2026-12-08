from __future__ import annotations

import argparse
import datetime
import os
import sys
from pathlib import Path
from typing import Mapping

from todo_cli import store


def resolve_path(file_arg: str | None, environ: Mapping[str, str]) -> Path:
    if file_arg is not None:
        return Path(file_arg)
    env_value = environ.get("TODO_FILE")
    if env_value:
        return Path(env_value)
    return Path.home() / ".todo.json"


def format_todo(todo: dict) -> str:
    mark = "x" if todo["done"] else " "
    line = f"{todo['id']:>3} [{mark}] {todo['text']}"
    if todo["due"] is not None:
        line += f" (due {todo['due']})"
    return line


def _text(value: str) -> str:
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise argparse.ArgumentTypeError("text must be valid UTF-8") from None
    value = " ".join(value.split())
    if not value:
        raise argparse.ArgumentTypeError("text must not be empty")
    return value


def _due(value: str) -> str:
    # Newer Pythons also parse "20261210" and week dates like "2026-W50-4";
    # only the canonical form round-trips.
    try:
        canonical = datetime.date.fromisoformat(value).isoformat()
    except ValueError:
        canonical = None
    if canonical != value:
        raise argparse.ArgumentTypeError(f"invalid date {value!r}, expected YYYY-MM-DD")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="todo")
    parser.add_argument("--file", metavar="PATH", help="data file to use")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="add a todo")
    add.add_argument("text", type=_text)
    add.add_argument("--due", type=_due, metavar="YYYY-MM-DD")

    lst = sub.add_parser("list", help="list todos")
    group = lst.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_const", const="all", dest="which")
    group.add_argument("--done", action="store_const", const="done", dest="which")
    group.add_argument("--pending", action="store_const", const="pending", dest="which")
    lst.set_defaults(which="pending")

    for name, help_text in (("done", "mark a todo done"), ("remove", "remove a todo")):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("id", type=int)

    sub.add_parser("clear-done", help="remove all done todos")

    return parser


def _dispatch(args: argparse.Namespace, data: dict) -> tuple[list[str], bool]:
    """Run the command on `data`; return (output lines, whether data changed)."""
    if args.command == "add":
        todo = store.add(data, args.text, args.due)
        return [f"Added {todo['id']}: {todo['text']}"], True
    if args.command == "list":
        todos = store.select(data, args.which)
        return [format_todo(t) for t in todos] or ["No todos."], False
    if args.command == "done":
        changed = store.mark_done(data, args.id)  # raises TodoNotFound if absent
        todo = next(t for t in data["todos"] if t["id"] == args.id)
        label = "Done" if changed else "Already done"
        return [f"{label} {todo['id']}: {todo['text']}"], changed
    if args.command == "remove":
        todo = store.remove(data, args.id)
        return [f"Removed {todo['id']}: {todo['text']}"], True
    count = store.clear_done(data)
    return [f"Cleared {count} done todo(s)"], count > 0


def _fail(message: str) -> int:
    print(f"todo: {message}", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    path = resolve_path(args.file, os.environ)

    try:
        data = store.load(path)
    except store.StoreError as exc:
        return _fail(f"cannot read {path}: {exc}")

    try:
        lines, changed = _dispatch(args, data)
    except store.TodoNotFound as exc:
        return _fail(f"no todo with id {exc.todo_id}")

    if changed:
        try:
            store.save(path, data)
        except store.StoreError as exc:
            return _fail(f"cannot write {path}: {exc}")
        except OSError as exc:
            return _fail(f"cannot write {path}: {exc.strerror or exc}")

    for line in lines:
        print(line)
    return 0
