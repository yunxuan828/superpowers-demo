from __future__ import annotations


class StoreError(Exception):
    """A data file problem; the message is the one-line reason only."""


class TodoNotFound(Exception):
    def __init__(self, todo_id: int) -> None:
        super().__init__(todo_id)
        self.todo_id = todo_id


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
