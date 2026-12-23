"""Exact independently verified private dynamic category diagnostic stage."""
from pathlib import Path
import argparse,hashlib,json
REG='base/trace_event/builtin_categories.h'
REG_SHA='be0f6e2ca61218eba67761736ab372a460a575dd4c38cff66a885d4b63aecef3'
def sha(x):return hashlib.sha256(x).hexdigest()
TARGETS={'third_party/blink/renderer/modules/indexeddb/idb_request.cc': ['457403675deec9369c6c7a51b7f77eed22fab6847ec83d6877112a30476a5b6d', 'fd6f36e2f10228fc87f0d203138782e49126ed1ced9a20f29593259a328c65b0', [('#include <string>\n', '#include <string>\n#include <string_view>\n'), ('#include "base/trace_event/trace_id_helper.h"\n', '#include "base/trace_event/trace_id_helper.h"\n#include "base/trace_event/typed_macros.h"\n'), ('bool IDBRequest::SandiumUboCacheTraceEnabled() {\n  return ATrace_isEnabled();\n}', 'bool IDBRequest::SandiumUboCacheTraceEnabled() {\n  const perfetto::DynamicCategory sandium_numeric_category_1("disabled-by-default-sandium_ubo_idb_numeric");\n  return ATrace_isEnabled() || TRACE_EVENT_CATEGORY_ENABLED(\n      sandium_numeric_category_1);\n}'), ('  if (!ATrace_isEnabled() || !context || sandium_ubo_cache_kind_ ||\n      kind == 0 || kind > 11 || transaction_id <= 0 || !metrics_.id_ ||\n      context->Url().GetString() !=\n          "chrome-extension://fkgkibajhfbepljeaefdnfnegdcjomkh/background.html") {\n    return;\n  }\n  sandium_ubo_cache_kind_ = kind;', '  if (!SandiumUboCacheTraceEnabled() || !context ||\n      kind == 0 || kind > 11 ||\n      context->Url().GetString() !=\n          "chrome-extension://fkgkibajhfbepljeaefdnfnegdcjomkh/background.html") {\n    return;\n  }\n  // Private category is an alternate transport, not a broader admission.\n  // This witness observes whether the exact trusted-background/known-key\n  // request reached Tag, even when its request identity cannot be admitted.\n  const perfetto::DynamicCategory sandium_numeric_category_2("disabled-by-default-sandium_ubo_idb_numeric");\n  TRACE_EVENT_INSTANT(sandium_numeric_category_2,\n                      "SandiumUbo.IDBRAdmission", "kind", kind,\n                      "txn", transaction_id,\n                      "metrics_valid", static_cast<unsigned>(metrics_.id_ != 0),\n                      "already_tagged", static_cast<unsigned>(sandium_ubo_cache_kind_ != 0));\n  if (sandium_ubo_cache_kind_ || transaction_id <= 0 || !metrics_.id_) {\n    return;\n  }\n  sandium_ubo_cache_kind_ = kind;'), ('  if (!sandium_ubo_cache_kind_ || !ATrace_isEnabled()) {\n    return;\n  }\n  // Only constant phase/kind and locally generated numeric IDs leave Blink.\n  const std::string label = std::string("SandiumUbo.IDBR.") + phase + "." +\n      std::to_string(sandium_ubo_cache_kind_) + "." +\n      std::to_string(sandium_ubo_cache_transaction_id_) + "." +\n      std::to_string(metrics_.id_);\n  ATrace_beginSection(label.c_str());\n  ATrace_endSection();', '  if (!sandium_ubo_cache_kind_ || !SandiumUboCacheTraceEnabled()) {\n    return;\n  }\n  unsigned phase_id = 0;\n  const std::string_view phase_name(phase);\n  if (phase_name == "Start") {\n    phase_id = 1;\n  } else if (phase_name == "ToV8Begin") {\n    phase_id = 2;\n  } else if (phase_name == "ToV8End") {\n    phase_id = 3;\n  } else if (phase_name == "ResponseError") {\n    phase_id = 4;\n  } else if (phase_name == "ResponseEmpty") {\n    phase_id = 5;\n  } else if (phase_name == "ResponseValue") {\n    phase_id = 6;\n  } else if (phase_name == "Success") {\n    phase_id = 7;\n  } else if (phase_name == "Error") {\n    phase_id = 8;\n  } else if (phase_name == "Blocked") {\n    phase_id = 9;\n  } else if (phase_name == "Upgrade") {\n    phase_id = 10;\n  } else if (phase_name == "FactorySend") {\n    phase_id = 11;\n  } else if (phase_name == "BlobStart") {\n    phase_id = 12;\n  } else if (phase_name == "BlobDone") {\n    phase_id = 13;\n  } else if (phase_name == "BlobError") {\n    phase_id = 14;\n  }\n  if (phase_id == 0) {\n    return;\n  }\n  // No dynamic event names, origin strings, keys or values in TrackEvent.\n  const perfetto::DynamicCategory sandium_numeric_category_3("disabled-by-default-sandium_ubo_idb_numeric");\n  TRACE_EVENT_INSTANT(sandium_numeric_category_3,\n                      "SandiumUbo.IDBR", "phase", phase_id,\n                      "kind", sandium_ubo_cache_kind_,\n                      "txn", sandium_ubo_cache_transaction_id_,\n                      "req", metrics_.id_);\n  if (ATrace_isEnabled()) {\n    // Preserve prior fixed numeric ATrace output where available.\n    const std::string label = std::string("SandiumUbo.IDBR.") + phase + "." +\n        std::to_string(sandium_ubo_cache_kind_) + "." +\n        std::to_string(sandium_ubo_cache_transaction_id_) + "." +\n        std::to_string(metrics_.id_);\n    ATrace_beginSection(label.c_str());\n    ATrace_endSection();\n  }')]], 'third_party/blink/renderer/modules/indexeddb/idb_transaction.cc': ['12661f772eb06f0bdaeb168d246a9275a92c3bbb4340aa5002a2a4d042f4fc98', '541a07783823f975414daac54be296da2d94a8a2303ac686bc9be7e4766ae931', [('#include <string>\n#endif', '#include <string>\n#include <string_view>\n#include "base/trace_event/typed_macros.h"\n#endif'), ('  if (!tagged || txn <= 0 || !ATrace_isEnabled()) {\n    return;\n  }\n  const std::string label =\n      std::string("SandiumUbo.IDBT.") + phase + "." + std::to_string(txn);\n  ATrace_beginSection(label.c_str());\n  ATrace_endSection();', '  if (!tagged || txn <= 0) {\n    return;\n  }\n  const std::string_view phase_name(phase);\n  const unsigned phase_id = phase_name == "Complete" ? 1u :\n                            phase_name == "Abort" ? 2u : 0u;\n  if (phase_id == 0) {\n    return;\n  }\n  const perfetto::DynamicCategory sandium_numeric_category_1("disabled-by-default-sandium_ubo_idb_numeric");\n  TRACE_EVENT_INSTANT(sandium_numeric_category_1,\n                      "SandiumUbo.IDBT", "phase", phase_id, "txn", txn);\n  if (ATrace_isEnabled()) {\n    const std::string label =\n        std::string("SandiumUbo.IDBT.") + phase + "." + std::to_string(txn);\n    ATrace_beginSection(label.c_str());\n    ATrace_endSection();\n  }')]]}

