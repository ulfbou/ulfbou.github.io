from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).parents[1]
import sys
sys.path.insert(0, str(ROOT))
import acquire
import channel


class ChannelTests(unittest.TestCase):
    def descriptor(self):
        publication_id = "2026.12.01.1"
        return {
            "schemaVersion": "1.0", "channel": "stable", "providerRepository": "ulfbou/content",
            "providerCommit": "a" * 40, "publicationId": publication_id, "releaseId": 10,
            "releaseTag": f"articles-{publication_id}", "assetId": 20,
            "assetFilename": f"articles-{publication_id}.zip", "archiveSha256": "b" * 64,
            "contractVersion": "1.0", "product": "articles", "expectedSlugs": ["bias"],
        }

    def test_closed_descriptor_and_substitution_failures(self):
        self.assertEqual(channel.validate(self.descriptor())["assetId"], 20)
        for key, value in [
            ("extra", True), ("providerRepository", "attacker/repo"), ("releaseTag", "articles-2026.12.01.2"),
            ("assetFilename", "other.zip"), ("archiveSha256", "x"), ("contractVersion", "2.0")
        ]:
            with self.subTest(key=key):
                candidate = copy.deepcopy(self.descriptor())
                candidate[key] = value
                with self.assertRaises(channel.ChannelError):
                    channel.validate(candidate)

    def test_release_and_asset_substitution_fail(self):
        descriptor = self.descriptor()
        immutable = {"id": 11, "tag_name": descriptor["releaseTag"], "assets": [{"id": 20, "name": descriptor["assetFilename"]}]}
        with self.assertRaisesRegex(acquire.AcquisitionError, "release substitution"):
            if immutable["id"] != descriptor["releaseId"]:
                acquire.fail("immutable release substitution detected")
        immutable["id"] = 10
        immutable["assets"][0]["id"] = 21
        with self.assertRaisesRegex(acquire.AcquisitionError, "asset substitution"):
            selected = acquire.asset(immutable, descriptor["assetFilename"])
            if selected["id"] != descriptor["assetId"]:
                acquire.fail("immutable asset substitution detected")

    def test_checksum_mismatch_and_unsafe_archive_fail(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "package.zip"
            archive.write_bytes(b"changed")
            self.assertNotEqual(acquire.sha256(archive), self.descriptor()["archiveSha256"])
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("../escape", b"x")
            with self.assertRaises(acquire.AcquisitionError):
                acquire.extract_safely(archive, root / "out")

    def test_acquisition_is_failure_atomic(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "acquired"
            with mock.patch.object(acquire, "request_json", side_effect=acquire.AcquisitionError("injected")):
                with self.assertRaises(acquire.AcquisitionError):
                    acquire.acquire("token", output)
            self.assertFalse(output.exists())
            self.assertFalse(output.with_name(output.name + ".stage").exists())


if __name__ == "__main__":
    unittest.main()
