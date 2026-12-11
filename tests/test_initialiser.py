#!/usr/bin/env python3

# Copyright 2019 The Kapitan Authors
# SPDX-FileCopyrightText: 2020 The Kapitan Authors <kapitan-admins@googlegroups.com>
#
# SPDX-License-Identifier: Apache-2.0

"initialiser module tests"

from pathlib import Path
from unittest.mock import patch

import pytest
from git import Repo

from kapitan.errors import KapitanError
from kapitan.initialiser import initialise_skeleton


@pytest.mark.usefixtures("local_http_server", "seeded_git_repo")
class TestInitialiser:
    def test_initialise_skeleton_success(self, temp_dir):
        """
        Verify that initialise_skeleton succeeds when target directory is empty
        """
        template_path = Path(self.seeded_git_repo)

        target_dir = Path(temp_dir) / "skeleton"
        target_dir.mkdir()

        initialise_skeleton(
            self._create_args(str(target_dir), template_git_url=str(template_path))
        )

        rendered_file = target_dir / "README.md"
        assert rendered_file.is_file()

    @patch("kapitan.initialiser.run_copy")
    def test_initialise_skeleton_non_empty_dir(self, mocked_run_copy, temp_dir):
        """
        Verify that initialise_skeleton logs an error when target directory is not empty
        """
        dummy_file = Path(temp_dir) / "dummy.txt"
        dummy_file.write_text("This is a dummy file", encoding="utf-8")

        with pytest.raises(KapitanError):
            initialise_skeleton(
                self._create_args(
                    temp_dir,
                    template_git_url=self.httpserver.url_for("/kapitan-template.git"),
                )
            )

        mocked_run_copy.assert_not_called()

    def test_initialise_skeleton_rejects_dotfile_only_directory(self, temp_dir):
        target_dir = Path(temp_dir)
        dotfile = target_dir / ".gitignore"
        dotfile.write_text("local.yml\n", encoding="utf-8")

        with pytest.raises(KapitanError, match="is not empty"):
            initialise_skeleton(
                self._create_args(
                    str(target_dir), template_git_url=str(self.seeded_git_repo)
                )
            )

        assert list(target_dir.iterdir()) == [dotfile]
        assert dotfile.read_text(encoding="utf-8") == "local.yml\n"

    def test_initialise_skeleton_preserves_existing_copier_answers(self, tmp_path):
        template = tmp_path / "template"
        template.mkdir()
        (template / "copier.yml").write_text("{}\n", encoding="utf-8")
        (template / "{{_copier_conf.answers_file}}.jinja").write_text(
            "owner: new-template\n", encoding="utf-8"
        )
        target_dir = tmp_path / "target"
        target_dir.mkdir()
        answers = target_dir / ".copier-answers.yml"
        answers.write_text("owner: keep-existing\n", encoding="utf-8")

        with pytest.raises(KapitanError, match="is not empty"):
            initialise_skeleton(
                self._create_args(str(target_dir), template_git_url=str(template))
            )

        assert answers.read_text(encoding="utf-8") == "owner: keep-existing\n"

    def test_initialise_skeleton_allows_git_only_directory(self, temp_dir):
        target_dir = Path(temp_dir)
        with Repo.init(target_dir) as repo:
            original_head = repo.head.ref.path

        initialise_skeleton(
            self._create_args(
                str(target_dir), template_git_url=str(self.seeded_git_repo)
            )
        )

        assert (target_dir / "README.md").is_file()
        with Repo(target_dir) as repo:
            assert repo.head.ref.path == original_head

    def _create_args(self, target_dir, template_git_url):
        """Helper function to create Namespace object for testing"""
        return type(
            "args",
            (object,),
            {
                "template_git_url": template_git_url,
                "checkout_ref": "master",
                "directory": target_dir,
            },
        )