def transform(rel,raw):
 pre,post,edits=TARGETS[rel]
 if sha(raw)!=pre:raise ValueError("Exact source preimage mismatch "+rel)
 out=raw
 for a,b in edits:
  a,b=a.encode(),b.encode()
  if out.count(a)!=1:raise ValueError("Source anchor drift "+rel)
  out=out.replace(a,b,1)
 if sha(out)!=post:raise ValueError("Exact source postimage mismatch "+rel)
 restore=out
 for a,b in reversed(edits):
  if restore.count(b.encode())!=1:raise ValueError("Reverse anchor drift "+rel)
  restore=restore.replace(b.encode(),a.encode(),1)
 if restore!=raw:raise ValueError("Non-reversible source transform "+rel)
 return out
def main():
 a=argparse.ArgumentParser();a.add_argument("--src",type=Path,required=True);a.add_argument("--check",action="store_true");a.add_argument("--apply",action="store_true");a.add_argument("--crx",type=Path);q=a.parse_args(); assert not(q.apply and q.check)
 r=q.src.resolve(strict=True);reg=r/REG
 if reg.is_symlink() or not reg.is_file() or sha(reg.read_bytes())!=REG_SHA:raise ValueError("Private registry must remain untouched")
 out=[]
 for rel in TARGETS:
  p=r/rel
  if p.is_symlink() or p.resolve(strict=True).relative_to(r)!=Path(rel):raise ValueError("Wrong source path")
  before=p.read_bytes();after=transform(rel,before)
  try:transform(rel,after)
  except ValueError:pass
  else:raise AssertionError("Reapply accepted")
  out.append((p,after));print(rel,sha(before),sha(after),flush=True)
 if not q.check:
  for p,after in out:p.write_bytes(after)

if __name__=="__main__":main()
