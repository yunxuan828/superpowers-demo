import json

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


@pytest.mark.parametrize("due", ["2026-02-30", "20261210", "tomorrow", "2026-1-5"])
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
