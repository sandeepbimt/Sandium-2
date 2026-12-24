#!/usr/bin/env python3
"""HOLD: short Latin1 key + immediate Smi value Map decoding, exact #1959.

Only modern, immediate canonical one-byte wire string (2..127 bytes) followed
by a complete canonical short Int32 varint for a Smi, while current table has
room. The key copy is bounded on stack, key stack/termination check remains,
the value is read by STOCK ReadObject, then the stable key bytes are interned
(same position in the semantic sequence as previous direct insertion). All
other wire/exotic/growth handling remains stock; duplicate Map.set fallback,
ID/trailer checks, handles and the reviewed #1959 single lookup are unchanged.
Debug+heap verification runs the full old implementation. Source only: no
native compile, Android runtime, timing, or first-request protection claim.
"""
import argparse,hashlib
from pathlib import Path

REL=Path("v8/src/objects/value-serializer.cc")
PARENT="d28be1daecd733c2920cfbc631910a205ac8f8ec"
V8_DEPS_COMMIT="b601a2347f005e8bfadd32f285df97ffba5cf1bd"
PRE_SHA256="ff0ce50c1bb9b2271115d9198e4475a9d373eb971ba5eb4504ad95ba6c38c10e"
POST_SHA256="146c2c7c3388153f07227a56e6034f0150059da79a585b7399edba7fc59b4947"
DENSE_PRE_SHA256="bc039ba36d68131cef297df75dbca2db2601d64a82295b709e66be8de5524917"
DENSE_POST_SHA256="4a714e024967bf3fdbc801ce54333e741d866086671d4d90dac938033100d924"

OLD=b"""    DirectHandle<Object> args[2];
    if (!ReadObject().ToHandle(&args[0]) || !ReadObject().ToHandle(&args[1])) {
      return MaybeDirectHandle<JSMap>();
    }

    // Preserve the stock builtin for duplicate keys, noncanonical numbers,
"""
NEW=b"""    DirectHandle<Object> args[2];
    bool decoded_short_pair = false;
#if !defined(DEBUG) || !defined(VERIFY_HEAP)
    // A modern immediate one-byte string with a complete canonical short
    // Int32 Smi value needs no transient young key string. Never borrow
    // serialized storage over ReadObject or the allocation that interns it.
    const size_t remaining = static_cast<size_t>(end_ - position_);
    if (version_ >= 14 && tag == SerializationTag::kOneByteString &&
        remaining >= 4 &&
        position_[0] == static_cast<uint8_t>(SerializationTag::kOneByteString)) {
      constexpr size_t kShortMapKeyMaxLength = 127;
      const size_t key_length = position_[1];
      const size_t key_end = 2 + key_length;
      if (key_length >= 2 && key_length <= kShortMapKeyMaxLength &&
          remaining >= key_end + 2 &&
          position_[key_end] == static_cast<uint8_t>(SerializationTag::kInt32)) {
        // Only admit canonical one-, two-, or three-byte ZigZag payloads.
        // The stock value decoder still consumes and validates the value.
        uint32_t zigzag = 0;
        bool complete = false;
        const size_t payload_size = remaining - key_end - 1;
        for (size_t j = 0; j < 3 && j < payload_size; ++j) {
          const uint8_t byte = position_[key_end + 1 + j];
          zigzag |= static_cast<uint32_t>(byte & 0x7F) << (7 * j);
          if (byte < 0x80) {
            complete = (j == 0 || byte != 0);
            break;
          }
        }
        const int32_t number = static_cast<int32_t>(
            (zigzag >> 1) ^ -static_cast<int32_t>(zigzag & 1));
        bool table_has_room = false;
        {
          // Do not retain a raw tagged table pointer across a GC.
          const Tagged<OrderedHashMap> table =
              Cast<OrderedHashMap>(map->table());
          table_has_room =
              table->NumberOfElements() + table->NumberOfDeletedElements() <
              table->Capacity();
        }
        if (complete && Smi::IsValid(number) && table_has_room) {
          DisallowJavascriptExecution no_js(isolate_);
          // ReadObject would check both stack overflow and termination for
          // the key here; the actual value ReadObject below checks again.
          STACK_CHECK(isolate_, MaybeDirectHandle<JSMap>());
          uint8_t key_bytes[kShortMapKeyMaxLength];
          memcpy(key_bytes, position_ + 2, key_length);
          position_ += key_end;
          if (!ReadObject().ToHandle(&args[1])) return MaybeDirectHandle<JSMap>();
          const base::Vector<const uint8_t> stable_key(key_bytes, key_length);
          // Same intern-after-value ordering as the existing direct branch.
          // In the admitted wire case the value is the proven immediate Smi.
          if (IsSmi(*args[1]) && Smi::ToInt(*args[1]) == number) {
            args[0] = isolate_->factory()->InternalizeString(stable_key);
          } else {
            // Defensive: if the embedder-supplied input differs from the
            // lookahead, retain ordinary string materialization instead.
            Handle<String> key;
            if (!isolate_->factory()
                     ->NewStringFromOneByte(stable_key)
                     .ToHandle(&key)) {
              return MaybeDirectHandle<JSMap>();
            }
            args[0] = key;
          }
          decoded_short_pair = true;
        }
      }
    }
#endif  // !defined(DEBUG) || !defined(VERIFY_HEAP)
    if (!decoded_short_pair &&
        (!ReadObject().ToHandle(&args[0]) || !ReadObject().ToHandle(&args[1]))) {
      return MaybeDirectHandle<JSMap>();
    }

    // Preserve the stock builtin for duplicate keys, noncanonical numbers,
"""

