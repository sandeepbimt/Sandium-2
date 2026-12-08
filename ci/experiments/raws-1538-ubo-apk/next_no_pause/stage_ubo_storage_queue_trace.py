#!/usr/bin/env python3
"""Pinned Android ATrace over existing selected uBO storage.get boundaries."""
import argparse
from hashlib import sha256
from pathlib import Path

# Exact pinned Chromium revision 52bdd21723d5db0c9ab11716d38feac74828cf84.
CC = Path('extensions/browser/api/storage/storage_frontend.cc')
HH = Path('extensions/browser/api/storage/storage_frontend.h')
PUB = Path('extensions/browser/raws_pinned_ubo.h')
PREIMAGES = {
    CC: '4f76bbbf7820b0ccb1e4f70564225dad2f2db342df71e408c2a1c46c445850b2',
    HH: 'd68f4bb745116cbcf3374ca7192afd97b7b52dd67b48f233cb89f541f8cc4955',
}
ANDROID = '#if BUILDFLAG(IS_ANDROID) && __ANDROID_API__ >= 29'
DEPS = ANDROID + """
#include <android/trace.h>

#include "extensions/browser/raws_pinned_ubo.h"
#include "extensions/common/extension.h"
#endif

"""
HELP = """// Owns only static ATrace strings and a request-local cookie. The operation
// transitions one-way from Browser UI to the existing backend and back to UI.
// References may be discarded with either queued callback during teardown.
class SandiumUboStorageTrace
    : public base::RefCountedThreadSafe<SandiumUboStorageTrace> {
 public:
  static scoped_refptr<SandiumUboStorageTrace> MaybeBegin(
      [[maybe_unused]] content::BrowserContext* context,
      [[maybe_unused]] const Extension* extension,
      [[maybe_unused]] StorageAreaNamespace area,
      [[maybe_unused]] const std::optional<std::vector<std::string>>& keys) {
""" + ANDROID + """
    DCHECK_CURRENTLY_ON(BrowserThread::UI);
    if (!ATrace_isEnabled() || !context || context->IsOffTheRecord() ||
        !extension || extension->id() != raws_pinned_ubo::kExtensionId ||
        extension->manifest_version() != 2 ||
        extension->version().GetString() != raws_pinned_ubo::kVersion ||
        extension->public_key() != raws_pinned_ubo::kSigningPublicKey) {
      return nullptr;
    }
    const auto* registry = ExtensionRegistry::Get(context);
    if (!registry || !registry->enabled_extensions().Contains(extension->id())) {
      return nullptr;
    }
    Kind kind;
    if (area == StorageAreaNamespace::kLocal) {
      kind = keys && keys->size() == 1 && keys->front() == "cachedManagedStorage"
                 ? Kind::kAdminCache
                 : Kind::kLocal;
    } else if (area == StorageAreaNamespace::kManaged) {
      kind = Kind::kManaged;
    } else {
      return nullptr;
    }
    // Called only on UI; no global scheduling or storage state is modified.
    static int next_cookie = 0;
    if (next_cookie < 32) {
      return base::WrapRefCounted(
          new SandiumUboStorageTrace(kind, ++next_cookie));
    }
#endif
    return nullptr;
  }

  void OnBackendTaskEntry() { Transition(Phase::kStoreAccess); }
  void OnValueStoreReady() { Transition(Phase::kStoreGet); }
  void OnStoreGetComplete() { Transition(Phase::kBackendFinalize); }
  void OnReplyPost() { Transition(Phase::kReplyQueue); }
  void OnUiReply() { Transition(Phase::kComplete); }

 private:
  friend class base::RefCountedThreadSafe<SandiumUboStorageTrace>;
  enum class Kind { kAdminCache, kLocal, kManaged };
  enum class Phase {
    kBackendQueue,
    kStoreAccess,
    kStoreGet,
    kBackendFinalize,
    kReplyQueue,
    kComplete,
  };

  SandiumUboStorageTrace(Kind kind, int cookie)
      : kind_(kind), cookie_(cookie) {
    Begin(RoundTripLabel());
    Begin(PhaseLabel(phase_));
  }

  ~SandiumUboStorageTrace() {
    if (phase_ != Phase::kComplete) {
      End(PhaseLabel(phase_));
      End(RoundTripLabel());
""" + ANDROID + """
      // Distinguish cleanup from a real reply. No success/failure data.
      if (ATrace_isEnabled()) {
        ATrace_beginSection("SandiumUbo.Storage.CancelledTrace");
        ATrace_endSection();
      }
#endif
    }
  }

  void Transition(Phase next) {
    End(PhaseLabel(phase_));
    phase_ = next;
    if (phase_ == Phase::kComplete) {
      End(RoundTripLabel());
    } else {
      Begin(PhaseLabel(phase_));
    }
  }

  void Begin([[maybe_unused]] const char* label) const {
""" + ANDROID + """
    ATrace_beginAsyncSection(label, cookie_);
#endif
  }
  void End([[maybe_unused]] const char* label) const {
""" + ANDROID + """
    ATrace_endAsyncSection(label, cookie_);
#endif
  }

  const char* RoundTripLabel() const {
    switch (kind_) {
      case Kind::kAdminCache:
        return "SandiumUbo.StorageAdminCache.RoundTrip";
      case Kind::kLocal:
        return "SandiumUbo.StorageLocal.RoundTrip";
      case Kind::kManaged:
        return "SandiumUbo.StorageManaged.RoundTrip";
    }
    return "SandiumUbo.Storage.Unclassified";
  }

  const char* PhaseLabel(Phase phase) const {
    switch (phase) {
      case Phase::kBackendQueue:
        return "SandiumUbo.Storage.BackendQueue";
      case Phase::kStoreAccess:
        return "SandiumUbo.Storage.StoreAccessWait";
      case Phase::kStoreGet:
        return "SandiumUbo.Storage.ValueStoreGet";
      case Phase::kBackendFinalize:
        return "SandiumUbo.Storage.BackendFinalize";
      case Phase::kReplyQueue:
        return "SandiumUbo.Storage.UiReplyQueue";
      case Phase::kComplete:
        return "SandiumUbo.Storage.Completed";
    }
    return "SandiumUbo.Storage.Unclassified";
  }

  const Kind kind_;
  [[maybe_unused]] const int cookie_;
  Phase phase_ = Phase::kBackendQueue;
};

"""
GET_OLD = """void GetWithValueStore(
    StorageAreaNamespace storage_area,
    std::optional<std::vector<std::string>> keys,
    base::OnceCallback<void(ValueStore::ReadResult)> callback,
    ValueStore* store) {
  ValueStore::ReadResult result =
      keys.has_value() ? store->Get(keys.value()) : store->Get();
  LogLocalErrorOrRestore(StorageFrontend::ExtensionsDatabaseOperation::kGet,
                         result.status(), storage_area);

  content::GetUIThreadTaskRunner({})->PostTask(
      FROM_HERE, base::BindOnce(std::move(callback), std::move(result)));
}
"""
GET_NEW = """void GetWithValueStore(
    StorageAreaNamespace storage_area,
    std::optional<std::vector<std::string>> keys,
    base::OnceCallback<void(ValueStore::ReadResult)> callback,
    scoped_refptr<SandiumUboStorageTrace> trace,
    ValueStore* store) {
  if (trace) {
    trace->OnValueStoreReady();
  }
  ValueStore::ReadResult result =
      keys.has_value() ? store->Get(keys.value()) : store->Get();
  if (trace) {
    trace->OnStoreGetComplete();
  }
  LogLocalErrorOrRestore(StorageFrontend::ExtensionsDatabaseOperation::kGet,
                         result.status(), storage_area);

  if (trace) {
    trace->OnReplyPost();
    callback = base::BindOnce(
        [](scoped_refptr<SandiumUboStorageTrace> owned_trace,
           base::OnceCallback<void(ValueStore::ReadResult)> done,
           ValueStore::ReadResult read_result) {
          owned_trace->OnUiReply();
          std::move(done).Run(std::move(read_result));
        },
        std::move(trace), std::move(callback));
  }
  content::GetUIThreadTaskRunner({})->PostTask(
      FROM_HERE, base::BindOnce(std::move(callback), std::move(result)));
}
"""
CALL_OLD = """  RunWithStorage(
      extension, settings_namespace,
      base::BindOnce(&GetWithValueStore, storage_area, std::move(keys),
                     base::BindOnce(&StorageFrontend::OnReadFinished,
                                    weak_factory_.GetWeakPtr(), extension->id(),
                                    storage_area, std::move(callback))));
"""
CALL_NEW = """  auto trace = SandiumUboStorageTrace::MaybeBegin(
      browser_context_, extension.get(), storage_area, keys);
  base::OnceClosure on_backend_task_entry;
  if (trace) {
    on_backend_task_entry =
        base::BindOnce(&SandiumUboStorageTrace::OnBackendTaskEntry, trace);
  }

  RunWithStorageImpl(
      extension, settings_namespace,
      base::BindOnce(&GetWithValueStore, storage_area, std::move(keys),
                     base::BindOnce(&StorageFrontend::OnReadFinished,
                                    weak_factory_.GetWeakPtr(), extension->id(),
                                    storage_area, std::move(callback)),
                     std::move(trace)),
      std::move(on_backend_task_entry), FROM_HERE);
"""
IMPL_OLD = """void StorageFrontend::RunWithStorage(
    scoped_refptr<const Extension> extension,
    settings_namespace::Namespace settings_namespace,
    ValueStoreCache::StorageCallback callback) {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  CHECK(extension.get());

  ValueStoreCache* cache = caches_[settings_namespace];
  CHECK(cache);

  GetBackendTaskRunner()->PostTask(
      FROM_HERE,
      base::BindOnce(&ValueStoreCache::RunWithValueStoreForExtension,
                     base::Unretained(cache), std::move(callback), extension));
}
"""
HELP_CALLBACK = """void SandiumRunStorageTaskWithEntryMarker(base::OnceClosure entry,
                                         base::OnceClosure task) {
  std::move(entry).Run();
  std::move(task).Run();
}

"""
IMPL_NEW = """void StorageFrontend::RunWithStorage(
    scoped_refptr<const Extension> extension,
    settings_namespace::Namespace settings_namespace,
    ValueStoreCache::StorageCallback callback) {
  RunWithStorageImpl(std::move(extension), settings_namespace,
                     std::move(callback), {}, FROM_HERE);
}

void StorageFrontend::RunWithStorageImpl(
    scoped_refptr<const Extension> extension,
    settings_namespace::Namespace settings_namespace,
    ValueStoreCache::StorageCallback callback,
    base::OnceClosure on_backend_task_entry,
    const base::Location& posted_from) {
  DCHECK_CURRENTLY_ON(BrowserThread::UI);
  CHECK(extension.get());

  ValueStoreCache* cache = caches_[settings_namespace];
  CHECK(cache);

  auto task = base::BindOnce(&ValueStoreCache::RunWithValueStoreForExtension,
                             base::Unretained(cache), std::move(callback),
                             std::move(extension));
  if (on_backend_task_entry) {
    task = base::BindOnce(&SandiumRunStorageTaskWithEntryMarker,
                          std::move(on_backend_task_entry), std::move(task));
  }
  GetBackendTaskRunner()->PostTask(posted_from, std::move(task));
}
"""
HH_NEW = """ private:
  // Same checked dispatcher for all operations. The optional entry hook is
  // observational and runs inside the already-posted storage task.
  void RunWithStorageImpl(
      scoped_refptr<const Extension> extension,
      settings_namespace::Namespace settings_namespace,
      ValueStoreCache::StorageCallback callback,
      base::OnceClosure on_backend_task_entry,
      const base::Location& posted_from);

"""

