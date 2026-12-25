#!/usr/bin/env python3
"""Held #1968 source candidate, adapted narrowly from V8 c2404127.

Do not infer signed APK/native runtime/performance validity from this stage.
Retain #1959 map insertion/fallback and #1968 Ready notification. Never
reapply to postimage or any alternative M158 source.
"""
import argparse
import hashlib
from pathlib import Path

PARENT = "8c873ca12bba57cf88d1f6bb7661863f8ca579aa"
V8_DEPS = "b601a2347f005e8bfadd32f285df97ffba5cf1bd"
UPSTREAM = "c2404127c152a3854a823fd0ab91ca1e1e3605b3"
REFERENCE_SOURCE_PROOF = "96b28d2e7b4b75b853325a61449c2b9b342200dcc17fab32c5b9cd15406318d2"
PRE = {'v8/src/objects/value-serializer.cc': 'ff0ce50c1bb9b2271115d9198e4475a9d373eb971ba5eb4504ad95ba6c38c10e', 'v8/src/objects/value-serializer.h': 'ba5094e679677962f299096896f53ec5dd403e6a51943e103297c3e71ddb0673'}
POST = {'v8/src/objects/value-serializer.cc': 'd5b314d0d524cbba4d68cbce198ef62eea8fd926511f462a3fb592caa904b82b', 'v8/src/objects/value-serializer.h': '840667ded0409b1534826cd8c53ad764d98db8550051d4cc59dbcdd313b4d0ea'}
EDITS = {
'v8/src/objects/value-serializer.cc': [
    (b'  return result;\n}\n\nMaybeDirectHandle<Object> ValueDeserializer::ReadObject() {\n  DisallowJavascriptExecution no_js(isolate_);\n  // If we are at the end of the stack, abort. This function may recurse.\n  STACK_CHECK(isolate_, MaybeDirectHandle<Object>());\n\n  MaybeDirectHandle<Object> result = ReadObjectInternal();\n\n  // ArrayBufferView is special in that it consumes the value before it, even\n  // after format version 0.\n',
     b'  return result;\n}\n\nMaybeDirectHandle<Object> ValueDeserializer::ReadObject(\n    InternalizeMapKeyStrings internalize_map_key) {\n  DisallowJavascriptExecution no_js(isolate_);\n  // If we are at the end of the stack, abort. This function may recurse.\n  STACK_CHECK(isolate_, MaybeDirectHandle<Object>());\n\n  MaybeDirectHandle<Object> result = ReadObjectInternal(internalize_map_key);\n\n  // ArrayBufferView is special in that it consumes the value before it, even\n  // after format version 0.\n'),
    (b'  return result;\n}\n\nMaybeDirectHandle<Object> ValueDeserializer::ReadObjectInternal() {\n  SerializationTag tag;\n  if (!ReadTag().To(&tag)) return MaybeDirectHandle<Object>();\n  switch (tag) {\n',
     b'  return result;\n}\n\nMaybeDirectHandle<Object> ValueDeserializer::ReadObjectInternal(\n    InternalizeMapKeyStrings internalize_map_key) {\n  SerializationTag tag;\n  if (!ReadTag().To(&tag)) return MaybeDirectHandle<Object>();\n  switch (tag) {\n'),
    (b'    case SerializationTag::kUtf8String:\n      return ReadUtf8String();\n    case SerializationTag::kOneByteString:\n      return ReadOneByteString();\n    case SerializationTag::kTwoByteString:\n      return ReadTwoByteString();\n    case SerializationTag::kObjectReference: {\n',
     b'    case SerializationTag::kUtf8String:\n      return ReadUtf8String();\n    case SerializationTag::kOneByteString:\n      return ReadOneByteString(AllocationType::kYoung, internalize_map_key);\n    case SerializationTag::kTwoByteString:\n      return ReadTwoByteString();\n    case SerializationTag::kObjectReference: {\n'),
    (b'}\n\nMaybeDirectHandle<String> ValueDeserializer::ReadOneByteString(\n    AllocationType allocation) {\n  uint32_t byte_length;\n  base::Vector<const uint8_t> bytes;\n  if (!ReadVarint<uint32_t>().To(&byte_length)) return {};\n  // byte_length is checked in ReadRawBytes.\n  if (!ReadRawBytes(byte_length).To(&bytes)) return {};\n  return isolate_->factory()->NewStringFromOneByte(bytes, allocation);\n}\n\n',
     b'}\n\nMaybeDirectHandle<String> ValueDeserializer::ReadOneByteString(\n    AllocationType allocation, InternalizeMapKeyStrings internalize_map_key) {\n  uint32_t byte_length;\n  base::Vector<const uint8_t> bytes;\n  if (!ReadVarint<uint32_t>().To(&byte_length)) return {};\n  // byte_length is checked in ReadRawBytes.\n  if (!ReadRawBytes(byte_length).To(&bytes)) return {};\n  // Adapted from V8 c2404127c152a3854a823fd0ab91ca1e1e3605b3. Limit\n  // the direct, synchronous internalization to short modern Map string\n  // keys. There is no temporary byte copy or retained wire-data pointer.\n  if (internalize_map_key && version_ >= 14 &&\n      allocation == AllocationType::kYoung && byte_length >= 2u &&\n      byte_length <= 127u) {\n    return isolate_->factory()->InternalizeString(bytes);\n  }\n  return isolate_->factory()->NewStringFromOneByte(bytes, allocation);\n}\n\n'),
    (b'    }\n\n    DirectHandle<Object> args[2];\n    if (!ReadObject().ToHandle(&args[0]) || !ReadObject().ToHandle(&args[1])) {\n      return MaybeDirectHandle<JSMap>();\n    }\n\n',
     b'    }\n\n    DirectHandle<Object> args[2];\n    if (!ReadObject(InternalizeMapKeyStrings{true}).ToHandle(&args[0]) ||\n        !ReadObject().ToHandle(&args[1])) {\n      return MaybeDirectHandle<JSMap>();\n    }\n\n'),
],
'v8/src/objects/value-serializer.h': [
    (b'#include "src/base/compiler-specific.h"\n#include "src/base/macros.h"\n#include "src/base/strings.h"\n#include "src/base/vector.h"\n#include "src/common/globals.h"\n#include "src/common/message-template.h"\n',
     b'#include "src/base/compiler-specific.h"\n#include "src/base/macros.h"\n#include "src/base/strings.h"\n#include "src/base/strong-alias.h"\n#include "src/base/vector.h"\n#include "src/common/globals.h"\n#include "src/common/message-template.h"\n'),
    (b'      V8_WARN_UNUSED_RESULT;\n  Maybe<base::Vector<const base::uc16>> ReadRawTwoBytes(size_t size)\n      V8_WARN_UNUSED_RESULT;\n  MaybeDirectHandle<Object> ReadObject() V8_WARN_UNUSED_RESULT;\n\n  // Like ReadObject, but skips logic for special cases in simulating the\n  // "stack machine".\n  MaybeDirectHandle<Object> ReadObjectInternal() V8_WARN_UNUSED_RESULT;\n\n  // Reads a string intended to be part of a more complicated object.\n  // Before v12, these are UTF-8 strings. After, they can be any encoding\n',
     b'      V8_WARN_UNUSED_RESULT;\n  Maybe<base::Vector<const base::uc16>> ReadRawTwoBytes(size_t size)\n      V8_WARN_UNUSED_RESULT;\n  using InternalizeMapKeyStrings =\n      base::StrongAlias<struct InternalizeMapKeyStringsTag, bool>;\n\n  MaybeDirectHandle<Object> ReadObject(\n      InternalizeMapKeyStrings internalize_map_key = InternalizeMapKeyStrings{\n          false}) V8_WARN_UNUSED_RESULT;\n\n  // Like ReadObject, but skips logic for special cases in simulating the\n  // "stack machine".\n  MaybeDirectHandle<Object> ReadObjectInternal(\n      InternalizeMapKeyStrings internalize_map_key = InternalizeMapKeyStrings{\n          false}) V8_WARN_UNUSED_RESULT;\n\n  // Reads a string intended to be part of a more complicated object.\n  // Before v12, these are UTF-8 strings. After, they can be any encoding\n'),
    (b'  MaybeDirectHandle<String> ReadUtf8String(\n      AllocationType allocation = AllocationType::kYoung) V8_WARN_UNUSED_RESULT;\n  MaybeDirectHandle<String> ReadOneByteString(\n      AllocationType allocation = AllocationType::kYoung) V8_WARN_UNUSED_RESULT;\n  MaybeDirectHandle<String> ReadTwoByteString(\n      AllocationType allocation = AllocationType::kYoung) V8_WARN_UNUSED_RESULT;\n  MaybeDirectHandle<JSObject> ReadJSObject() V8_WARN_UNUSED_RESULT;\n',
     b'  MaybeDirectHandle<String> ReadUtf8String(\n      AllocationType allocation = AllocationType::kYoung) V8_WARN_UNUSED_RESULT;\n  MaybeDirectHandle<String> ReadOneByteString(\n      AllocationType allocation = AllocationType::kYoung,\n      InternalizeMapKeyStrings internalize_map_key = InternalizeMapKeyStrings{\n          false}) V8_WARN_UNUSED_RESULT;\n  MaybeDirectHandle<String> ReadTwoByteString(\n      AllocationType allocation = AllocationType::kYoung) V8_WARN_UNUSED_RESULT;\n  MaybeDirectHandle<JSObject> ReadJSObject() V8_WARN_UNUSED_RESULT;\n'),
],
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def transform(rel, raw, *, reverse=False):
    require = POST if reverse else PRE
    expect = PRE if reverse else POST
    if rel not in require or sha(raw) != require[rel]:
        raise ValueError("Exact V8 preimage mismatch: " + rel)
    pairs = [(b,a) for a,b in reversed(EDITS[rel])] if reverse else EDITS[rel]
    for old,new in pairs:
        if raw.count(old) != 1:
            raise ValueError("Unexpected exact edit anchor: " + rel)
        raw = raw.replace(old,new,1)
    if sha(raw) != expect[rel]:
        raise ValueError("Exact V8 postimage mismatch: " + rel)
    return raw

def read_exact(src, expected):
    root = src.resolve(strict=True)
    data = {}
    for rel,digest in expected.items():
        p = root / rel
        if p.is_symlink() or not p.is_file() or p.resolve(strict=True).relative_to(root).as_posix() != rel:
            raise ValueError("Unexpected exact V8 path: " + rel)
        raw = p.read_bytes()
        if sha(raw) != digest:
            raise ValueError("Exact V8 source hash mismatch: " + rel)
        data[rel] = raw
    return data

def stage(src, check=False):
    raw = read_exact(src, PRE)
    candidate = {r:transform(r,b) for r,b in raw.items()}
    if any(transform(r,b,reverse=True)!=raw[r] for r,b in candidate.items()):
        raise ValueError("Exact inverse mismatch")
    if not check:
        try:
            for r,b in candidate.items():
                (src/r).write_bytes(b)
            read_exact(src, POST)
        except BaseException:
            for r,b in raw.items():
                (src/r).write_bytes(b)
            read_exact(src, PRE)
            raise
    for r,b in candidate.items():
        print("SANDIUM_V8_UPSTREAM_MAP_KEY_SOURCE_REVIEWED="+r+" "+sha(b),flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("src",type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--verify-post",action="store_true")
    a=p.parse_args()
    if a.verify_post:
        read_exact(a.src, POST)
    else:
        stage(a.src,a.check)

if __name__=="__main__":
    main()