def sha(b):return hashlib.sha256(b).hexdigest()

def transform(raw,after_dense=False,verify_post=True):
    before=DENSE_PRE_SHA256 if after_dense else PRE_SHA256
    after=DENSE_POST_SHA256 if after_dense else POST_SHA256
    if sha(raw)!=before:raise ValueError("Exact #1959 V8 source preimage mismatch "+sha(raw))
    if raw.count(OLD)!=1:raise ValueError("Missing or ambiguous map key/value anchor")
    out=raw.replace(OLD,NEW,1)
    if out.count(NEW)!=1 or out.replace(NEW,OLD,1)!=raw:raise ValueError("Non-reversible source")
    if verify_post and sha(out)!=after:raise ValueError("Unexpected postimage "+sha(out))
    # Exact original receiver/table, direct insert/duplicate/growth fallback,
    # ID/trailer checks, and Set reader are unchanged by reversal.
    for anchor in (b"AddObjectWithID(id, map);",
                   b"if (!OrderedHashMap::Add(isolate_, table, key, args[1]).ToHandle(",
                   b"if (table->NumberOfElements() != elements_before)",
                   b"map->set_table(*table);",
                   b"Execution::Call(isolate_, map_set, map, base::VectorOf(args))",
                   b"length != expected_length",
                   b"MaybeDirectHandle<JSSet> ValueDeserializer::ReadJSSet()"):
        assert raw.count(anchor)==out.count(anchor)>0
    return out

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("src",type=Path)
    ap.add_argument("--after-dense",action="store_true",help="Explicitly admit only the separately reviewed dense-Smi exact postimage")
    ap.add_argument("--check",action="store_true")
    a=ap.parse_args()
    root=a.src.resolve(strict=True);f=root/REL
    if f.is_symlink() or not f.is_file() or f.resolve(strict=True).relative_to(root)!=REL:
        raise ValueError("Wrong V8 source path")
    raw=f.read_bytes();out=transform(raw,a.after_dense)
    try:transform(out,a.after_dense)
    except ValueError:pass
    else:raise ValueError("Reapplication admitted")
    if not a.check:f.write_bytes(out)
    print("SANDIUM_V8_SHORT_LATIN1_MAP_KEY_SOURCE_REVIEWED="+sha(out),flush=True)

if __name__=="__main__":main()
