#!/usr/bin/env python3
"""Exact #1940 diagnostic-only alternate renderer private TrackEvent transport.
No filtering, cache settings, data, signed package, network or startup gate changes.
Run after both #1940 asset/transaction trace stages. Only a private disabled-by-default
category records numeric markers. System Perfetto integration must be temporarily
opted in using stock browser flag; this stage does not change defaults or flags.
"""
from pathlib import Path
import argparse,hashlib,json
TARGETS=json.loads(r'''{"base/trace_event/builtin_categories.h":["be0f6e2ca61218eba67761736ab372a460a575dd4c38cff66a885d4b63aecef3","a2dbdfd08dcca8453e0d8405554618ce980d71039cafe7862df46a0f4ec97a8e",[["    perfetto::Category(TRACE_DISABLED_BY_DEFAULT(\"sequence_manager\"))\n        .SetTags(\"slow\"),","    perfetto::Category(TRACE_DISABLED_BY_DEFAULT(\"sandium_ubo_idb_numeric\"))\n        .SetTags(\"slow\"),\n    perfetto::Category(TRACE_DISABLED_BY_DEFAULT(\"sequence_manager\"))\n        .SetTags(\"slow\"),"]]],"third_party/blink/renderer/modules/indexeddb/idb_request.cc":["457403675deec9369c6c7a51b7f77eed22fab6847ec83d6877112a30476a5b6d","bea4107763cb577f8cf4ae59e793736cd6eedbde128bdaa7eb345d0c0e7e7dee",[["#include <string>\n","#include <string>\n#include <string_view>\n"],["#include \"base/trace_event/trace_id_helper.h\"\n","#include \"base/trace_event/trace_id_helper.h\"\n#include \"base/trace_event/typed_macros.h\"\n"],["bool IDBRequest::SandiumUboCacheTraceEnabled() {\n  return ATrace_isEnabled();\n}","bool IDBRequest::SandiumUboCacheTraceEnabled() {\n  return ATrace_isEnabled() || TRACE_EVENT_CATEGORY_ENABLED(\n      TRACE_DISABLED_BY_DEFAULT(\"sandium_ubo_idb_numeric\"));\n}"],["  if (!ATrace_isEnabled() || !context || sandium_ubo_cache_kind_ ||\n      kind == 0 || kind > 11 || transaction_id <= 0 || !metrics_.id_ ||\n      context->Url().GetString() !=\n          \"chrome-extension://fkgkibajhfbepljeaefdnfnegdcjomkh/background.html\") {\n    return;\n  }\n  sandium_ubo_cache_kind_ = kind;","  if (!SandiumUboCacheTraceEnabled() || !context ||\n      kind == 0 || kind > 11 ||\n      context->Url().GetString() !=\n          \"chrome-extension://fkgkibajhfbepljeaefdnfnegdcjomkh/background.html\") {\n    return;\n  }\n  // Private category is an alternate transport, not a broader admission.\n  // This witness observes whether the exact trusted-background/known-key\n  // request reached Tag, even when its request identity cannot be admitted.\n  TRACE_EVENT_INSTANT(TRACE_DISABLED_BY_DEFAULT(\"sandium_ubo_idb_numeric\"),\n                      \"SandiumUbo.IDBRAdmission\", \"kind\", kind,\n                      \"txn\", transaction_id,\n                      \"metrics_valid\", static_cast<unsigned>(metrics_.id_ != 0),\n                      \"already_tagged\", static_cast<unsigned>(sandium_ubo_cache_kind_ != 0));\n  if (sandium_ubo_cache_kind_ || transaction_id <= 0 || !metrics_.id_) {\n    return;\n  }\n  sandium_ubo_cache_kind_ = kind;"],["  if (!sandium_ubo_cache_kind_ || !ATrace_isEnabled()) {\n    return;\n  }\n  // Only constant phase/kind and locally generated numeric IDs leave Blink.\n  const std::string label = std::string(\"SandiumUbo.IDBR.\") + phase + \".\" +\n      std::to_string(sandium_ubo_cache_kind_) + \".\" +\n      std::to_string(sandium_ubo_cache_transaction_id_) + \".\" +\n      std::to_string(metrics_.id_);\n  ATrace_beginSection(label.c_str());\n  ATrace_endSection();","  if (!sandium_ubo_cache_kind_ || !SandiumUboCacheTraceEnabled()) {\n    return;\n  }\n  unsigned phase_id = 0;\n  const std::string_view phase_name(phase);\n  if (phase_name == \"Start\") {\n    phase_id = 1;\n  } else if (phase_name == \"ToV8Begin\") {\n    phase_id = 2;\n  } else if (phase_name == \"ToV8End\") {\n    phase_id = 3;\n  } else if (phase_name == \"ResponseError\") {\n    phase_id = 4;\n  } else if (phase_name == \"ResponseEmpty\") {\n    phase_id = 5;\n  } else if (phase_name == \"ResponseValue\") {\n    phase_id = 6;\n  } else if (phase_name == \"Success\") {\n    phase_id = 7;\n  } else if (phase_name == \"Error\") {\n    phase_id = 8;\n  } else if (phase_name == \"Blocked\") {\n    phase_id = 9;\n  } else if (phase_name == \"Upgrade\") {\n    phase_id = 10;\n  } else if (phase_name == \"FactorySend\") {\n    phase_id = 11;\n  } else if (phase_name == \"BlobStart\") {\n    phase_id = 12;\n  } else if (phase_name == \"BlobDone\") {\n    phase_id = 13;\n  } else if (phase_name == \"BlobError\") {\n    phase_id = 14;\n  }\n  if (phase_id == 0) {\n    return;\n  }\n  // No dynamic event names, origin strings, keys or values in TrackEvent.\n  TRACE_EVENT_INSTANT(TRACE_DISABLED_BY_DEFAULT(\"sandium_ubo_idb_numeric\"),\n                      \"SandiumUbo.IDBR\", \"phase\", phase_id,\n                      \"kind\", sandium_ubo_cache_kind_,\n                      \"txn\", sandium_ubo_cache_transaction_id_,\n                      \"req\", metrics_.id_);\n  if (ATrace_isEnabled()) {\n    // Preserve prior fixed numeric ATrace output where available.\n    const std::string label = std::string(\"SandiumUbo.IDBR.\") + phase + \".\" +\n        std::to_string(sandium_ubo_cache_kind_) + \".\" +\n        std::to_string(sandium_ubo_cache_transaction_id_) + \".\" +\n        std::to_string(metrics_.id_);\n    ATrace_beginSection(label.c_str());\n    ATrace_endSection();\n  }"]]],"third_party/blink/renderer/modules/indexeddb/idb_transaction.cc":["12661f772eb06f0bdaeb168d246a9275a92c3bbb4340aa5002a2a4d042f4fc98","c8a83e6ad33148ac46aa70363c5e089f25aec7f3c8cc3ebe03146a0abfea0b8a",[["#include <string>\n#endif","#include <string>\n#include <string_view>\n#include \"base/trace_event/typed_macros.h\"\n#endif"],["  if (!tagged || txn <= 0 || !ATrace_isEnabled()) {\n    return;\n  }\n  const std::string label =\n      std::string(\"SandiumUbo.IDBT.\") + phase + \".\" + std::to_string(txn);\n  ATrace_beginSection(label.c_str());\n  ATrace_endSection();","  if (!tagged || txn <= 0) {\n    return;\n  }\n  const std::string_view phase_name(phase);\n  const unsigned phase_id = phase_name == \"Complete\" ? 1u :\n                            phase_name == \"Abort\" ? 2u : 0u;\n  if (phase_id == 0) {\n    return;\n  }\n  TRACE_EVENT_INSTANT(TRACE_DISABLED_BY_DEFAULT(\"sandium_ubo_idb_numeric\"),\n                      \"SandiumUbo.IDBT\", \"phase\", phase_id, \"txn\", txn);\n  if (ATrace_isEnabled()) {\n    const std::string label =\n        std::string(\"SandiumUbo.IDBT.\") + phase + \".\" + std::to_string(txn);\n    ATrace_beginSection(label.c_str());\n    ATrace_endSection();\n  }"]]]}''')
def sha(d):return hashlib.sha256(d).hexdigest()
def transform(rel,raw):
    pre,post,edits=TARGETS[rel]
    if sha(raw)!=pre:raise ValueError('Wrong exact preimage '+rel)
    new=raw
    for a,b in edits:
        a,b=a.encode(),b.encode()
        if new.count(a)!=1:raise ValueError('Wrong exact anchor '+rel)
        new=new.replace(a,b,1)
    if sha(new)!=post:raise ValueError('Wrong exact postimage '+rel)
    reverse=new
    for a,b in reversed(edits):
        if reverse.count(b.encode())!=1:raise ValueError('Wrong exact reverse anchor '+rel)
        reverse=reverse.replace(b.encode(),a.encode(),1)
    if reverse!=raw:raise ValueError('Non-reversible delta '+rel)
    return new

def main(src,check=False):
    src=src.resolve(strict=True);out=[]
    for rel in TARGETS:
        p=src/rel
        if p.is_symlink() or not p.is_file() or p.resolve(strict=True).relative_to(src)!=Path(rel):raise ValueError('Wrong path '+rel)
        raw=p.read_bytes();new=transform(rel,raw);out.append((p,new))
        if check:
            try: transform(rel,raw+b'\n')
            except ValueError: pass
            else:raise AssertionError('accepted wrong source')
        print('SANDIUM_UBO_PRIVATE_IDB_TRACEEVENT',rel,sha(raw),sha(new),'check' if check else 'staged',flush=True)
    if not check:
        for p,new in out:p.write_bytes(new)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--src',type=Path,required=True);p.add_argument('--check',action='store_true');a=p.parse_args();main(a.src,a.check)
