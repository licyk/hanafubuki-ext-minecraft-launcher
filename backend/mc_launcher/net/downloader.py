"""A queue that runs downloads one at a time, with progress and cancellation."""

from __future__ import annotations

import os
import queue
import threading
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Job:
    """One file to fetch, and what happened to it."""

    job_id: str
    title: str
    url: str
    path: str
    sha1: str = ""
    size: int = -1
    referer: str = ""
    status: str = "queued"
    done_bytes: int = 0
    error: str = ""
    cancel: threading.Event = field(default_factory=threading.Event)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.job_id,
            "title": self.title,
            "status": self.status,
            "done": self.done_bytes,
            "total": self.size,
            "error": self.error,
        }


class DownloadQueue:
    """One worker thread; jobs run in order, and each can be cancelled."""

    def __init__(self, container) -> None:
        self.container = container
        self._lock = threading.RLock()
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._ready: queue.Queue[str] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._counter = 0
        self._speed = 0.0

    # ---- the queue -------------------------------------------------------

    def enqueue(self, *, title: str, url: str, path: str, sha1: str = "", size: int = -1, referer: str = "") -> str:
        with self._lock:
            self._counter += 1
            job_id = f"mc-{self._counter}"
            job = Job(job_id, title, url, path, sha1, size, referer)
            self._jobs[job_id] = job
            self._order.append(job_id)
            if self._thread is None or not self._thread.is_alive():
                self._stop.clear()
                self._thread = threading.Thread(target=self._work, name="mc-downloads", daemon=True)
                self._thread.start()
        self._ready.put(job_id)
        self._poke()
        return job_id

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            return False
        job.cancel.set()
        if job.status == "queued":
            with self._lock:
                job.status = "cancelled"
        self._poke()
        return True

    def cancel_all(self) -> None:
        with self._lock:
            jobs = list(self._jobs.values())
        for job in jobs:
            job.cancel.set()

    def stop(self) -> None:
        self._stop.set()
        self.cancel_all()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            jobs = [self._jobs[job_id].to_json() for job_id in self._order[-50:]]
            active = any(job["status"] in ("queued", "running") for job in jobs)
        return {"jobs": jobs, "speed": self._speed if active else 0, "active": active}

    # ---- the worker ------------------------------------------------------

    def _work(self) -> None:
        while not self._stop.is_set():
            try:
                job_id = self._ready.get(timeout=0.5)
            except queue.Empty:
                continue
            with self._lock:
                job = self._jobs.get(job_id)
            if job is None or job.cancel.is_set():
                continue
            self._run(job)

    def _run(self, job: Job) -> None:
        from mc_launcher.net.hash import check_file

        with self._lock:
            job.status = "running"
        self._poke()
        if check_file(job.path, job.sha1, job.size) == "":
            with self._lock:
                job.status = "done"
                job.done_bytes = job.size if job.size > 0 else 0
            self._poke()
            return
        try:
            self._fetch(job)
        except Exception as error:  # noqa: BLE001 - a failed job is reported, not raised
            with self._lock:
                job.status = "cancelled" if job.cancel.is_set() else "failed"
                job.error = str(error)
            self.container.events.notify(
                self.container.text("notices.downloadFailed", title=job.title, error=error), "error"
            )
        self._poke()

    def _fetch(self, job: Job) -> None:
        headers = {"Referer": job.referer} if job.referer else None
        directory = os.path.dirname(job.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        temp = job.path + ".part"
        written = 0
        with self.container.http.open(job.url, headers=headers, timeout=60.0) as response, open(temp, "wb") as handle:
            while True:
                if job.cancel.is_set():
                    raise RuntimeError("cancelled")
                chunk = response.read(65536)
                if not chunk:
                    break
                handle.write(chunk)
                written += len(chunk)
                with self._lock:
                    job.done_bytes = written
        from mc_launcher.net.hash import sha1_file

        if job.sha1 and sha1_file(temp).lower() != job.sha1.lower():
            os.remove(temp)
            raise ValueError(f"{os.path.basename(job.path)} failed its SHA-1 check")
        os.replace(temp, job.path)
        with self._lock:
            job.status = "done"
            job.done_bytes = max(written, job.size if job.size > 0 else written)

    def _poke(self) -> None:
        if self.container.events:
            self.container.events.poke()
