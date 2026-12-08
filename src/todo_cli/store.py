from __future__ import annotations

import contextlib
import json
import os
import tempfile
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
    if next_id < 1:
        raise StoreError("next_id is not positive")
    seen = set()
    for todo in todos:
        if not isinstance(todo, dict):
            raise StoreError("a todo is not an object")
        if not _is_int(todo.get("id")):
            raise StoreError("a todo has a missing or non-integer id")
        if todo["id"] < 1:
            raise StoreError("a todo id is not positive")
        if todo["id"] in seen:
            raise StoreError(f"duplicate todo id {todo['id']}")
        seen.add(todo["id"])
        if not isinstance(todo.get("text"), str):
            raise StoreError("a todo has missing or non-string text")
        if not isinstance(todo.get("done"), bool):
            raise StoreError("a todo has a missing or non-boolean done")
        if "due" not in todo or not (todo["due"] is None or isinstance(todo["due"], str)):
            raise StoreError("a todo has a missing or invalid due")
        if todo["id"] >= next_id:
            raise StoreError("next_id is not greater than every todo id")
    return data


def _reject_symlink(path: Path) -> None:
    # load() would follow the link but save() would replace the link itself,
    # leaving two diverging copies; refuse rather than pick one.
    try:
        is_link = path.is_symlink()
    except OSError as exc:  # e.g. the parent directory is not accessible
        raise StoreError(exc.strerror or str(exc)) from exc
    if is_link:
        raise StoreError("is a symbolic link; use the path of the real file")


def load(path: Path) -> dict:
    _reject_symlink(path)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"next_id": 1, "todos": []}
    except OSError as exc:
        raise StoreError(exc.strerror or str(exc)) from exc
    except UnicodeDecodeError as exc:
        raise StoreError("not valid UTF-8") from exc
    if not text.strip():
        return {"next_id": 1, "todos": []}
    try:
        data = json.loads(text)
        # Escapes like "\ud800" decode to strings that cannot be written back.
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except json.JSONDecodeError as exc:
        raise StoreError(f"invalid JSON ({exc.msg})") from exc
    except UnicodeEncodeError as exc:
        raise StoreError("contains text that is not valid UTF-8") from exc
    except ValueError as exc:  # e.g. an integer with too many digits
        raise StoreError("invalid JSON (a value is out of range)") from exc
    except RecursionError as exc:
        raise StoreError("invalid JSON (nested too deeply)") from exc
    return _validate(data)


def save(path: Path, data: dict) -> None:
    _reject_symlink(path)
    try:
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    except ValueError as exc:
        # next_id can grow past Python's int-to-str digit limit; nothing has
        # been written yet, so the existing file is untouched.
        raise StoreError("a number is too large to write") from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    # mkstemp picks an unpredictable name, creates it exclusively (never
    # following a planted symlink) and owner-only (0600).
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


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
