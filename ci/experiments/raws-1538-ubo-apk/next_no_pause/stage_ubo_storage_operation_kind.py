#!/usr/bin/env python3
"""Trace-only exact pinned uBO local-storage operation attribution.

Keep original backend scheduling, task bodies, callbacks and order. Only
post-site source locations and a bounded fixed numeric entry counter change;
never record extension IDs in traces, keys, values, URLs or profile paths.
"""
from pathlib import Path
import argparse, hashlib

CC=Path("extensions/browser/api/storage/storage_frontend.cc")
PIN=Path("extensions/browser/raws_pinned_ubo.h")
PRE="92a5d185a46167ae144e065a191182f36e487a661b53f65b770c5a1e49c8445d"
PIN_SHA="504738ffc9c04a764d4224dc09d0232018c6ac72f07739656a819ed063782b7e"
POST="07956edbbed4f3d4703212403db7d9b3312b0be6542f2a32056904a4c5cbc3a2"
ANCHOR='''void SandiumRunStorageTaskWithEntryMarker(base::OnceClosure entry,
                                         base::OnceClosure task) {
'''
HELPER='''// Diagnostic kind only, bounded on the browser UI thread. The existing
// RunWithStorageImpl posts the exact same backend task; the optional hook
// executes immediately before that task on its existing backend sequence.
enum class SandiumUboStorageOp {
  kGetKeys = 1,
  kGetBytes = 2,
  kSet = 3,
  kRemove = 4,
  kClear = 5,
};

base::OnceClosure MaybePinnedUboStorageOp(
    [[maybe_unused]] content::BrowserContext* context,
    [[maybe_unused]] const Extension* extension,
    [[maybe_unused]] StorageAreaNamespace area,
    [[maybe_unused]] SandiumUboStorageOp op) {
#if BUILDFLAG(IS_ANDROID) && __ANDROID_API__ >= 29
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  if (!ATrace_isEnabled() || !context || context->IsOffTheRecord() ||
      area != StorageAreaNamespace::kLocal || !extension ||
      !extension->is_extension() || extension->manifest_version() != 2 ||
      extension->id() != raws_pinned_ubo::kExtensionId ||
      extension->version().GetString() != raws_pinned_ubo::kVersion ||
      extension->public_key() != raws_pinned_ubo::kSigningPublicKey) {
    return {};
  }
  const auto* registry = ExtensionRegistry::Get(context);
  if (!registry || !registry->enabled_extensions().Contains(extension->id())) {
    return {};
  }
  static int remaining = 32;
  if (remaining == 0) {
    return {};
  }
  --remaining;
  return base::BindOnce(
      [](SandiumUboStorageOp kind) {
        if (ATrace_isEnabled()) {
          ATrace_setCounter("SandiumUbo.Storage.OperationKind",
                            static_cast<int>(kind));
        }
      },
      op);
#else
  return {};
#endif
}

'''

GETKEYS='''  RunWithStorage(
      extension, settings_namespace,
      base::BindOnce(&GetKeysWithValueStore, storage_area, std::move(test)));
'''
GETBYTES='''  RunWithStorage(extension, settings_namespace,
                 base::BindOnce(&GetBytesInUseWithValueStore, std::move(keys),
                                std::move(callback)));
'''
SET='''  RunWithStorage(
      extension, settings_namespace,
      base::BindOnce(&SetWithValueStore, storage_area, std::move(values),
                     base::BindOnce(&StorageFrontend::OnWriteFinished,
                                    weak_factory_.GetWeakPtr(), extension->id(),
                                    storage_area, std::move(callback))));
'''
REMOVE='''  RunWithStorage(
      extension, settings_namespace,
      base::BindOnce(&RemoveWithValueStore, storage_area, keys,
                     base::BindOnce(&StorageFrontend::OnWriteFinished,
                                    weak_factory_.GetWeakPtr(), extension->id(),
                                    storage_area, std::move(callback))));
'''
CLEAR='''  RunWithStorage(
      extension, settings_namespace,
      base::BindOnce(&ClearWithValueStore, storage_area,
                     base::BindOnce(&StorageFrontend::OnWriteFinished,
                                    weak_factory_.GetWeakPtr(), extension->id(),
                                    storage_area, std::move(callback))));
'''
def change(old,kind):
    assert old.endswith(");\n")
    out=old.replace("RunWithStorage(", "RunWithStorageImpl(",1)[:-3]
    return out + ''',
      MaybePinnedUboStorageOp(browser_context_, extension.get(), storage_area,
                              SandiumUboStorageOp::k%s),
      FROM_HERE);
''' % kind

EDITS=[(ANCHOR, HELPER+ANCHOR)]
for old,kind in [(GETKEYS,"GetKeys"),(GETBYTES,"GetBytes"),(SET,"Set"),(REMOVE,"Remove"),(CLEAR,"Clear")]:
    EDITS.append((old,change(old,kind)))

def sha(raw): return hashlib.sha256(raw).hexdigest()
def once(s,a,b):
    if s.count(a)!=1: raise ValueError("Unexpected exact anchor "+a[:90])
    return s.replace(a,b,1)
def transform(raw,check_post=True):
    if sha(raw)!=PRE: raise ValueError("Unexpected existing storage preimage "+sha(raw))
    original=raw.decode("utf-8")
    out=original
    for a,b in EDITS: out=once(out,a,b)
    reverse=out
    for a,b in reversed(EDITS): reverse=once(reverse,b,a)
    if reverse!=original: raise ValueError("Change outside anchored edits")
    # Same existing single dispatcher and post, with same callback body.
    assert out.count("GetBackendTaskRunner()->PostTask(posted_from, std::move(task));")==1
    assert out.count("std::move(entry).Run();\n  std::move(task).Run();")==1
    assert out.count('ATrace_setCounter("SandiumUbo.Storage.OperationKind",')==1
    payload=out.encode("utf-8")
    if check_post and sha(payload)!=POST: raise ValueError("Unexpected postimage "+sha(payload))
    return payload
def stage(root,check=False):
    for rel,expected in ((CC,PRE),(PIN,PIN_SHA)):
        f=root/rel
        if f.is_symlink() or not f.is_file() or sha(f.read_bytes())!=expected:
            raise ValueError("Unexpected source "+str(rel))
    p=root/CC
    raw=transform(p.read_bytes())
    if not check: p.write_bytes(raw)
    print("SANDIUM_PINNED_UBO_STORAGE_KIND_WITNESS_READY=1",PRE,sha(raw),flush=True)

def model(tracing=True, context=True, otr=False, local=True, ext=True,
          mv2=True, pinid=True, version=True, key=True, enabled=True, remaining=32):
    return all((tracing,context,local,ext,mv2,pinid,version,key,enabled,remaining>0)) and not otr

def selftest():
    assert model() and not model(otr=True) and not model(remaining=0)
    for flag in ("tracing","context","local","ext","mv2","pinid","version","key","enabled"):
        assert not model(**{flag:False})
    for index,(a,b) in enumerate(EDITS[1:],1):
        assert a.count("RunWithStorage(")==1 and b.count("RunWithStorageImpl(")==1
        assert b.count("MaybePinnedUboStorageOp(")==1
        assert b.count("FROM_HERE")==1
        body=a.split("RunWithStorage(",1)[1][:-3]
        assert b.split("RunWithStorageImpl(",1)[1].startswith(body)
    print("PASS operation marker exact identity/context/trace/bound + five unchanged callback argument sequences")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path,nargs="?")
    p.add_argument("--check",action="store_true")
    p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test:selftest()
    else:
        if a.root is None:p.error("root required")
        stage(a.root,a.check)
