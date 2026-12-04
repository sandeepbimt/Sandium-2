"""Strict RawS cold-restore worktree verification, with bounded parallel Git reads."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

from ci_timing import prep_phase
from source_compat import SISO_MAIN, patched_siso

# CircleCI large jobs currently have four vCPUs. Never create unbounded I/O.
WORKERS = 4
MAX_ARG_BYTES = 48 * 1024
GIT_TIMEOUT = 600


def git(src, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    return subprocess.check_output(
        ["git", "--literal-pathspecs", "-C", str(src), *args],
        env=env,
        timeout=GIT_TIMEOUT,
    )


def paths(raw):
    if not raw:
        return set()
    if not raw.endswith(b"\0"):
        raise ValueError("Unterminated tracked source inventory")
    names = set(raw[:-1].split(b"\0"))
    for name in names:
        if (not name or any(part in (b"", b".", b"..") for part in name.split(b"/"))):
            raise ValueError("Invalid path in tracked source inventory")
    return names


def groups_for(tracked, workers=WORKERS):
    # Split large intermediate prefixes, but never split an endpoint that is
    # also a leaf (a staged directory/file replacement can have descendants
    # on one side of the diff and a file at the prefix on the other).
    if not tracked:
        return []
    threshold = max(1, (len(tracked) + workers * 3 - 1) // (workers * 3))
    weights = Counter()
    children = {}
    for name in tracked:
        parts = name.split(b"/")
        parent = b""
        for part in parts:
            prefix = parent + b"/" + part if parent else part
            children.setdefault(parent, set()).add(prefix)
            weights[prefix] += 1
            parent = prefix

    def split(prefix):
        for candidate in sorted(children.get(prefix, ())):
            n = weights[candidate]
            if n > threshold and candidate not in tracked and candidate in children:
                yield from split(candidate)
            else:
                yield candidate, n

    groups = [[] for _ in range(workers)]
    loads = [0] * workers
    for prefix, weight in sorted(split(b""), key=lambda p: (-p[1], p[0])):
        slot = min(range(workers), key=loads.__getitem__)
        groups[slot].append(prefix)
        loads[slot] += weight
    return [group for group in groups if group]


def changed_paths(src):
    # The worktree diff reports only paths tracked by HEAD or the index.
    # Discover both sets: index-only additions must not escape the scope.
    with prep_phase("git-baseline-inventory"):
        tracked = paths(git(src, "ls-tree", "-r", "-z", "--name-only", "HEAD"))
        tracked.update(paths(git(src, "ls-files", "--cached", "-z")))
        groups = groups_for(tracked)
    cmd = ("diff", "--no-renames", "--name-only", "-z", "HEAD", "--")
    if len(groups) < 2 or any(sum(len(p) + 1 for p in g) > MAX_ARG_BYTES for g in groups):
        with prep_phase("git-baseline-full-fallback"):
            return paths(git(src, *cmd))
    with prep_phase("git-baseline-parallel-diff"):
        def scan(group):
            # Do not preload the entire index on each worker. Git still runs
            # its full content/mode comparison for every path in this scope.
            return paths(git(src, "-c", "core.preloadIndex=false", *cmd,
                             *(os.fsdecode(p) for p in group)))

        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            changed = set().union(*pool.map(scan, groups))
    if not changed <= tracked:
        raise ValueError("Unexpected path in baseline Git diff")
    return changed


def verify(src, data):
    # Preserve the complete admission policy of raw.verify (including the
    # exact allowed Siso transform). Only changed-name discovery differs.
    src = Path(src)
    if git(src, "rev-parse", "HEAD").decode().strip() != data["chromium"]["revision"]:
        raise ValueError("Wrong Chromium revision")
    found = changed_paths(src)
    if found:
        if found != {SISO_MAIN.encode()}:
            raise ValueError("Unapproved tracked Chromium changes present")
        original = git(src, "show", "HEAD:" + SISO_MAIN).decode()
        if (src / SISO_MAIN).read_text() != patched_siso(original):
            raise ValueError("Siso compatibility source differs from exact approved transform")
    if (src / "brave").exists():
        raise ValueError("Brave directory present in clean baseline")
    version = dict(line.split("=", 1) for line in (src / "chrome/VERSION").read_text().splitlines())
    if ".".join(version[k] for k in ("MAJOR", "MINOR", "BUILD", "PATCH")) != data["chromium"]["version"]:
        raise ValueError("Version does not match lock")
