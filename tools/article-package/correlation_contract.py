#!/usr/bin/env python3
"""Validate and preserve provider correlation identity for article publication."""
from __future__ import annotations
import argparse, json, re, sys, uuid
from pathlib import Path

REQUIRED = (
    "correlation_id", "provider_repository", "provider_commit", "publication_id",
    "stable_channel", "release_tag", "release_id", "asset_id", "asset_name",
    "archive_sha256", "attempt",
)
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
PUBLICATION = re.compile(r"^[0-9]{4}\.[0-9]{2}\.[0-9]{2}\.[1-9][0-9]*$")
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,254}$")

def validate(payload: dict) -> dict:
    if not isinstance(payload, dict): raise ValueError("payload must be an object")
    unknown = sorted(set(payload) - {"identity"})
    if "identity" not in payload: raise ValueError("missing envelope field: identity")
    if unknown: raise ValueError("unknown envelope fields: " + ", ".join(unknown))
    identity = payload["identity"]
    if not isinstance(identity, dict): raise ValueError("identity must be an object")
    unknown = sorted(set(identity) - set(REQUIRED))
    missing = [k for k in REQUIRED if k not in identity]
    if missing: raise ValueError("missing fields: " + ", ".join(missing))
    if unknown: raise ValueError("unknown fields: " + ", ".join(unknown))
    payload = identity
    cid = payload["correlation_id"]
    try: parsed = uuid.UUID(cid)
    except (ValueError, AttributeError, TypeError): raise ValueError("correlation_id must be canonical lowercase UUIDv4")
    if parsed.version != 4 or str(parsed) != cid: raise ValueError("correlation_id must be canonical lowercase UUIDv4")
    if payload["provider_repository"] != "ulfbou/content": raise ValueError("provider_repository mismatch")
    if not isinstance(payload["provider_commit"], str) or not HEX40.fullmatch(payload["provider_commit"]): raise ValueError("provider_commit must be lowercase 40-hex")
    if not isinstance(payload["publication_id"], str) or not PUBLICATION.fullmatch(payload["publication_id"]): raise ValueError("publication_id is invalid")
    if payload["stable_channel"] != "stable": raise ValueError("stable_channel mismatch")
    if not isinstance(payload["release_tag"], str) or not SAFE_NAME.fullmatch(payload["release_tag"]): raise ValueError("release_tag is invalid")
    for key in ("release_id", "asset_id", "attempt"):
        if type(payload[key]) is not int or payload[key] < 1: raise ValueError(f"{key} must be a positive integer")
    if not isinstance(payload["asset_name"], str) or not SAFE_NAME.fullmatch(payload["asset_name"]): raise ValueError("asset_name is invalid")
    if not isinstance(payload["archive_sha256"], str) or not HEX64.fullmatch(payload["archive_sha256"]): raise ValueError("archive_sha256 must be lowercase 64-hex")
    return {k: payload[k] for k in REQUIRED}

def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--payload", required=True); parser.add_argument("--output", required=True); parser.add_argument("--github-output")
    args=parser.parse_args()
    try:
        value=validate(json.loads(Path(args.payload).read_text(encoding="utf-8")))
        Path(args.output).write_text(json.dumps(value, sort_keys=True, indent=2)+"\n", encoding="utf-8")
        if args.github_output:
            with Path(args.github_output).open("a", encoding="utf-8") as f:
                for key in REQUIRED: f.write(f"{key}={value[key]}\n")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"CORRELATION_REJECTED: {exc}", file=sys.stderr); return 2
    print("CORRELATION_ACCEPTED"); return 0
if __name__ == "__main__": raise SystemExit(main())
