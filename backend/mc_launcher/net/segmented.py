"""A multi-threaded, resumable downloader: PCL's `NetFile`, ported."""

from __future__ import annotations

import os
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from mc_launcher.net.sources import Source, no_parallel

CHUNK = 65536
MIN_SPLIT = 1 << 20
THREAD_TARGET = 4
MAX_THREADS = 16


@dataclass
class Segment:
    """One range of a file: where it starts, where it has reached, where it ends."""

    start: int
    done: int
    end: int

    @property
    def remaining(self) -> int:
        return max(0, self.end - self.done)


@dataclass
class Progress:
    """How far a download is, and how fast."""

    total: int = 0
    done: int = 0
    speed: float = 0.0
    finished: bool = False
    failed: str = ""
    cancelled: bool = False
    _samples: list[tuple[float, int]] = field(default_factory=list)

    def note(self, done: int) -> None:
        now = time.monotonic()
        self.done = done
        self._samples.append((now, done))
        self._samples = [(when, value) for when, value in self._samples if now - when <= 3.0]
        if len(self._samples) >= 2:
            first_when, first_value = self._samples[0]
            span = now - first_when
            if span > 0.2:
                self.speed = max(0.0, (done - first_value) / span)

    def fraction(self) -> float:
        if self.total <= 0:
            return 0.0 if not self.finished else 1.0
        return min(1.0, self.done / self.total)


