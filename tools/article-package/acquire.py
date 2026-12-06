#!/usr/bin/env python3
"""Resolve the provider-owned stable channel and acquire one immutable article package."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import channel
import consumer

API = "https://api.github.com"
USER_AGENT = "ulfbou.github.io-article-channel-consumer"


class AcquisitionError(RuntimeError):
    pass


def fail(message: str) -> None:
    raise AcquisitionError(message)


def request_json(url: str, token: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    })
    try:
        with urllib.request.urlopen(request) as response:
            value = json.load(response)
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError) as error:
        fail(f"GitHub JSON request failed: {error}")
    if not isinstance(value, dict):
        fail("GitHub response is not an object")
    return value


def download_asset(asset_id: int, token: str, target: Path) -> None:
    request = urllib.request.Request(
        f"{API}/repos/ulfbou/content/releases/assets/{asset_id}",
        headers={
            "Accept": "application/octet-stream",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(request) as source, target.open("wb") as destination:
            shutil.copyfileobj(source, destination)
    except (urllib.error.URLError, urllib.error.HTTPError, OSError) as error:
        fail(f"GitHub asset download failed: {error}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_member(info: zipfile.ZipInfo) -> PurePosixPath:
    raw = info.filename
    path = PurePosixPath(raw)
    mode = (info.external_attr >> 16) & 0o170000
    if not raw or raw.endswith("/") or path.is_absolute() or "." in path.parts or ".." in path.parts or "\\" in raw:
        fail(f"unsafe ZIP member: {raw!r}")
    if mode not in (0, stat.S_IFREG):
        fail(f"unsafe ZIP member type: {raw!r}")
    return path


def extract_safely(archive: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as source:
        members: list[tuple[zipfile.ZipInfo, PurePosixPath]] = []
        seen: set[str] = set()
        for info in source.infolist():
            relative = safe_member(info)
            name = relative.as_posix()
            if name in seen:
                fail(f"duplicate ZIP member: {name}")
            seen.add(name)
            members.append((info, relative))
        for info, relative in members:
            output = target.joinpath(*relative.parts)
            output.parent.mkdir(parents=True, exist_ok=True)
            with source.open(info) as input_stream, output.open("wb") as output_stream:
                shutil.copyfileobj(input_stream, output_stream)


def asset(release: dict[str, Any], name: str) -> dict[str, Any]:
    matches = [item for item in release.get("assets", []) if isinstance(item, dict) and item.get("name") == name]
    if len(matches) != 1:
        fail(f"release asset is missing or ambiguous: {name}")
    return matches[0]


def promotion_asset_name(publication_id: str) -> str:
    return f"articles-{publication_id}.promotion.json"


def validate_promotion(value: dict[str, Any], identity: dict[str, Any]) -> None:
    expected = {
        "providerRepository": identity["provider_repository"],
        "providerCommit": identity["provider_commit"],
        "publicationId": identity["publication_id"],
        "packageFile": identity["asset_name"],
        "packageSha256": identity["archive_sha256"],
        "contractVersion": "1.0",
        "product": "articles",
    }
    if value.get("schemaVersion") != 1:
        fail("proof promotion schema mismatch")
    for key, expected_value in expected.items():
        if value.get(key) != expected_value:
            fail(f"proof promotion {key} mismatch")
    source = value.get("source")
    if not isinstance(source, dict) or source.get("type") != "github-release" or source.get("releaseTag") != identity["release_tag"]:
        fail("proof promotion release source mismatch")


def acquire_exact_proof(token: str, payload_path: Path, output: Path) -> dict[str, Any]:
    """Acquire and prove only the immutable release named by the dispatch identity."""
    import correlation_contract
    try:
        identity = correlation_contract.validate(json.loads(payload_path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        fail(f"invalid proof identity: {error}")
    if identity["attempt"] != 1:
        fail("correlation proof requires attempt 1")
    if output.exists():
        fail(f"output already exists: {output}")
    stage = output.with_name(output.name + ".stage")
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    try:
        release = request_json(f"{API}/repos/ulfbou/content/releases/tags/{identity['release_tag']}", token)
        if release.get("id") != identity["release_id"]: fail("proof release ID substitution detected")
        if release.get("tag_name") != identity["release_tag"]: fail("proof release tag substitution detected")
        if release.get("target_commitish") != identity["provider_commit"]: fail("proof provider commit substitution detected")
        package_asset = asset(release, identity["asset_name"])
        if package_asset.get("id") != identity["asset_id"]: fail("proof asset ID substitution detected")
        promotion_name = promotion_asset_name(identity["publication_id"])
        promotion_asset = asset(release, promotion_name)
        promotion_path = stage / promotion_name
        download_asset(promotion_asset["id"], token, promotion_path)
        try:
            promotion = json.loads(promotion_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            fail(f"invalid proof promotion metadata: {error}")
        if not isinstance(promotion, dict): fail("invalid proof promotion metadata: object required")
        validate_promotion(promotion, identity)
        archive = stage / identity["asset_name"]
        download_asset(identity["asset_id"], token, archive)
        if sha256(archive) != identity["archive_sha256"]: fail("proof archive SHA-256 mismatch")
        package = stage / "package"
        extract_safely(archive, package)
        verification = consumer.verify(package)
        evidence = {
            "schemaVersion": "1.0", "proofEvent": "article-release-correlation-proof",
            "correlationId": identity["correlation_id"], "attempt": identity["attempt"],
            "providerRepository": identity["provider_repository"], "providerCommit": identity["provider_commit"],
            "publicationId": identity["publication_id"], "stableChannel": identity["stable_channel"],
            "releaseTag": identity["release_tag"], "releaseId": identity["release_id"],
            "assetId": identity["asset_id"], "assetName": identity["asset_name"],
            "archiveSha256": identity["archive_sha256"], "promotionAssetId": promotion_asset["id"],
            "promotionAssetName": promotion_name, "websitePackageVerification": verification,
            "stableLookupPerformed": False, "pagesDeploymentPerformed": False,
        }
        (stage / "acquisition.json").write_text(json.dumps(evidence, sort_keys=True, indent=2)+"\n", encoding="utf-8", newline="\n")
        shutil.rmtree(package); archive.unlink(); promotion_path.unlink(); stage.replace(output)
        return evidence
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def acquire(token: str, output: Path) -> dict[str, Any]:
    if output.exists():
        fail(f"output already exists: {output}")
    stage = output.with_name(output.name + ".stage")
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    try:
        channel_release = request_json(f"{API}/repos/ulfbou/content/releases/tags/articles-stable", token)
        channel_asset = asset(channel_release, "articles-stable.json")
        channel_path = stage / "articles-stable.json"
        download_asset(channel_asset["id"], token, channel_path)
        descriptor = channel.load(channel_path)
        immutable = request_json(f"{API}/repos/ulfbou/content/releases/tags/{descriptor['releaseTag']}", token)
        if immutable.get("id") != descriptor["releaseId"] or immutable.get("tag_name") != descriptor["releaseTag"]:
            fail("immutable release substitution detected")
        package_asset = asset(immutable, descriptor["assetFilename"])
        if package_asset.get("id") != descriptor["assetId"]:
            fail("immutable asset substitution detected")
        archive = stage / descriptor["assetFilename"]
        download_asset(descriptor["assetId"], token, archive)
        observed = sha256(archive)
        if observed != descriptor["archiveSha256"]:
            fail("archive SHA-256 mismatch")
        package = stage / "package"
        extract_safely(archive, package)
        verification = consumer.verify(package)
        if verification.get("slugs") != descriptor["expectedSlugs"]:
            fail("verified package slugs differ from the stable channel")
        evidence = {
            "schemaVersion": "1.0",
            "channelAssetId": channel_asset["id"],
            "providerCommit": descriptor["providerCommit"],
            "publicationId": descriptor["publicationId"],
            "releaseId": descriptor["releaseId"],
            "releaseTag": descriptor["releaseTag"],
            "assetId": descriptor["assetId"],
            "assetFilename": descriptor["assetFilename"],
            "archiveSha256": descriptor["archiveSha256"],
            "websitePackageVerification": verification,
        }
        (stage / "acquisition.json").write_text(json.dumps(evidence, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")
        stage.replace(output)
        return evidence
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    token = os.environ.get("GH_TOKEN", "")
    if not token:
        print("ERROR: GH_TOKEN is required", file=sys.stderr)
        return 2
    try:
        print(json.dumps(acquire(token, args.output), sort_keys=True, indent=2))
        return 0
    except (AcquisitionError, channel.ChannelError, consumer.PackageError, OSError, zipfile.BadZipFile) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
