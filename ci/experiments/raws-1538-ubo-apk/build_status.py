"""Presentation only: keep build decisions and exit codes with the caller."""

import contextlib
import sys
import time

COLORS = {"success": 32, "failure": 31, "checkpoint": 33}


def banner(title, detail, tone, *, color=True):
    rule = "=" * 66
    heading = f"{rule}\n  {title}\n{rule}"
    if color:
        heading = f"\x1b[1;{COLORS[tone]}m{heading}\x1b[0m"
    return f"\n{heading}\n  {detail}\n"


def emit(title, detail, tone, *, console=None, transcript=None):
    console = sys.stdout if console is None else console
    print(banner(title, detail, tone), file=console, end="", flush=True)
    if transcript is not None:
        try:
            with transcript.open("a", encoding="utf-8") as log:
                log.write(banner(title, detail, tone, color=False))
        except OSError:
            # A secondary log write must not replace the original failure code.
            pass


@contextlib.contextmanager
def checkpoint(purpose, *, clock=time.monotonic):
    emit("SAVING CHECKPOINT", purpose, "checkpoint")
    start = clock()
    yield
    emit("CHECKPOINT SAVED", f"{purpose} Took {int(clock() - start)}s.", "checkpoint")
