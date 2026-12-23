#!/usr/bin/env python3
"""Supplement to stage_ubo_exact_asset_idb_trace: tagged transaction completion/abort.

Trace-only. Strict full-file SHA256 before/after, exact path and anchor checks.
Android ATrace numeric phase, allowlisted key category, locally generated ID.
No new reads, writes, copies, extra storage requests, or signed JS changes.
Only root agent should run on approved build source, no device access.
"""
from pathlib import Path
import argparse, hashlib, json

TARGETS=json.loads(r'''{"third_party/blink/renderer/modules/indexeddb/idb_request.cc":["25cc5ecb3665ababe4c5b3afb031fa4c36e04b7b1d5ba205bd4a06171c2fb61b","457403675deec9369c6c7a51b7f77eed22fab6847ec83d6877112a30476a5b6d",[["  sandium_ubo_cache_transaction_id_ = transaction_id;\n  TraceSandiumUboCache(\"Start\");","  sandium_ubo_cache_transaction_id_ = transaction_id;\n  if (kind > 1 && transaction_ && transaction_->IsReadOnly()) {\n    transaction_->TagSandiumUboCache();\n  }\n  TraceSandiumUboCache(\"Start\");"]]],"third_party/blink/renderer/modules/indexeddb/idb_transaction.h":["82c034f6316ab11b08c95fddbe2f42831cf622751a50f7534739cc197c0f7a02","9c0bead408936b1ae522b979e3efb7790a58ce8b3f3641081b89dc27d3f0830b",[["#include \"base/dcheck_is_on.h\"\n","#include \"base/dcheck_is_on.h\"\n#include \"build/build_config.h\"\n"],["  void RegisterRequest(IDBRequest*);\n","  void RegisterRequest(IDBRequest*);\n#if BUILDFLAG(IS_ANDROID)\n  void TagSandiumUboCache() { sandium_ubo_cache_trace_ = true; }\n#endif\n"],["  int64_t num_errors_handled_ = 0;\n","  int64_t num_errors_handled_ = 0;\n#if BUILDFLAG(IS_ANDROID)\n  bool sandium_ubo_cache_trace_ = false;\n#endif\n"]]],"third_party/blink/renderer/modules/indexeddb/idb_transaction.cc":["159802f99dbad5b01f208686d8687f56f920fe208b70b677f743560b6740cd56","12661f772eb06f0bdaeb168d246a9275a92c3bbb4340aa5002a2a4d042f4fc98",[["#include \"third_party/blink/renderer/platform/wtf/text/format.h\"\n","#include \"third_party/blink/renderer/platform/wtf/text/format.h\"\n#if BUILDFLAG(IS_ANDROID)\n#include <android/trace.h>\n#include <string>\n#endif\n"],["namespace blink {\n","namespace blink {\n\n#if BUILDFLAG(IS_ANDROID)\nnamespace {\nvoid TraceSandiumUboTransaction(bool tagged, int64_t txn, const char* phase) {\n  if (!tagged || txn <= 0 || !ATrace_isEnabled()) {\n    return;\n  }\n  const std::string label =\n      std::string(\"SandiumUbo.IDBT.\") + phase + \".\" + std::to_string(txn);\n  ATrace_beginSection(label.c_str());\n  ATrace_endSection();\n}\n}  // namespace\n#endif\n"],["void IDBTransaction::OnAbort(DOMException* error) {\n","void IDBTransaction::OnAbort(DOMException* error) {\n#if BUILDFLAG(IS_ANDROID)\n  TraceSandiumUboTransaction(sandium_ubo_cache_trace_, id_, \"Abort\");\n#endif\n"],["  DispatchEvent(*Event::Create(event_type_names::kComplete));\n","#if BUILDFLAG(IS_ANDROID)\n  TraceSandiumUboTransaction(sandium_ubo_cache_trace_, id_, \"Complete\");\n#endif\n  DispatchEvent(*Event::Create(event_type_names::kComplete));\n"]]]}''')

def sha(data): return hashlib.sha256(data).hexdigest()

def transform(name, data):
    expected, post, edits = TARGETS[name]
    if sha(data)!=expected:
        raise ValueError(f"Unexpected exact source {name}: {sha(data)}")
    for before, after in edits:
        before, after=before.encode('utf-8'),after.encode('utf-8')
        if data.count(before)!=1: raise ValueError(f"Unexpected anchor {name}")
        data=data.replace(before,after,1)
    if sha(data)!=post: raise ValueError(f"Unexpected postimage {name}: {sha(data)}")
    return data

def main(src,check=False):
    src=src.resolve(strict=True)
    staged=[]
    for name in TARGETS:
        p=src/name
        if p.is_symlink() or not p.is_file() or p.resolve(strict=True).relative_to(src)!=Path(name):
            raise ValueError(f"Unexpected path {name}")
        raw=p.read_bytes()
        new=transform(name,raw)
        staged.append((p,new))
        if check:
            try: transform(name,raw+b'\n')
            except ValueError: pass
            else: raise AssertionError('accepted wrong source')
        print('SANDIUM_UBO_IDB_TXN_FINISH_TRACE',name,sha(raw),sha(new),'check' if check else 'staged',flush=True)
    if not check:
        for p,data in staged: p.write_bytes(data)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--src',type=Path,required=True)
    ap.add_argument('--check',action='store_true')
    args=ap.parse_args();main(args.src,args.check)