def unique(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Unexpected exact anchor: ' + repr(old))
    return s.replace(old, new, 1)

def shape(p, raw):
    base = raw.decode()
    if p == CC:
        edits = (
            ('#include "base/memory/scoped_refptr.h"\n', '#include "base/memory/ref_counted.h"\n#include "base/memory/scoped_refptr.h"\n'),
            ('#include "base/trace_event/trace_event.h"\n', '#include "base/trace_event/trace_event.h"\n#include "build/build_config.h"\n'),
            ('using content::BrowserContext;\n', DEPS+'using content::BrowserContext;\n'),
            ('namespace {\n\n', 'namespace {\n\n'+HELP+HELP_CALLBACK),
            (GET_OLD, GET_NEW), (CALL_OLD, CALL_NEW), (IMPL_OLD, IMPL_NEW),
        )
    elif p == HH:
        edits = (
            (' private:\n', HH_NEW),
            ('#include "base/memory/raw_ptr.h"\n',
             '#include "base/location.h"\n#include "base/memory/raw_ptr.h"\n'),
        )
    else:
        raise ValueError(p)
    out = base
    for a,b in edits:
        out = unique(out, a, b)
    restored = out
    for a,b in reversed(edits):
        restored = unique(restored, b, a)
    if restored != base:
        raise ValueError('Unexpected edits outside wording diff')
    return out.encode()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--check', action='store_true')
    a = parser.parse_args()
    pin = a.root / PUB
    if pin.is_symlink():
        raise SystemExit('Unexpected uBO pin symlink')
    known = pin.read_text()
    if ('"fkgkibajhfbepljeaefdnfnegdcjomkh"' not in known or
            'kVersion[] = "1.77.4";' not in known or 'kSigningPublicKey[]' not in known):
        raise SystemExit('Unexpected exact uBO pin')
    output = {}
    for p, before in PREIMAGES.items():
        exact = a.root / p
        if exact.is_symlink():
            raise SystemExit('Unexpected source symlink')
        raw = exact.read_bytes()
        if sha256(raw).hexdigest() != before:
            raise SystemExit('Unexpected exact Chromium source: ' + str(p))
        output[p] = shape(p, raw)
    for p, value in output.items():
        if not a.check:
            (a.root / p).write_bytes(value)
        print('SANDIUM_UBO_STORAGE_QUEUE_TRACE_READY=1', p, sha256(value).hexdigest())

if __name__ == '__main__':
    main()

