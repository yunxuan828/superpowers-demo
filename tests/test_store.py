import pytest

from todo_cli import store


def new():
    return {"next_id": 1, "todos": []}


def test_add_assigns_incrementing_ids():
    data = new()
    a = store.add(data, "Buy milk")
    b = store.add(data, "Write report", due="2026-12-10")
    assert a == {"id": 1, "text": "Buy milk", "done": False, "due": None}
    assert b == {"id": 2, "text": "Write report", "done": False, "due": "2026-12-10"}
    assert data == {"next_id": 3, "todos": [a, b]}


def test_ids_are_not_reused_after_remove():
    data = new()
    store.add(data, "a")
    store.add(data, "b")
    store.remove(data, 2)
    assert store.add(data, "c")["id"] == 3


def test_mark_done_reports_whether_it_changed():
    data = new()
    store.add(data, "a")
    assert store.mark_done(data, 1) is True
    assert data["todos"][0]["done"] is True
    assert store.mark_done(data, 1) is False


def test_mark_done_unknown_id():
    with pytest.raises(store.TodoNotFound) as exc:
        store.mark_done(new(), 7)
    assert exc.value.todo_id == 7


def test_remove_returns_the_todo():
    data = new()
    store.add(data, "a")
    store.add(data, "b")
    assert store.remove(data, 1)["text"] == "a"
    assert [t["id"] for t in data["todos"]] == [2]


def test_remove_unknown_id():
    with pytest.raises(store.TodoNotFound) as exc:
        store.remove(new(), 7)
    assert exc.value.todo_id == 7


def test_clear_done_removes_only_done():
    data = new()
    for text in ("a", "b", "c"):
        store.add(data, text)
    store.mark_done(data, 1)
    store.mark_done(data, 3)
    assert store.clear_done(data) == 2
    assert [t["id"] for t in data["todos"]] == [2]
    assert data["next_id"] == 4
    assert store.clear_done(data) == 0


def test_select():
    data = new()
    store.add(data, "a")
    store.add(data, "b")
    store.mark_done(data, 2)
    assert [t["id"] for t in store.select(data, "pending")] == [1]
    assert [t["id"] for t in store.select(data, "done")] == [2]
    assert [t["id"] for t in store.select(data, "all")] == [1, 2]
