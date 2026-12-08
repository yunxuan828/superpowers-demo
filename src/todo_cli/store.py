from __future__ import annotations

import json
from pathlib import Path


class StoreError(Exception):
    """A data file problem; the message is the one-line reason only."""


class TodoNotFound(Exception):
    def __init__(self, todo_id: int) -> None:
        super().__init__(todo_id)
        self.todo_id = todo_id


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate(data: object) -> dict:
    if not isinstance(data, dict):
        raise StoreError("top level is not an object")
    next_id = data.get("next_id")
    if not _is_int(next_id):
        raise StoreError("next_id is missing or not an integer")
    todos = data.get("todos")
    if not isinstance(todos, list):
        raise StoreError("todos is missing or not a list")
    for todo in todos:
        if not isinstance(todo, dict):
            raise StoreError("a todo is not an object")
        if not _is_int(todo.get("id")):
            raise StoreError("a todo has a missing or non-integer id")
        if not isinstance(todo.get("text"), str):
            raise StoreError("a todo has missing or non-string text")
        if not isinstance(todo.get("done"), bool):
            raise StoreError("a todo has a missing or non-boolean done")
        if "due" not in todo or not (todo["due"] is None or isinstance(todo["due"], str)):
            raise StoreError("a todo has a missing or invalid due")
        if todo["id"] >= next_id:
            raise StoreError("next_id is not greater than every todo id")
    return data


def load(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        return {"next_id": 1, "todos": []}
    except OSError as exc:
        raise StoreError(exc.strerror or str(exc)) from exc
    except UnicodeDecodeError as exc:
        raise StoreError("not valid UTF-8") from exc
    if not text.strip():
        return {"next_id": 1, "todos": []}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise StoreError(f"invalid JSON ({exc.msg})") from exc
    return _validate(data)


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _find(data: dict, todo_id: int) -> dict:
    for todo in data["todos"]:
        if todo["id"] == todo_id:
            return todo
    raise TodoNotFound(todo_id)


def add(data: dict, text: str, due: str | None = None) -> dict:
    todo = {"id": data["next_id"], "text": text, "done": False, "due": due}
    data["todos"].append(todo)
    data["next_id"] += 1
    return todo


def mark_done(data: dict, todo_id: int) -> bool:
    todo = _find(data, todo_id)
    if todo["done"]:
        return False
    todo["done"] = True
    return True


def remove(data: dict, todo_id: int) -> dict:
    todo = _find(data, todo_id)
    data["todos"].remove(todo)
    return todo


def clear_done(data: dict) -> int:
    before = len(data["todos"])
    data["todos"] = [t for t in data["todos"] if not t["done"]]
    return before - len(data["todos"])


def select(data: dict, which: str) -> list[dict]:
    if which == "pending":
        return [t for t in data["todos"] if not t["done"]]
    if which == "done":
        return [t for t in data["todos"] if t["done"]]
    return list(data["todos"])
