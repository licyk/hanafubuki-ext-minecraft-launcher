"""Entry point of the Minecraft launcher backend.

Hanafubuki runs this script on its managed Python with ``backend/`` beside it on
``sys.path``. The protocol owns stdin/stdout, so the real fd 1 is redirected to
stderr first: the launcher spawns Java and extraction children, and a single
stray write to the protocol stream would corrupt a frame.

Copyright (C) 2026 licyk. Licensed under the GNU GPL v3.0 only; see the
package's LICENSE, and NOTICE for what the PCL port obliges.
"""

from __future__ import annotations

import os
import sys


def _protocol_stream():
    protocol = os.fdopen(os.dup(1), "w", encoding="utf-8")
    sys.stdout.flush()
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    return protocol


def main() -> None:
    protocol = _protocol_stream()
    from hanafubuki_extension import run_guest

    from mc_launcher.app import Backend

    sys.stdout = protocol
    run_guest(Backend())


if __name__ == "__main__":
    main()
