"""Tests for git revision and prompt hash computation."""

from __future__ import annotations

import subprocess
from unittest.mock import patch

from promptdrift.git import GitContext


class TestGitRevision:
    def test_compute_prompt_hash(self, tmp_path):
        ctx = GitContext(root=tmp_path)

        p1 = tmp_path / "prompts" / "a.txt"
        p2 = tmp_path / "prompts" / "b.txt"
        p1.parent.mkdir()
        p1.write_text("hello", encoding="utf-8")
        p2.write_text("world", encoding="utf-8")

        # Hash of [p1, p2]
        hash1 = ctx.compute_prompt_hash([p1, p2])
        assert hash1 is not None

        # Order shouldn't matter
        hash2 = ctx.compute_prompt_hash([p2, p1])
        assert hash1 == hash2

        # Modifying a file changes hash
        p1.write_text("changed", encoding="utf-8")
        hash3 = ctx.compute_prompt_hash([p1, p2])
        assert hash3 != hash1

    def test_compute_prompt_hash_empty_or_missing(self, tmp_path):
        ctx = GitContext(root=tmp_path)

        assert ctx.compute_prompt_hash([]) is None

        missing = tmp_path / "missing.txt"
        assert ctx.compute_prompt_hash([missing]) is None

    @patch("promptdrift.git.GitContext.get_changed_files")
    def test_has_uncommitted_prompt_changes(self, mock_changed, tmp_path):
        ctx = GitContext(root=tmp_path)

        p1 = tmp_path / "prompts" / "a.txt"
        p1.parent.mkdir()
        p1.write_text("hi")

        # No changed files
        mock_changed.return_value = []
        assert not ctx.has_uncommitted_prompt_changes([p1])

        # Changed file matches
        mock_changed.return_value = ["prompts/a.txt"]
        assert ctx.has_uncommitted_prompt_changes([p1])

        # Changed file doesn't match
        mock_changed.return_value = ["other.txt"]
        assert not ctx.has_uncommitted_prompt_changes([p1])


def _init_repo(path):
    subprocess.run(
        ["git", "init", "-b", "main", str(path)], check=True, capture_output=True
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(path),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-m",
            "init",
        ],
        check=True,
        capture_output=True,
    )


class TestUntrackedChangedFiles:
    def test_untracked_prompt_file_is_reported(self, tmp_path):
        _init_repo(tmp_path)
        prompt = tmp_path / "prompts" / "new.txt"
        prompt.parent.mkdir()
        prompt.write_text("hello", encoding="utf-8")

        ctx = GitContext(root=tmp_path)
        assert ctx.get_changed_files() == ["prompts/new.txt"]
        assert ctx.has_uncommitted_prompt_changes([prompt])

    def test_ignored_file_is_not_reported(self, tmp_path):
        _init_repo(tmp_path)
        (tmp_path / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
        (tmp_path / "ignored.txt").write_text("secret", encoding="utf-8")

        ctx = GitContext(root=tmp_path)
        changed = ctx.get_changed_files()
        assert "ignored.txt" not in changed
        assert ".gitignore" in changed
