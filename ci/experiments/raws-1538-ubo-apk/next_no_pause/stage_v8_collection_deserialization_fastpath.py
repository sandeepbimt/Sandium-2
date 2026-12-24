"""Exact M158 V8 collection-deserialization narrow fast path. Source-only proof; compile and runtime A/B required.
Inspired by V8 upstream CL8663232, but preserves old pinned builtin path for duplicate keys, allocation/growth, noncanonical values, and exotic keys.
No signed CRX, wire format, filtering data, IDB policy or readiness changes.
"""
from pathlib import Path
import argparse,hashlib
REL='v8/src/objects/value-serializer.cc'
V8_DEPS_COMMIT='b601a2347f005e8bfadd32f285df97ffba5cf1bd'
PRE_S256='49e13fbd06d60a8e7bb8fba23bfbe9252d4f3040ee76a7982807eaf70a3c63e3'
POST_S256='b70cfcc923d4ddf15d6cccb0a1c1cab1dac446cab6b3dde82cf6f5d5b8040fb1'
EDITS=[('    AllowJavascriptExecution allow_js(isolate_);\n    if (Execution::Call(isolate_, map_set, map, base::VectorOf(args))\n            .is_null()) {\n      return MaybeDirectHandle<JSMap>();\n    }\n', '    // Preserve the stock builtin for duplicate keys, noncanonical numbers,\n    // object keys, table growth and all unusual inputs. Primitive strings\n    // and Smis need no normalization. With free capacity, Add cannot rehash.\n    bool inserted = false;\n    if (IsSmi(*args[0]) || IsString(*args[0])) {\n      HandleScope fast_entry_scope(isolate_);\n      Handle<OrderedHashMap> table(Cast<OrderedHashMap>(map->table()),\n                                   isolate_);\n      if (table->NumberOfElements() + table->NumberOfDeletedElements() <\n              table->Capacity() &&\n          !OrderedHashMap::HasKey(isolate_, *table, *args[0])) {\n        if (!OrderedHashMap::Add(isolate_, table, args[0], args[1]).ToHandle(\n                &table)) {\n          return MaybeDirectHandle<JSMap>();\n        }\n        map->set_table(*table);\n        inserted = true;\n      }\n    }\n    if (!inserted) {\n      AllowJavascriptExecution allow_js(isolate_);\n      if (Execution::Call(isolate_, map_set, map, base::VectorOf(args))\n              .is_null()) {\n        return MaybeDirectHandle<JSMap>();\n      }\n    }\n'), ('    AllowJavascriptExecution allow_js(isolate_);\n    if (Execution::Call(isolate_, set_add, set, base::VectorOf(args))\n            .is_null()) {\n      return MaybeDirectHandle<JSSet>();\n    }\n', '    // Preserve the stock builtin for duplicate keys, noncanonical numbers,\n    // object keys, table growth and all unusual inputs. Primitive strings\n    // and Smis need no normalization. With free capacity, Add cannot rehash.\n    bool inserted = false;\n    if (IsSmi(*args[0]) || IsString(*args[0])) {\n      HandleScope fast_entry_scope(isolate_);\n      Handle<OrderedHashSet> table(Cast<OrderedHashSet>(set->table()),\n                                   isolate_);\n      if (table->NumberOfElements() + table->NumberOfDeletedElements() <\n              table->Capacity() &&\n          !OrderedHashSet::HasKey(isolate_, *table, *args[0])) {\n        if (!OrderedHashSet::Add(isolate_, table, args[0]).ToHandle(\n                &table)) {\n          return MaybeDirectHandle<JSSet>();\n        }\n        set->set_table(*table);\n        inserted = true;\n      }\n    }\n    if (!inserted) {\n      AllowJavascriptExecution allow_js(isolate_);\n      if (Execution::Call(isolate_, set_add, set, base::VectorOf(args))\n              .is_null()) {\n        return MaybeDirectHandle<JSSet>();\n      }\n    }\n')]
def sha(b):return hashlib.sha256(b).hexdigest()
def transform(raw):
    if sha(raw)!=PRE_S256:raise ValueError('Exact V8 collection preimage drift')
    out=raw
    for before,after in EDITS:
        a,b=before.encode(),after.encode()
        if out.count(a)!=1:raise ValueError('Missing/ambiguous exact V8 call')
        out=out.replace(a,b,1)
    if sha(out)!=POST_S256:raise ValueError('Exact V8 collection postimage drift')
    restore=out
    for before,after in reversed(EDITS):
        a,b=before.encode(),after.encode()
        if restore.count(b)!=1:raise ValueError('Nonunique inverse V8 call')
        restore=restore.replace(b,a,1)
    if restore!=raw:raise ValueError('Non-reversible V8 source transform')
    return out
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('src',type=Path);a.add_argument('--check',action='store_true');q=a.parse_args()
    root=q.src.resolve(strict=True);p=root/REL
    if p.is_symlink() or not p.is_file() or p.resolve(strict=True).relative_to(root)!=Path(REL):
        raise ValueError('Wrong V8 source path')
    raw=p.read_bytes();out=transform(raw)
    try:transform(out)
    except ValueError:pass
    else:raise ValueError('Reapplication admitted')
    if not q.check:p.write_bytes(out)
    print('SANDIUM_V8_COLLECTION_FASTPATH_SOURCE_REVIEWED='+sha(out),flush=True)
if __name__=='__main__': main()
