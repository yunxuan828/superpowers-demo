from __future__ import annotations

import argparse
import datetime
import os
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
    value = value.strip()
    if not value:
        raise argparse.ArgumentTypeError("text must not be empty")
    return value


def _due(value: str) -> str:
    try:
        if len(value) != 10:
            raise ValueError(value)
        datetime.date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid date {value!r}, expected YYYY-MM-DD") from None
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

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    path = resolve_path(args.file, os.environ)
    data = store.load(path)

    if args.command == "add":
        todo = store.add(data, args.text, args.due)
        store.save(path, data)
        print(f"Added {todo['id']}: {todo['text']}")
    elif args.command == "list":
        todos = store.select(data, args.which)
        if todos:
            for todo in todos:
                print(format_todo(todo))
        else:
            print("No todos.")
    return 0
