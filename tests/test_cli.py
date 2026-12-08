import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from todo_cli import cli


@pytest.fixture
def path(tmp_path):
    return tmp_path / "todo.json"


@pytest.fixture
def run(path, capsys):
    def _run(*args):
        code = cli.main(["--file", str(path), *args])
        out, err = capsys.readouterr()
        return code, out, err

    return _run


def usage_error(capsys, argv):
    with pytest.raises(SystemExit) as exc:
        cli.main(argv)
    assert exc.value.code == 2
    return capsys.readouterr().err


def test_add_prints_confirmation_and_persists(run, path):
    assert run("add", "Buy milk") == (0, "Added 1: Buy milk\n", "")
    assert run("add", "Write report", "--due", "2026-12-10") == (0, "Added 2: Write report\n", "")
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "next_id": 3,
        "todos": [
            {"id": 1, "text": "Buy milk", "done": False, "due": None},
            {"id": 2, "text": "Write report", "done": False, "due": "2026-12-10"},
        ],
    }


def test_add_strips_whitespace(run):
    assert run("add", "  Buy milk  ")[1] == "Added 1: Buy milk\n"


def test_add_text_starting_with_dash(run):
    assert run("add", "--", "-urgent") == (0, "Added 1: -urgent\n", "")
    assert run("list")[1] == "  1 [ ] -urgent\n"


@pytest.mark.parametrize("text", ["", "   "])
def test_add_rejects_empty_text(path, capsys, text):
    usage_error(capsys, ["--file", str(path), "add", text])
    assert not path.exists()


def test_add_collapses_whitespace_to_one_line(run):
    assert run("add", "  line one\n\tline  two ") == (0, "Added 1: line one line two\n", "")
    assert run("list")[1] == "  1 [ ] line one line two\n"


def test_add_rejects_text_that_is_not_utf8(path, capsys):
    usage_error(capsys, ["--file", str(path), "add", "bad\udcffbyte"])
    assert list(path.parent.iterdir()) == []


@pytest.mark.parametrize(
    "due", ["2026-02-30", "20261210", "tomorrow", "2026-1-5", "2026-W50-4"]
)
def test_add_rejects_bad_due(path, capsys, due):
    usage_error(capsys, ["--file", str(path), "add", "x", "--due", due])
    assert not path.exists()


def test_list_empty(run, path):
    assert run("list") == (0, "No todos.\n", "")
    assert not path.exists()


def test_list_formats_and_defaults_to_pending(run, path):
    path.write_text(
        json.dumps(
            {
                "next_id": 4,
                "todos": [
                    {"id": 1, "text": "Buy milk", "done": False, "due": "2026-12-10"},
                    {"id": 2, "text": "Write report", "done": True, "due": None},
                    {"id": 3, "text": "Call mum", "done": False, "due": None},
                ],
            }
        ),
        encoding="utf-8",
    )
    pending = "  1 [ ] Buy milk (due 2026-12-10)\n  3 [ ] Call mum\n"
    done = "  2 [x] Write report\n"
    assert run("list") == (0, pending, "")
    assert run("list", "--pending") == (0, pending, "")
    assert run("list", "--done") == (0, done, "")
    assert run("list", "--all") == (
        0,
        "  1 [ ] Buy milk (due 2026-12-10)\n  2 [x] Write report\n  3 [ ] Call mum\n",
        "",
    )


def test_list_filter_with_no_match(run):
    run("add", "a")
    assert run("list", "--done") == (0, "No todos.\n", "")


def test_list_flags_are_mutually_exclusive(path, capsys):
    usage_error(capsys, ["--file", str(path), "list", "--all", "--done"])


def test_no_command_is_a_usage_error(capsys):
    usage_error(capsys, [])


def test_file_flag_beats_env(tmp_path, monkeypatch, capsys):
    env_file = tmp_path / "env.json"
    flag_file = tmp_path / "flag.json"
    monkeypatch.setenv("TODO_FILE", str(env_file))
    assert cli.main(["--file", str(flag_file), "add", "x"]) == 0
    assert flag_file.exists() and not env_file.exists()


