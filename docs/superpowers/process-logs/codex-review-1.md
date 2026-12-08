Reviewed all eight commits from `0d228af` through `4affdc8` (HEAD), including the CLI, storage layer, tests, and documentation. There are substantive issues, chiefly in how the store creates and replaces files. No files were modified.

### High

- **A predictable temporary filename can overwrite an unrelated file.** `save()` opens `<name>.tmp` for writing before replacing the destination. If that temporary path is a symlink in a directory another user can write to, the open follows it and can truncate any file the CLI user can write, even if the rename later fails. Create a unique temporary file exclusively in the destination directory, write through its open descriptor, and clean it up on failure. Replace the stale-temp test with regressions that verify a pre-existing symlink and its target stay intact and that a failed replacement preserves the original store. [src/todo_cli/store.py:64](/workspace/superpowers-demo/src/todo_cli/store.py:64) · [tests/test_store.py:116](/workspace/superpowers-demo/tests/test_store.py:116)

### Medium

- **Saving can make a private todo file readable to other users.** The replacement inherits the temporary file’s permissions. On Unix, a `0600` store can become `0644` under a typical `022` umask. Create the temporary file with owner-only permissions and add a test that an update preserves the privacy of an existing `0600` store. [src/todo_cli/store.py:67](/workspace/superpowers-demo/src/todo_cli/store.py:67)

- **Reads and writes disagree on destination symlinks.** Loading follows the link, but saving replaces the link itself. A successful mutation can therefore leave the original store unchanged and create a divergent copy at the link path. Either resolve the destination consistently for both operations or reject destination symlinks with a clear error. Test both existing and dangling symlinks. [src/todo_cli/store.py:48](/workspace/superpowers-demo/src/todo_cli/store.py:48) · [src/todo_cli/store.py:68](/workspace/superpowers-demo/src/todo_cli/store.py:68)

- **Some JSON inputs bypass the CLI’s clean error handling.** An escaped lone surrogate passes validation but raises `UnicodeEncodeError` when the store is rewritten as UTF-8, including when it appears in a preserved extra field. An oversized integer also raises a plain `ValueError` on the supplied Python 3.13 runtime, which the loader does not catch. Validate that decoded strings and keys are UTF-8 encodable, and translate parser `ValueError` and `RecursionError` into `StoreError`. Add CLI tests for exit code 1, no traceback, and unchanged file contents. [src/todo_cli/store.py:58](/workspace/superpowers-demo/src/todo_cli/store.py:58) · [src/todo_cli/store.py:67](/workspace/superpowers-demo/src/todo_cli/store.py:67)

- **Duplicate IDs make commands ambiguous.** A hand-edited file can contain two todos with the same ID, and `done` or `remove` acts on the first match. Validate that todo IDs are unique and positive and that `next_id` is positive, including for an empty list. Add these cases to the malformed-store tests. [src/todo_cli/store.py:24](/workspace/superpowers-demo/src/todo_cli/store.py:24) · [src/todo_cli/store.py:71](/workspace/superpowers-demo/src/todo_cli/store.py:71) · [tests/test_store.py:133](/workspace/superpowers-demo/tests/test_store.py:133)

### Low

- **`--due` accepts ISO week dates on newer Python versions.** I verified that Python 3.13 accepts `2026-W50-4`, which is ten characters long and passes `date.fromisoformat()`. Require `parsed.isoformat() == value` and add the week-date case to the invalid-date tests. [src/todo_cli/cli.py:41](/workspace/superpowers-demo/src/todo_cli/cli.py:41) · [tests/test_cli.py:71](/workspace/superpowers-demo/tests/test_cli.py:71)

- **A path beneath a regular file is reported as an empty store.** `list` prints `No todos.` and exits 0 because the loader treats `NotADirectoryError` as a missing file. Let it reach the existing read-error handler and update the test that currently expects an empty store. [src/todo_cli/store.py:49](/workspace/superpowers-demo/src/todo_cli/store.py:49) · [tests/test_store.py:171](/workspace/superpowers-demo/tests/test_store.py:171)

- **`done` searches the same list twice.** If changing the store interface is acceptable, have `mark_done()` return the matched todo together with the changed flag so the CLI can use the record it just updated. [src/todo_cli/cli.py:84](/workspace/superpowers-demo/src/todo_cli/cli.py:84)

### Tests and repository privacy

- **Tests:** Ran the requested pytest command with bytecode and cache writes disabled. Default capture failed because the read-only sandbox has no writable temporary directory. With in-memory capture, **9 passed and 62 stopped at fixture setup** for the same reason. The filesystem-dependent tests remain unverified in this run.
- **Secrets and personal data:** A pattern scan found no credential or private-key matches in committed files. Git history contains an author name and GitHub noreply address. The pre-existing, untracked `.process-logs/` also contains identity metadata and local paths. If those logs are meant to remain local, ignore the whole directory. The current rule covers only `*.err`. [.process-logs/codex-review-1.log:919](/workspace/superpowers-demo/.process-logs/codex-review-1.log:919) · [.gitignore:4](/workspace/superpowers-demo/.gitignore:4)