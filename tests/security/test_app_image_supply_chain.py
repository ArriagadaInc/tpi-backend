"""Regression contract for the minimal Alpine runtime remediation."""

import re
from pathlib import Path

DOCKERFILE = Path("Dockerfile")
PINNED_BASE = (
    "python:3.12.14-alpine3.24@"
    "sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a"
)
EXPECTED_PACKAGES = (
    "libuuid=2.42.3-r1 zlib=1.4-r0 "
    "libcrypto3=3.5.10-r0 libssl3=3.5.10-r0 krb5-libs=1.22.3-r0 "
    "musl=1.2.6-r3 musl-utils=1.2.6-r3 "
    "busybox=1.37.0-r32 busybox-binsh=1.37.0-r32 ssl_client=1.37.0-r32 "
    "sqlite-libs=3.54.1-r0"
)


def test_app_image_keeps_the_pinned_python_31214_alpine324_base() -> None:
    assert f"FROM {PINNED_BASE}" in DOCKERFILE.read_text(encoding="utf-8")


def test_app_image_updates_only_the_explicit_package_fixes() -> None:
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")

    # Join the continuation lines so the whole instruction is compared, not just its start.
    instructions = re.sub(r"[ \t]*\\\n[ \t]*", " ", dockerfile)

    assert f"RUN apk add --no-cache {EXPECTED_PACKAGES}\n" in instructions
    assert "apk upgrade --no-cache" not in dockerfile
    assert dockerfile.count("apk add --no-cache") == 1
