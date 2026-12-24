# Copyright 2026 The Kapitan Authors
# SPDX-FileCopyrightText: 2026 The Kapitan Authors <kapitan-admins@googlegroups.com>
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for the vault test server helper itself."""

import os
import unittest
from unittest.mock import patch

from tests import vault_server


class VaultServerAddressTest(unittest.TestCase):
    """Which address the test helper connects to."""

    def test_uses_the_test_specific_address(self):
        with patch.object(vault_server.VaultServer, "setup_vault", lambda self: None):
            with patch.dict(
                os.environ,
                {"KAPITAN_TEST_VAULT_ADDR": "http://127.0.0.1:18200"},
                clear=False,
            ):
                server = vault_server.VaultServer()

        self.assertEqual(server.vault_url, "http://127.0.0.1:18200")
        self.assertEqual(server.parameters["addr"], "http://127.0.0.1:18200")

    def test_ignores_vault_addr(self):
        """VAULT_ADDR belongs to the real vault client, the tests do not touch it."""
        environment = {"VAULT_ADDR": "http://192.0.2.1:8200"}
        with patch.object(vault_server.VaultServer, "setup_vault", lambda self: None):
            with patch.dict(os.environ, environment, clear=False):
                os.environ.pop("KAPITAN_TEST_VAULT_ADDR", None)
                with patch.object(vault_server, "docker", None):
                    with self.assertRaises(vault_server.VaultServerError):
                        vault_server.VaultServer()


class VaultServerTimeoutTest(unittest.TestCase):
    """setup_vault gives up instead of polling forever."""

    def test_setup_vault_times_out(self):
        server = vault_server.VaultServer.__new__(vault_server.VaultServer)
        server.vault_url = "http://192.0.2.1:8200"
        server.root_token = None
        server.dev_root_token = "root"

        with patch.object(vault_server, "sleep", lambda _seconds: None):
            with self.assertRaises(vault_server.VaultServerError):
                server.setup_vault(timeout=0)
