#!/usr/bin/env python3
"""Exact #1958 V8 collection insertion successor (source-only).

Eliminate the redundant HasKey traversal on existing primitive fastpaths.
Same signed CRX, readiness, storage/wire format, cap, canonicalization,
built-in duplicate/exotic/full-table fallback, handles and error return.
This is not a compile or performance proof; native regression required.
"""
import argparse
import hashlib
from pathlib import Path

REL = Path("v8/src/objects/value-serializer.cc")
PARENT = "2bf23ec91b28500f43dedc13b22ab8fb9fc320d1"
V8_DEPS_COMMIT = "b601a2347f005e8bfadd32f285df97ffba5cf1bd"
PRE_SHA256 = "fa726a8259b7921b4d6187cd768fb9560d92067193cac10f2c93813e2b84c33b"
POST_SHA256 = "ff0ce50c1bb9b2271115d9198e4475a9d373eb971ba5eb4504ad95ba6c38c10e"
MAP_OLD = b"""        if (!OrderedHashMap::HasKey(isolate_, *table, *key)) {
          if (!OrderedHashMap::Add(isolate_, table, key, args[1]).ToHandle(
                  &table)) {
            return MaybeDirectHandle<JSMap>();
          }
          map->set_table(*table);
          inserted = true;
        }"""
MAP_NEW = b"""        // Add already searches for the key. On M158 a duplicate leaves
        // the table and its old value unchanged, so keep Map.set fallback.
        const int elements_before = table->NumberOfElements();
        if (!OrderedHashMap::Add(isolate_, table, key, args[1]).ToHandle(
                &table)) {
          return MaybeDirectHandle<JSMap>();
        }
        if (table->NumberOfElements() != elements_before) {
          map->set_table(*table);
          inserted = true;
        }"""
SET_OLD = b"""        if (!OrderedHashSet::HasKey(isolate_, *table, *key)) {
          if (!OrderedHashSet::Add(isolate_, table, key).ToHandle(
                  &table)) {
            return MaybeDirectHandle<JSSet>();
          }
          set->set_table(*table);
          inserted = true;
        }"""
SET_NEW = b"""        // Add already searches for the key. On a duplicate, preserve the
        // same stock Set.add fallback as the previous primitive fastpath.
        const int elements_before = table->NumberOfElements();
        if (!OrderedHashSet::Add(isolate_, table, key).ToHandle(
                &table)) {
          return MaybeDirectHandle<JSSet>();
        }
        if (table->NumberOfElements() != elements_before) {
          set->set_table(*table);
          inserted = true;
        }"""
EDITS = [(MAP_OLD, MAP_NEW), (SET_OLD, SET_NEW)]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def transform(raw, verify_post=True):
    if sha(raw) != PRE_SHA256:
        raise ValueError("Unexpected exact #1958 V8 preimage " + sha(raw))
    result = raw
    for old, new in EDITS:
        if result.count(old) != 1:
            raise ValueError("Unexpected exact anchor")
        result = result.replace(old, new, 1)
    restored = result
    for old, new in reversed(EDITS):
        if restored.count(new) != 1:
            raise ValueError("Unexpected inverse anchor")
        restored = restored.replace(new, old, 1)
    if restored != raw:
        raise ValueError("Non-reversible source edit")
    if verify_post and sha(result) != POST_SHA256:
        raise ValueError("Unexpected postimage " + sha(result))
    # Exact unchanged original admission and lifetime/fallback anchors.
    assert result.count(b"if (IsSmi(*args[0]) || IsString(*args[0]))") == 2
    assert result.count(b"<\n          table->Capacity()") == 2
    assert result.count(b"HandleScope fast_entry_scope(isolate_);") == 2
    assert result.count(b"InternalizeString(Cast<String>(key))") == raw.count(b"InternalizeString(Cast<String>(key))")
    assert result.count(b"if (!inserted) {") == 2
    assert result.count(b"if (Execution::Call(isolate_, map_set, map, base::VectorOf(args))") == 1
    assert result.count(b"if (Execution::Call(isolate_, set_add, set, base::VectorOf(args))") == 1
    assert MAP_NEW.count(b"map->set_table(*table);") == 1
    assert SET_NEW.count(b"set->set_table(*table);") == 1
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("src", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    root = args.src.resolve(strict=True)
    target = root / REL
    if target.is_symlink() or not target.is_file() or target.resolve(strict=True).relative_to(root) != REL:
        raise ValueError("Wrong V8 source path")
    raw = target.read_bytes()
    out = transform(raw)
    try:
        transform(out)
    except ValueError:
        pass
    else:
        raise ValueError("Reapplication admitted")
    if not args.check:
        target.write_bytes(out)
    print("SANDIUM_V8_COLLECTION_SINGLE_LOOKUP_SOURCE_REVIEWED=" + sha(out), flush=True)

if __name__ == "__main__":
    main()
