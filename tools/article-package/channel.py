from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
PROVIDER = "ulfbou/content"
FIELDS = {
    "schemaVersion", "channel", "providerRepository", "providerCommit",
    "publicationId", "releaseId", "releaseTag", "assetId", "assetFilename",
    "archiveSha256", "contractVersion", "product", "expectedSlugs",
}
PUBLICATION_ID = re.compile(r"^[0-9]{4}\.[0-9]{2}\.[0-9]{2}\.[1-9][0-9]*$")
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class ChannelError(ValueError):
    pass


def fail(message: str) -> None:
    raise ChannelError(message)


def validate(value: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != FIELDS:
        fail("malformed stable channel descriptor")
    publication_id = value.get("publicationId")
    if value.get("schemaVersion") != SCHEMA_VERSION or value.get("channel") != "stable":
        fail("unsupported stable channel")
    if value.get("providerRepository") != PROVIDER:
        fail("unexpected provider repository")
    if not isinstance(value.get("providerCommit"), str) or not FULL_SHA.fullmatch(value["providerCommit"]):
        fail("invalid provider commit")
    if not isinstance(publication_id, str) or not PUBLICATION_ID.fullmatch(publication_id):
        fail("invalid publication ID")
    if not isinstance(value.get("releaseId"), int) or value["releaseId"] <= 0:
        fail("invalid release ID")
    if value.get("releaseTag") != f"articles-{publication_id}":
        fail("release tag substitution detected")
    if not isinstance(value.get("assetId"), int) or value["assetId"] <= 0:
        fail("invalid asset ID")
    if value.get("assetFilename") != f"articles-{publication_id}.zip":
        fail("asset filename substitution detected")
    if not isinstance(value.get("archiveSha256"), str) or not SHA256.fullmatch(value["archiveSha256"]):
        fail("invalid archive SHA-256")
    if value.get("contractVersion") != "1.0" or value.get("product") != "articles":
        fail("unsupported package contract")
    slugs = value.get("expectedSlugs")
    if not isinstance(slugs, list) or not slugs or slugs != sorted(set(slugs)) or any(not isinstance(x, str) or not x for x in slugs):
        fail("invalid expected slugs")
    return value


def load(path: Path) -> dict[str, Any]:
    try:
        return validate(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ChannelError(f"invalid channel document: {error}") from error
