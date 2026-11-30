"""The segmented downloader: ranges, resume, failure and cancellation."""

from __future__ import annotations

import os
import tempfile
import threading
import time

from mc_launcher.net.hash import sha1_file
from mc_launcher.net.segmented import SegmentedDownload
from tests.http_server import LocalServer


def _payload(size: int = 3 * 1024 * 1024) -> bytes:
    return bytes((index * 7) % 251 for index in range(size))


def test_single_file_download_is_verified():
    server = LocalServer()
    try:
        body = _payload(64 * 1024)
        url = server.serve("/small.bin", body)
        target = os.path.join(tempfile.mkdtemp(), "small.bin")
        result = SegmentedDownload(url, target, sha1=__import__("hashlib").sha1(body).hexdigest()).run()
        assert os.path.getsize(result["path"]) == len(body)
        assert sha1_file(target) == __import__("hashlib").sha1(body).hexdigest()
    finally:
        server.close()


def test_large_file_is_split_into_ranges():
    server = LocalServer()
    try:
        body = _payload(4 * 1024 * 1024)
        url = server.serve("/big.bin", body)
        target = os.path.join(tempfile.mkdtemp(), "big.bin")
        SegmentedDownload(url, target, threads=4).run()
        assert sha1_file(target) == __import__("hashlib").sha1(body).hexdigest()
        # Each range is a separate request once the file is big enough to split.
        assert server.route("/big.bin").hits > 2
    finally:
        server.close()


def test_a_wrong_digest_is_refused_and_leaves_nothing():
    server = LocalServer()
    try:
        body = b"content"
        url = server.serve("/bad.bin", body)
        target = os.path.join(tempfile.mkdtemp(), "bad.bin")
        try:
            SegmentedDownload(url, target, sha1="0" * 40).run()
        except ValueError:
            pass
        assert not os.path.exists(target)
    finally:
        server.close()


def test_cancellation_stops_the_download():
    server = LocalServer()
    try:
        body = _payload(6 * 1024 * 1024)
        url = server.serve("/slow.bin", body, chunk=4096, delay=0.01)
        target = os.path.join(tempfile.mkdtemp(), "slow.bin")
        download = SegmentedDownload(url, target, threads=2)
        threading.Timer(0.3, download.cancel).start()
        result = download.run()
        assert result.get("cancelled") is True
        assert not os.path.exists(target)
    finally:
        server.close()


def test_progress_reaches_the_whole_file():
    server = LocalServer()
    try:
        body = _payload(512 * 1024)
        url = server.serve("/progress.bin", body)
        target = os.path.join(tempfile.mkdtemp(), "progress.bin")
        download = SegmentedDownload(url, target)
        download.run()
        assert download.progress.fraction() == 1.0
        assert download.progress.finished is True
    finally:
        server.close()