def test_env_beats_default(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    env_file = tmp_path / "env.json"
    monkeypatch.setenv("TODO_FILE", str(env_file))
    assert cli.main(["add", "x"]) == 0
    assert env_file.exists()
    assert not (tmp_path / "home" / ".todo.json").exists()


@pytest.mark.parametrize("env_value", [None, ""])
def test_default_is_home_dot_todo_json(tmp_path, monkeypatch, env_value):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    if env_value is None:
        monkeypatch.delenv("TODO_FILE", raising=False)
    else:
        monkeypatch.setenv("TODO_FILE", env_value)
    assert cli.main(["add", "x"]) == 0
    assert (tmp_path / ".todo.json").exists()


def test_done_marks_and_is_idempotent(run):
    run("add", "Buy milk")
    assert run("done", "1") == (0, "Done 1: Buy milk\n", "")
    assert run("done", "1") == (0, "Already done 1: Buy milk\n", "")
    assert run("list", "--done")[1] == "  1 [x] Buy milk\n"


def test_remove(run):
    run("add", "a")
    run("add", "b")
    assert run("remove", "1") == (0, "Removed 1: a\n", "")
    assert run("list", "--all")[1] == "  2 [ ] b\n"


def test_clear_done(run):
    for text in ("a", "b", "c"):
        run("add", text)
    run("done", "1")
    run("done", "3")
    assert run("clear-done") == (0, "Cleared 2 done todo(s)\n", "")
    assert run("clear-done") == (0, "Cleared 0 done todo(s)\n", "")
    assert run("list", "--all")[1] == "  2 [ ] b\n"


def test_clear_done_with_nothing_to_clear_does_not_write(run, path):
    assert run("clear-done") == (0, "Cleared 0 done todo(s)\n", "")
    assert not path.exists()
    run("add", "a")
    mtime = path.stat().st_mtime_ns
    content = path.read_bytes()
    assert run("clear-done") == (0, "Cleared 0 done todo(s)\n", "")
    assert path.stat().st_mtime_ns == mtime
    assert path.read_bytes() == content


@pytest.mark.parametrize("command", ["done", "remove"])
@pytest.mark.parametrize("todo_id", ["7", "0"])
def test_unknown_id_exits_1(run, path, command, todo_id):
    run("add", "a")
    before = path.read_text(encoding="utf-8")
    assert run(command, todo_id) == (1, "", f"todo: no todo with id {todo_id}\n")
    assert path.read_text(encoding="utf-8") == before


@pytest.mark.parametrize("command", ["done", "remove"])
def test_non_integer_id_is_a_usage_error(path, capsys, command):
    usage_error(capsys, ["--file", str(path), command, "abc"])


@pytest.mark.parametrize(
    "args", [("list",), ("add", "x"), ("done", "1"), ("remove", "1"), ("clear-done",)]
)
def test_malformed_file_exits_1_and_is_untouched(run, path, args):
    path.write_text("{not json", encoding="utf-8")
    code, out, err = run(*args)
    assert (code, out) == (1, "")
    assert err.startswith(f"todo: cannot read {path}: ")
    assert err.count("\n") == 1
    assert path.read_text(encoding="utf-8") == "{not json"


def test_unreadable_file_exits_1(tmp_path, capsys):
    code = cli.main(["--file", str(tmp_path), "list"])
    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert err.startswith(f"todo: cannot read {tmp_path}: ")


@pytest.mark.parametrize("args", [("list",), ("add", "x")])
def test_path_under_a_regular_file_exits_1(tmp_path, capsys, args):
    blocker = tmp_path / "blocker"
    blocker.write_text("i am a file", encoding="utf-8")
    target = blocker / "todo.json"
    code = cli.main(["--file", str(target), *args])
    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert err.startswith(f"todo: cannot read {target}: ")
    assert blocker.read_text(encoding="utf-8") == "i am a file"


@pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0, reason="needs an unwritable directory"
)
def test_unwritable_directory_exits_1(tmp_path, capsys):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o555)
    target = locked / "todo.json"
    try:
        code = cli.main(["--file", str(target), "add", "x"])
        out, err = capsys.readouterr()
        assert (code, out) == (1, "")
        assert err.startswith(f"todo: cannot write {target}: ")
        assert err.count("\n") == 1
        assert list(locked.iterdir()) == []
    finally:
        locked.chmod(0o755)


@pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0, reason="needs an inaccessible directory"
)
@pytest.mark.parametrize("args", [("list",), ("add", "x")])
def test_inaccessible_directory_exits_1(tmp_path, capsys, args):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o000)
    target = locked / "todo.json"
    try:
        code = cli.main(["--file", str(target), *args])
    finally:
        locked.chmod(0o755)
    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert err.startswith(f"todo: cannot read {target}: ")
    assert err.count("\n") == 1
    assert list(locked.iterdir()) == []


def test_add_when_next_id_cannot_grow_exits_1(run, path, int_digit_limit):
    content = '{"next_id": ' + "9" * int_digit_limit + ', "todos": []}'
    path.write_text(content, encoding="utf-8")
    assert run("list") == (0, "No todos.\n", "")
    code, out, err = run("add", "x")
    assert (code, out) == (1, "")
    assert err.startswith(f"todo: cannot write {path}: ")
    assert err.count("\n") == 1
    assert path.read_text(encoding="utf-8") == content
    assert [p.name for p in path.parent.iterdir()] == ["todo.json"]


@pytest.mark.parametrize("target_exists", [True, False])
@pytest.mark.parametrize("args", [("list",), ("add", "x")])
def test_symlinked_data_file_exits_1(run, path, tmp_path, args, target_exists):
    target = tmp_path / "real.json"
    content = json.dumps({"next_id": 1, "todos": []})
    if target_exists:
        target.write_text(content, encoding="utf-8")
    path.symlink_to(target)
    code, out, err = run(*args)
    assert (code, out) == (1, "")
    assert err.startswith(f"todo: cannot read {path}: ")
    assert "symbolic link" in err
    assert path.is_symlink()
    if target_exists:
        assert target.read_text(encoding="utf-8") == content
    else:
        assert not target.exists()


@pytest.mark.parametrize("args", [("list", "--all"), ("add", "x"), ("done", "1")])
def test_integer_over_the_digit_limit_exits_1_without_traceback(
    run, path, args, int_digit_limit
):
    content = '{"next_id": ' + "9" * (int_digit_limit + 1) + ', "todos": []}'
    path.write_text(content, encoding="utf-8")
    code, out, err = run(*args)
    assert (code, out) == (1, "")
    assert err.startswith(f"todo: cannot read {path}: ")
    assert err.count("\n") == 1
    assert path.read_text(encoding="utf-8") == content
    assert [p.name for p in path.parent.iterdir()] == ["todo.json"]


@pytest.mark.parametrize(
    "content",
    [
        '{"next_id": 2, "todos": [{"id": 1, "text": "bad\\ud800", "done": false, "due": null}]}',
        '{"next_id": 2, "todos": [{"id": 1, "text": "a", "done": false, "due": null, "x": "\\ud800"}]}',
    ],
    ids=["surrogate-text", "surrogate-extra-field"],
)
@pytest.mark.parametrize("args", [("list", "--all"), ("add", "x"), ("done", "1")])
def test_undecodable_json_values_exit_1_without_traceback(run, path, content, args):
    path.write_text(content, encoding="utf-8")
    code, out, err = run(*args)
    assert (code, out) == (1, "")
    assert err.startswith(f"todo: cannot read {path}: ")
    assert err.count("\n") == 1
    assert path.read_text(encoding="utf-8") == content
    assert [p.name for p in path.parent.iterdir()] == ["todo.json"]


def test_python_dash_m_smoke(tmp_path):
    path = tmp_path / "todo.json"
    cmd = [sys.executable, "-m", "todo_cli", "--file", str(path)]
    root = Path(__file__).resolve().parents[1]
    kwargs = dict(
        capture_output=True,
        text=True,
        cwd=root,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    added = subprocess.run(cmd + ["add", "Buy milk"], **kwargs)
    assert (added.returncode, added.stdout) == (0, "Added 1: Buy milk\n")
    listed = subprocess.run(cmd + ["list"], **kwargs)
    assert (listed.returncode, listed.stdout) == (0, "  1 [ ] Buy milk\n")
    missing = subprocess.run(cmd + ["done", "9"], **kwargs)
    assert (missing.returncode, missing.stderr) == (1, "todo: no todo with id 9\n")
