"""File digests, picked by the length of the digest that is expected."""

from __future__ import annotations

import hashlib
import os


def digest_file(path: str, algorithm: str, chunk: int = 1 << 20) -> str:
    hasher = hashlib.new(algorithm)
    with open(path, "rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            hasher.update(block)
    return hasher.hexdigest()


def sha1_file(path: str) -> str:
    return digest_file(path, "sha1")


def sha256_file(path: str) -> str:
    return digest_file(path, "sha256")


def algorithm_for(digest: str) -> str:
    """PCL picks the algorithm from the digest's length."""
    return {32: "md5", 40: "sha1", 64: "sha256", 128: "sha512"}.get(len(digest or ""), "")


def check_file(path: str, digest: str = "", size: int = -1) -> str:
    """An empty string when the file is good, else what is wrong."""
    if not os.path.isfile(path):
        return "missing"
    if size and size > 0:
        try:
            if os.path.getsize(path) != size:
                return "size"
        except OSError:
            return "unreadable"
    if digest:
        algorithm = algorithm_for(digest)
        if algorithm:
            try:
                if digest_file(path, algorithm).lower() != digest.lower():
                    return "hash"
            except OSError:
                return "unreadable"
    return ""
