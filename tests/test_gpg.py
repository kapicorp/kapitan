#!/usr/bin/env python3

# Copyright 2019 The Kapitan Authors
# SPDX-FileCopyrightText: 2020 The Kapitan Authors <kapitan-admins@googlegroups.com>
#
# SPDX-License-Identifier: Apache-2.0

"gpg secrets tests"

import base64
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization

from kapitan import cached
from kapitan.refs.base import RefController, RefParams, Revealer
from kapitan.refs.secrets.gpg import (
    GPG_KWARGS,
    GPG_TARGET_FINGERPRINTS,
    GPGSecret,
    gpg_obj,
)


REFS_HOME = tempfile.mkdtemp()
REF_CONTROLLER = RefController(REFS_HOME)
REVEALER = Revealer(REF_CONTROLLER)
REF_CONTROLLER_EMBEDDED = RefController(REFS_HOME, embed_refs=True)
REVEALER_EMBEDDED = Revealer(REF_CONTROLLER_EMBEDDED)


def test_gpg_module_import_preserves_shared_state():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import os
from kapitan import cached
from kapitan.refs.secrets.gpg import GPG_KWARGS, GPG_TARGET_FINGERPRINTS

os.environ["GNUPGHOME"] = "original"
cached.gpg_obj = sentinel = object()
GPG_KWARGS["sentinel"] = "original"
GPG_TARGET_FINGERPRINTS["sentinel"] = "original"
import tests.test_gpg
assert os.environ["GNUPGHOME"] == "original"
assert cached.gpg_obj is sentinel
assert GPG_KWARGS == {"sentinel": "original"}
assert GPG_TARGET_FINGERPRINTS == {"sentinel": "original"}
""",
        ],
        check=True,
    )


class GPGSecretsTest(unittest.TestCase):
    "Test GPG secrets"

    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        gnupg_home = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.dict(os.environ, {"GNUPGHOME": gnupg_home}))
        stack.enter_context(patch.object(cached, "gpg_obj", None))
        stack.enter_context(
            patch.dict(GPG_KWARGS, {"passphrase": "testphrase"}, clear=True)
        )
        stack.enter_context(patch.dict(GPG_TARGET_FINGERPRINTS, {}, clear=True))

        gpg = gpg_obj(gnupghome=gnupg_home)
        keys = []
        for _ in range(2):
            key = gpg.gen_key(
                gpg.gen_key_input(
                    key_type="RSA", key_length=2048, passphrase="testphrase"
                )
            )
            if not key.fingerprint:
                raise RuntimeError(
                    f"GPG test key generation failed: {key.status}\n{key.stderr}"
                )
            keys.append(key)
        cls.key, cls.key2 = keys
        GPG_TARGET_FINGERPRINTS["KEY"] = cls.key.fingerprint

    def test_gpg_after_cache_reset(self):
        cached.reset_cache()
        secret = GPGSecret(
            "super secret value", [{"fingerprint": self.key.fingerprint}]
        )
        self.assertEqual(secret.reveal(), "super secret value")

    def test_gpg_write_reveal(self):
        "write secret, confirm secret file exists, reveal and compare content"
        tag = "?{gpg:secret/sauce}"
        REF_CONTROLLER[tag] = GPGSecret(
            "super secret value", [{"fingerprint": self.key.fingerprint}]
        )
        self.assertTrue(os.path.isfile(os.path.join(REFS_HOME, "secret/sauce")))

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write("I am a file with a ?{gpg:secret/sauce}")
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)
        self.assertEqual("I am a file with a super secret value", revealed)

    def test_gpg_write_embedded_reveal(self):
        "write and compile embedded secret, confirm secret file exists, reveal and compare content"
        tag = "?{gpg:secret/sauce}"
        REF_CONTROLLER_EMBEDDED[tag] = GPGSecret(
            "super secret value", [{"fingerprint": self.key.fingerprint}]
        )
        self.assertTrue(os.path.isfile(os.path.join(REFS_HOME, "secret/sauce")))
        ref_obj = REF_CONTROLLER_EMBEDDED[tag]

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write(f"I am a file with a {ref_obj.compile()}")
        revealed = REVEALER_EMBEDDED.reveal_raw_file(file_with_secret_tags)
        self.assertEqual("I am a file with a super secret value", revealed)

    def test_gpg_base64_write_reveal(self):
        """
        write secret for base64 encoded content, confirm secret file exists,
        reveal and compare content
        """
        tag = "?{gpg:secret/sauce2}"
        REF_CONTROLLER[tag] = GPGSecret(
            "super secret value",
            [{"fingerprint": self.key.fingerprint}],
            encode_base64=True,
        )
        self.assertTrue(os.path.isfile(os.path.join(REFS_HOME, "secret/sauce2")))

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write("I am a file with a ?{gpg:secret/sauce2}")
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)
        self.assertEqual("I am a file with a c3VwZXIgc2VjcmV0IHZhbHVl", revealed)

    def test_gpg_base64_write_embedded_reveal(self):
        """
        write and compile embedded secret for base64 encoded content, confirm secret file exists,
        reveal and compare content
        """
        tag = "?{gpg:secret/sauce2}"
        REF_CONTROLLER_EMBEDDED[tag] = GPGSecret(
            "super secret value",
            [{"fingerprint": self.key.fingerprint}],
            encode_base64=True,
        )
        self.assertTrue(os.path.isfile(os.path.join(REFS_HOME, "secret/sauce2")))
        ref_obj = REF_CONTROLLER_EMBEDDED[tag]

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write(f"I am a file with a {ref_obj.compile()}")
        revealed = REVEALER_EMBEDDED.reveal_raw_file(file_with_secret_tags)
        self.assertEqual("I am a file with a c3VwZXIgc2VjcmV0IHZhbHVl", revealed)

    def test_gpg_function_ed25519(self):
        "write ed25519 (private and public), confirm secret file exists, reveal and check"

        tag = "?{gpg:secret/ed25519||ed25519}"
        REF_CONTROLLER[tag] = RefParams()
        self.assertTrue(os.path.isfile(os.path.join(REFS_HOME, "secret/ed25519")))

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write("?{gpg:secret/ed25519}")
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)
        try:
            serialization.load_pem_private_key(
                revealed.encode(), password=None, backend=default_backend()
            )
        except ValueError as e:
            raise AssertionError("Failed to decode ed25519 private key") from e

        REVEALER._reveal_tag_without_subvar.cache_clear()
        tag = "?{gpg:secret/ed25519||ed25519}"
        REF_CONTROLLER[tag] = RefParams()
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)

        try:
            private_key = serialization.load_pem_private_key(
                revealed.encode(), password=None, backend=default_backend()
            )
        except ValueError as e:
            raise AssertionError("Failed to decode ed25519 private key") from e

        # Test 'publickey' with previous private key as the parameter
        tag_ed25519public = (
            "?{gpg:secret/ed25519public||reveal:secret/ed25519|publickey}"
        )
        REF_CONTROLLER[tag_ed25519public] = RefParams()
        self.assertTrue(os.path.isfile(os.path.join(REFS_HOME, "secret/ed25519")))

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write("?{gpg:secret/ed25519public}")
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)
        self.assertEqual(revealed.splitlines()[0], "-----BEGIN PUBLIC KEY-----")

    def test_gpg_function_rsa(self):
        "write rsa (private and public), confirm secret file exists, reveal and check"

        tag = "?{gpg:secret/rsa||rsa}"
        REF_CONTROLLER[tag] = RefParams()
        self.assertTrue(os.path.isfile(os.path.join(REFS_HOME, "secret/rsa")))

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write("?{gpg:secret/rsa}")
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)
        try:
            serialization.load_pem_private_key(
                revealed.encode(), password=None, backend=default_backend()
            )
        except ValueError as e:
            raise AssertionError("Failed to decode RSA private key") from e

        REVEALER._reveal_tag_without_subvar.cache_clear()
        # Test with parameter key_size=2048
        tag = "?{gpg:secret/rsa||rsa:2048}"
        REF_CONTROLLER[tag] = RefParams()
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)

        try:
            private_key = serialization.load_pem_private_key(
                revealed.encode(), password=None, backend=default_backend()
            )
        except ValueError as e:
            raise AssertionError("Failed to decode RSA private key") from e

        self.assertEqual(private_key.key_size, 2048)

        # Test rsapublic with previous private key as the parameter
        tag_rsapublic = "?{gpg:secret/rsapublic||reveal:secret/rsa|rsapublic}"
        REF_CONTROLLER[tag_rsapublic] = RefParams()
        self.assertTrue(os.path.isfile(os.path.join(REFS_HOME, "secret/rsa")))

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write("?{gpg:secret/rsapublic}")
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)
        self.assertEqual(revealed.splitlines()[0], "-----BEGIN PUBLIC KEY-----")

    def test_gpg_write_signing_key(self):
        "signing_key selects the signer, default is gpg's default key"
        recipients = [{"fingerprint": self.key.fingerprint}]
        for signing_key, signer in (
            (None, self.key.fingerprint),
            (self.key2.fingerprint, self.key2.fingerprint),
        ):
            secret = GPGSecret(
                "super secret value", recipients, signing_key=signing_key
            )
            dec = gpg_obj().decrypt(base64.b64decode(secret.data), **GPG_KWARGS)
            self.assertEqual(dec.data, b"super secret value")
            self.assertEqual(dec.pubkey_fingerprint, signer)

    def test_gpg_update_recipients_signing_key(self):
        "update_recipients re-signs with signing_key"
        secret = GPGSecret(
            "super secret value", [{"fingerprint": self.key.fingerprint}]
        )
        secret.update_recipients(
            [
                {"fingerprint": self.key.fingerprint},
                {"fingerprint": self.key2.fingerprint},
            ],
            signing_key=self.key2.fingerprint,
        )
        dec = gpg_obj().decrypt(base64.b64decode(secret.data), **GPG_KWARGS)
        self.assertEqual(dec.pubkey_fingerprint, self.key2.fingerprint)

    def test_gpg_update_recipients(self):
        """
        update existing base64'd secret with another recipient, confirm content is the same
        """
        tag = "?{gpg:secret/sauce_with_fingerprints}"
        secret = GPGSecret(
            "super secret value",
            [{"fingerprint": self.key.fingerprint}],
            encode_base64=True,
        )
        REF_CONTROLLER[tag] = secret
        ref = REF_CONTROLLER[tag]
        self.assertTrue(
            os.path.isfile(os.path.join(REFS_HOME, "secret/sauce_with_fingerprints"))
        )
        self.assertTrue(len(ref.recipients), 1)

        file_with_secret_tags = tempfile.mktemp()
        with open(file_with_secret_tags, "w") as fp:
            fp.write("I am a file with a ?{gpg:secret/sauce_with_fingerprints}")

        new_recipients = [
            {"fingerprint": self.key.fingerprint},
            {"fingerprint": self.key2.fingerprint},
        ]
        ref.update_recipients(new_recipients)
        ref = REF_CONTROLLER[tag]

        self.assertTrue(len(ref.recipients), 2)
        revealed = REVEALER.reveal_raw_file(file_with_secret_tags)
        self.assertEqual("I am a file with a c3VwZXIgc2VjcmV0IHZhbHVl", revealed)

    def test_gpg_write_ref_path_reveal(self):
        """
        write secret content, confirm secret file exists,
        reveal from ref file path and compare content
        """
        tag = "?{gpg:secret/sauce3}"
        REF_CONTROLLER_EMBEDDED[tag] = GPGSecret(
            "super secret value", [{"fingerprint": self.key.fingerprint}]
        )
        reffile_name = os.path.join(REFS_HOME, "secret/sauce3")
        self.assertTrue(os.path.isfile(reffile_name))

        ref = REF_CONTROLLER.ref_from_ref_file(reffile_name)
        revealed = ref.reveal()
        self.assertEqual("super secret value", revealed)

    def test_gpg_write_base64_ref_path_reveal(self):
        """
        write secret for base64 encoded content, confirm secret file exists,
        reveal from ref file path and compare content
        """
        tag = "?{gpg:secret/sauce3}"
        REF_CONTROLLER_EMBEDDED[tag] = GPGSecret(
            "super secret value",
            [{"fingerprint": self.key.fingerprint}],
            encode_base64=True,
        )
        reffile_name = os.path.join(REFS_HOME, "secret/sauce3")
        self.assertTrue(os.path.isfile(reffile_name))

        ref = REF_CONTROLLER.ref_from_ref_file(reffile_name)
        revealed = ref.reveal()
        self.assertEqual("c3VwZXIgc2VjcmV0IHZhbHVl", revealed)
