import json
import os
import stat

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


def test_load_missing_file_is_empty_state(tmp_path):
    path = tmp_path / "todo.json"
    assert store.load(path) == {"next_id": 1, "todos": []}
    assert not path.exists()


@pytest.mark.parametrize("content", ["", "  \n"])
def test_load_empty_file_is_empty_state(tmp_path, content):
    path = tmp_path / "todo.json"
    path.write_text(content, encoding="utf-8")
    assert store.load(path) == {"next_id": 1, "todos": []}


def test_save_then_load_round_trip(tmp_path):
    path = tmp_path / "todo.json"
    data = new()
    store.add(data, "买牛奶", due="2026-12-10")
    store.save(path, data)
    assert store.load(path) == data


def test_save_file_format(tmp_path):
    path = tmp_path / "todo.json"
    data = new()
    store.add(data, "买牛奶")
    store.save(path, data)
    raw = path.read_text(encoding="utf-8")
    assert raw == json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    assert "买牛奶" in raw


def test_save_leaves_no_tmp_file(tmp_path):
    path = tmp_path / "todo.json"
    store.save(path, new())
    assert [p.name for p in tmp_path.iterdir()] == ["todo.json"]


def test_save_does_not_write_through_a_symlink_at_a_guessable_tmp_name(tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("precious", encoding="utf-8")
    planted = tmp_path / "todo.json.tmp"
    planted.symlink_to(victim)
    path = tmp_path / "todo.json"
    store.save(path, new())
    assert victim.read_text(encoding="utf-8") == "precious"
    assert planted.is_symlink()
    assert store.load(path) == new()


def test_save_failed_replace_keeps_original_and_leaves_no_tmp(tmp_path, monkeypatch):
    path = tmp_path / "todo.json"
    store.save(path, new())
    original = path.read_bytes()
    changed = new()
    store.add(changed, "a")

    def refuse(src, dst):
        raise OSError("replace refused")

    monkeypatch.setattr(store.os, "replace", refuse)
    with pytest.raises(OSError):
        store.save(path, changed)
    assert path.read_bytes() == original
    assert [p.name for p in tmp_path.iterdir()] == ["todo.json"]


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits")
def test_save_keeps_the_data_file_owner_only(tmp_path):
    old_umask = os.umask(0o022)
    try:
        path = tmp_path / "todo.json"
        store.save(path, new())
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        data = store.load(path)
        store.add(data, "a")
        store.save(path, data)
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    finally:
        os.umask(old_umask)


@pytest.fixture(params=["existing", "dangling"])
def link(request, tmp_path):
    """A symlink where the data file should be; returns (link, target)."""
    target = tmp_path / "real.json"
    if request.param == "existing":
        target.write_text(json.dumps({"next_id": 1, "todos": []}), encoding="utf-8")
    link = tmp_path / "todo.json"
    link.symlink_to(target)
    return link, target


def test_load_rejects_a_symlinked_data_file(link):
    path, _ = link
    with pytest.raises(store.StoreError, match="symbolic link"):
        store.load(path)


def test_save_rejects_a_symlinked_data_file(link):
    path, target = link
    before = target.read_bytes() if target.exists() else None
    data = new()
    store.add(data, "a")
    with pytest.raises(store.StoreError, match="symbolic link"):
        store.save(path, data)
    assert path.is_symlink()
    assert (target.read_bytes() if target.exists() else None) == before
    assert sorted(p.name for p in path.parent.iterdir()) == sorted(
        ["todo.json"] + (["real.json"] if before is not None else [])
    )


def test_save_creates_parent_directory(tmp_path):
    path = tmp_path / "a" / "b" / "todo.json"
    store.save(path, new())
    assert path.is_file()


TODO = {"id": 1, "text": "a", "done": False, "due": None}


@pytest.mark.parametrize(
    "content",
    [
        "{not json",
        "[]",
        json.dumps({"todos": []}),
        json.dumps({"next_id": "2", "todos": []}),
        json.dumps({"next_id": True, "todos": []}),
        json.dumps({"next_id": 2, "todos": {}}),
        json.dumps({"next_id": 2, "todos": ["x"]}),
        json.dumps({"next_id": 2, "todos": [{"id": 1, "text": "a", "done": False}]}),
        json.dumps({"next_id": 2, "todos": [dict(TODO, id="1")]}),
        json.dumps({"next_id": 2, "todos": [dict(TODO, text=5)]}),
        json.dumps({"next_id": 2, "todos": [dict(TODO, done="no")]}),
        json.dumps({"next_id": 2, "todos": [dict(TODO, due=20261210)]}),
        json.dumps({"next_id": 1, "todos": [TODO]}),
        json.dumps({"next_id": 3, "todos": [TODO, dict(TODO, text="b")]}),  # duplicate id
        json.dumps({"next_id": 2, "todos": [dict(TODO, id=0)]}),
        json.dumps({"next_id": 2, "todos": [dict(TODO, id=-1)]}),
        json.dumps({"next_id": 0, "todos": []}),
        json.dumps({"next_id": -5, "todos": []}),
        # json.dumps escapes a lone surrogate as \udXXX, which json.loads accepts
        json.dumps({"next_id": 2, "todos": [dict(TODO, text="bad\ud800")]}),
        json.dumps({"next_id": 2, "todos": [dict(TODO, note="bad\ud800")]}),
        json.dumps({"next_id": 2, "todos": [{**TODO, "bad\ud800": 1}]}),
        '{"next_id": 1, "todos": [], "x": ' + "[" * 100000 + "]" * 100000 + "}",
    ],
    ids=lambda content: content[:60],
)
def test_load_malformed_file_raises_and_leaves_it_alone(tmp_path, content):
    path = tmp_path / "todo.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(store.StoreError):
        store.load(path)
    assert path.read_text(encoding="utf-8") == content


def test_load_invalid_utf8_raises_store_error(tmp_path):
    path = tmp_path / "todo.json"
    path.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(store.StoreError):
        store.load(path)


def test_load_directory_raises_store_error(tmp_path):
    with pytest.raises(store.StoreError):
        store.load(tmp_path)


def test_load_path_under_a_regular_file_raises_store_error(tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(store.StoreError):
        store.load(blocker / "todo.json")


@pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0, reason="needs an inaccessible directory"
)
def test_load_in_an_inaccessible_directory_raises_store_error(tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o000)
    try:
        with pytest.raises(store.StoreError):
            store.load(locked / "todo.json")
    finally:
        locked.chmod(0o755)


def test_load_rejects_an_integer_over_the_digit_limit(tmp_path, int_digit_limit):
    content = '{"next_id": ' + "9" * (int_digit_limit + 1) + ', "todos": []}'
    path = tmp_path / "todo.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(store.StoreError):
        store.load(path)
    assert path.read_text(encoding="utf-8") == content


def test_save_reports_an_unwritable_number_as_store_error(tmp_path, int_digit_limit):
    # The largest next_id the limit lets json.loads read; adding one todo
    # pushes it one digit over, which json.dumps cannot write.
    content = '{"next_id": ' + "9" * int_digit_limit + ', "todos": []}'
    path = tmp_path / "todo.json"
    path.write_text(content, encoding="utf-8")
    data = store.load(path)
    store.add(data, "a")
    with pytest.raises(store.StoreError):
        store.save(path, data)
    assert path.read_text(encoding="utf-8") == content
    assert [p.name for p in tmp_path.iterdir()] == ["todo.json"]


def test_load_keeps_unknown_keys(tmp_path):
    path = tmp_path / "todo.json"
    data = {"next_id": 2, "todos": [dict(TODO, note="x")]}
    path.write_text(json.dumps(data), encoding="utf-8")
    assert store.load(path) == data
