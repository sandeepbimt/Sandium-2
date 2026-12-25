#!/usr/bin/env python3
"""Verify only the held C75 SAT late-scope source delta and its production graph.
This is source/native compile provenance, not a runtime or speed claim."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

STAGE_SHA = "1f287f419dc693b7507c9ef17093c486c9e50b6a70b626f24aca2e7e307ef6cc"
OBJECT = "obj/third_party/blink/renderer/core/core_hot/document.o"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def exact_file(root, rel):
    x = root / rel
    if x.is_symlink() or not x.is_file() or not x.resolve().is_relative_to(root.resolve()):
        raise ValueError("missing or unsafe exact file: " + str(rel))
    return x

def load_stage():
    here = Path(__file__).resolve().parent
    f = exact_file(here, "stage_sat_late_editorial_scope.py")
    if sha(f.read_bytes()) != STAGE_SHA:
        raise ValueError("held SAT stage input drift")
    spec = importlib.util.spec_from_file_location("sat_scope_exact_stage", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def verify_source(src, expected_pre=None, expected_post=None, expected_header=None):
    m = load_stage()
    p = exact_file(src, m.REL)
    h = exact_file(src, m.HEADER)
    raw, header = p.read_bytes(), h.read_bytes()
    final = raw.decode("utf-8")
    a, b, body = m.span(final, m.TARGET)
    if m.digest(body) != m.POST or body.count(m.GUARD) != 1:
        raise ValueError("final exact SAT late-scope function drift")
    before = final[:a] + body.replace(m.GUARD, "", 1) + final[b:]
    if m.transform(before) != final:
        raise ValueError("final SAT source cannot reconstruct exact prior guarded state")
    # The inverse revalidates all historical seven function pins.
    for x in m.HEAD_GUARDS:
        if header.decode("utf-8").count(x) != 1:
            raise ValueError("SAT declarations drift")
    proof = {
        "stage_sha256": STAGE_SHA,
        "function_pre_sha256": m.PINS[m.TARGET],
        "function_post_sha256": m.POST,
        "function_other_sha256": {k: v for k, v in m.PINS.items() if k != m.TARGET},
        "document_pre_sha256": sha(before.encode("utf-8")),
        "document_post_sha256": sha(raw),
        "header_sha256": sha(header),
        "inverse_exact": True,
        "runtime_verified": False,
    }
    for key, expected in (("document_pre_sha256", expected_pre),
                          ("document_post_sha256", expected_post),
                          ("header_sha256", expected_header)):
        if expected is not None and (not re.fullmatch(r"[0-9a-f]{64}", expected) or proof[key] != expected):
            raise ValueError("exact SAT file pin drift: " + key)
    return proof

def graph_source_proof(src, out):
    """GN Ninja graph already explicitly builds this non-jumbo production TU."""
    obj = exact_file(out, OBJECT)
    if obj.stat().st_size < 16:
        raise ValueError("empty SAT production object")
    graph_dir = out / "obj/third_party/blink/renderer/core"
    if graph_dir.is_symlink() or not graph_dir.is_dir() or not graph_dir.resolve().is_relative_to(out.resolve()):
        raise ValueError("missing exact SAT production Ninja graph")
    # GN writes per-target .ninja includes. Restrict the scan to this GN component.
    hits = []
    for path in sorted(graph_dir.glob("*.ninja")):
        graph = exact_file(out, path.relative_to(out))
        if graph.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("unexpected SAT production graph size")
        data = graph.read_bytes()
        for line in re.sub(rb"\$\r?\n[ \t]*", b"", data).splitlines():
            if not line.startswith(b"build " + OBJECT.encode("ascii") + b":"):
                continue
            # First explicit input is the compilation unit. Match canonical path.
            parts = line.split()
            if len(parts) < 4 or parts[2] not in (b"cxx", b"cc"):
                # GN commonly uses a target-qualified C++ rule such as cxx_32.
                if len(parts) < 4 or not re.fullmatch(rb"[A-Za-z_0-9]*cxx[A-Za-z_0-9]*", parts[2]):
                    raise ValueError("not the expected direct C++ compile edge")
            source = (out / parts[3].decode("utf-8")).resolve()
            if source != (src / "third_party/blink/renderer/core/dom/document.cc").resolve():
                raise ValueError("compiled SAT TU is not the reviewed document.cc")
            hits.append((graph, sha(data), sha(line)))
    if len(hits) != 1:
        raise ValueError("exact SAT production source edge was not unique")
    graph, graph_hash, edge_hash = hits[0]
    return {"compile_target": OBJECT, "source_edge_verified": True,
            "ninja_graph": graph.relative_to(out).as_posix(),
            "ninja_graph_sha256": graph_hash, "ninja_edge_sha256": edge_hash,
            "object_sha256": sha(obj.read_bytes()), "object_bytes": obj.stat().st_size}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("src", type=Path)
    p.add_argument("--expected-pre", required=True)
    p.add_argument("--expected-post", required=True)
    p.add_argument("--expected-header", required=True)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    result = verify_source(a.src.resolve(strict=True), a.expected_pre, a.expected_post, a.expected_header)
    if a.out:
        result["native_source_object"] = graph_source_proof(a.src.resolve(strict=True), a.out.resolve(strict=True))
    print(json.dumps(result, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()