class SegmentedDownload:
    """Downloads one file from its sources, in ranges, and verifies it."""

    def __init__(
        self,
        url: str,
        path: str,
        *,
        sources: list[Source] | None = None,
        sha1: str = "",
        size: int = -1,
        proxy: str | None = None,
        threads: int = THREAD_TARGET,
        timeout: float = 30.0,
    ) -> None:
        self.url = url
        self.path = path
        self.sources = sources or [Source(0, url)]
        self.sha1 = sha1
        self.size = size
        self.proxy = proxy
        self.threads = max(1, min(MAX_THREADS, threads))
        self.timeout = timeout
        self.progress = Progress(total=max(0, size))
        self._cancel = threading.Event()
        self._lock = threading.RLock()
        self._temp = path + ".part"

    # ---- control ---------------------------------------------------------

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    # ---- the run ---------------------------------------------------------

    def run(self) -> dict[str, Any]:
        from mc_launcher.net.hash import sha1_file

        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        length = self._probe_length()
        if length <= 0:
            return self._single()
        self.progress.total = max(self.progress.total, length)
        with open(self._temp, "wb") as handle:
            handle.truncate(length)
        segments = self._segments(length)
        errors: list[str] = []
        self._resume = _ResumeMap(self.path + ".ranges")
        self._resume.load()
        workers = [
            threading.Thread(
                target=self._work, args=(segment, length, errors), name="mc-range", daemon=True
            )
            for segment in segments
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        self._resume.discard()
        if self.cancelled:
            self._discard()
            self.progress.cancelled = True
            return {"path": self.path, "cancelled": True}
        if errors and not self._complete(length):
            self._discard()
            raise RuntimeError("; ".join(errors[:3]))
        if self.sha1 and sha1_file(self._temp).lower() != self.sha1.lower():
            self._discard()
            raise ValueError(f"{os.path.basename(self.path)} failed its SHA-1 check")
        os.replace(self._temp, self.path)
        self.progress.finished = True
        self.progress.done = length
        return {"path": self.path, "sha1": sha1_file(self.path), "bytes": length}

    # ---- pieces ----------------------------------------------------------

    def _probe_length(self) -> int:
        """Ask the first source how long the file is; a failed probe means single thread."""
        for source in self.sources:
            try:
                request = urllib.request.Request(source.url, method="HEAD")
                with self._open(request) as response:
                    length = int(response.headers.get("Content-Length") or 0)
                if length > 0:
                    return length
            except (urllib.error.URLError, OSError, ValueError):
                continue
        return 0

    def _segments(self, length: int) -> list[Segment]:
        """Split a large file into ranges; a small one stays whole."""
        if length < MIN_SPLIT or no_parallel(self.sources[0].url):
            return [Segment(0, 0, length)]
        count = max(1, min(self.threads, length // MIN_SPLIT or 1))
        step = length // count
        segments: list[Segment] = []
        start = 0
        for index in range(count):
            end = length if index == count - 1 else start + step
            segments.append(Segment(start, start, end))
            start = end
        return segments

    def _work(self, segment: Segment, length: int, errors: list[str]) -> None:
        saved = self._resume.get(segment.start)
        if saved:
            segment.done = min(max(segment.start, saved), segment.end)
        while segment.remaining > 0 and not self.cancelled:
            source = self._source_for()
            if source is None:
                errors.append("every source failed")
                return
            try:
                self._fetch(segment, source)
            except (urllib.error.URLError, OSError, ValueError) as error:
                source.fail_count += 1
                if source.fail_count >= 3:
                    source.failed = True
                errors.append(str(error))
                continue

    def _fetch(self, segment: Segment, source: Source) -> None:
        request = urllib.request.Request(
            source.url,
            headers={"Range": f"bytes={segment.done}-{segment.end - 1}"} if segment.start or segment.end else {},
        )
        written = segment.done
        with self._open(request) as response, open(self._temp, "r+b") as handle:
            handle.seek(written)
            while written < segment.end:
                if self.cancelled:
                    return
                block = response.read(min(CHUNK, segment.end - written))
                if not block:
                    break
                handle.write(block)
                written += len(block)
                segment.done = written
                self._resume.put(segment.start, written)
                with self._lock:
                    self.progress.note(self._total_done())

    def _source_for(self) -> Source | None:
        with self._lock:
            for source in self.sources:
                if not source.failed:
                    return source
        return None

    def _total_done(self) -> int:
        return self.progress.done

    def _complete(self, length: int) -> bool:
        try:
            return os.path.getsize(self._temp) == length
        except OSError:
            return False

    def _single(self) -> dict[str, Any]:
        """A whole-file fetch, for a source that does not do ranges."""
        from mc_launcher.net.hash import sha1_file

        for source in self.sources:
            try:
                written = 0
                with self._open(urllib.request.Request(source.url)) as response, open(
                    self._temp, "wb"
                ) as handle:
                    while True:
                        if self.cancelled:
                            self._discard()
                            self.progress.cancelled = True
                            return {"path": self.path, "cancelled": True}
                        block = response.read(CHUNK)
                        if not block:
                            break
                        handle.write(block)
                        written += len(block)
                        with self._lock:
                            self.progress.total = self.progress.total or written
                            self.progress.note(written)
                if self.sha1 and sha1_file(self._temp).lower() != self.sha1.lower():
                    os.remove(self._temp)
                    continue
                os.replace(self._temp, self.path)
                self.progress.finished = True
                return {"path": self.path, "sha1": sha1_file(self.path), "bytes": written}
            except (urllib.error.URLError, OSError, ValueError):
                continue
        self._discard()
        raise RuntimeError(f"{os.path.basename(self.path)} could not be downloaded")

    def _open(self, request: urllib.request.Request):
        opener = (
            urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": self.proxy, "https": self.proxy})
            )
            if self.proxy
            else urllib.request.build_opener()
        )
        return opener.open(request, timeout=self.timeout)

    def _discard(self) -> None:
        if os.path.exists(self._temp):
            try:
                os.remove(self._temp)
            except OSError:
                pass


class _ResumeMap:
    """Which byte each range has reached, kept beside the partial file."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._values: dict[int, int] = {}
        self._lock = threading.Lock()
        self._last_flush = 0.0

    def load(self) -> None:
        try:
            with open(self.path, encoding="utf-8") as handle:
                for line in handle:
                    start, _, done = line.strip().partition("=")
                    if start.isdigit() and done.isdigit():
                        self._values[int(start)] = int(done)
        except OSError:
            return

    def get(self, start: int) -> int:
        with self._lock:
            return self._values.get(start, 0)

    def put(self, start: int, done: int) -> None:
        with self._lock:
            self._values[start] = done
            now = time.monotonic()
            due = now - self._last_flush >= 0.5
            if due:
                self._last_flush = now
        if due:
            self.flush()

    def flush(self) -> None:
        with self._lock:
            snapshot = dict(self._values)
        try:
            with open(self.path, "w", encoding="utf-8") as handle:
                for start, done in sorted(snapshot.items()):
                    handle.write(f"{start}={done}\n")
        except OSError:
            return

    def discard(self) -> None:
        if os.path.exists(self.path):
            try:
                os.remove(self.path)
            except OSError:
                pass
