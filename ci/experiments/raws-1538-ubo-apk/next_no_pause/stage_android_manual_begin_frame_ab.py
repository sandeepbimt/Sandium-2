"""QA only: expose stock M158 ManualBeginFrame (disabled by default).
Pinned #1956 parent a82e9a6b9b2a912557e9b221db154d8bc7d32a89.
No native scheduling, source default, or renderer/Viz code changes.
Apply after the existing GPU invitation QA flag and Bare first-tier patch.
"""
from pathlib import Path
from hashlib import sha256
import sys

FLAG = "sandium-qa-manual-begin-frame"
FILES = ("chrome/browser/about_flags.cc", "chrome/browser/flag-metadata.json",
         "cc/base/features.cc", "cc/base/features.h")
PRE = ("338ce77b3050e9438ace762d0194ee1ad003e4034095b14573ab03fe374bd3e6",
       "7e1f81b82eac6fb4193b164325403e4ae8d5ba51c45e88ca7db4420d622b1be9",
       "f0ac73d26ea530d3b7280cc63e69f3a46c6a9797331ccba5fa31c0920c43a811",
       "b85e105cfcbdd870c5ceddfc635c910dbdb6cc625fa2a6c4cfa03c87b97f20bf")
POST = ("6ede2e111dbf14a039a83c08f5cdfc34972403956b6cde1f6a35f160b562885d",
        "fd4092604a515520d3f696c35a576d2262a47b37984e4781f8022140f3dd3390",
        PRE[2], PRE[3])
FLAGS_ANCHOR = "#if BUILDFLAG(IS_ANDROID)\n    {\"sandium-qa-send-gpu-channel-early\", \"Sandium QA: Early GPU channel\",\n     \"Test the Chromium GPU invitation path for new renderers. \"\n     \"Defaults to off; restart after changing.\",\n     kOsAndroid, FEATURE_VALUE_TYPE(features::kSendGPUChannelEarly)},\n#endif  // BUILDFLAG(IS_ANDROID)\n"
FLAGS_BLOCK = "#if BUILDFLAG(IS_ANDROID)\n    {\"sandium-qa-manual-begin-frame\", \"Sandium QA: Manual begin frame\",\n     \"Test Chromium's existing manual initial BeginFrame path. \"\n     \"Defaults to off; restart after changing.\",\n     kOsAndroid, FEATURE_VALUE_TYPE(features::kManualBeginFrame)},\n#endif  // BUILDFLAG(IS_ANDROID)\n"
METADATA_ANCHOR = "  {\n    \"name\": \"sandium-qa-send-gpu-channel-early\",\n    \"owners\": [ \"sandeepbimt@users.noreply.github.com\" ],\n    \"expiry_milestone\": 160\n  },\n"
METADATA_BLOCK = "  {\n    \"name\": \"sandium-qa-manual-begin-frame\",\n    \"owners\": [ \"sandeepbimt@users.noreply.github.com\" ],\n    \"expiry_milestone\": 160\n  },\n"
DECL = "CC_BASE_EXPORT BASE_DECLARE_FEATURE(kManualBeginFrame);"
DEFAULT = "BASE_FEATURE(kManualBeginFrame, base::FEATURE_DISABLED_BY_DEFAULT);"
INCLUDE = '#include "cc/base/features.h"'

def digest(data):
    return sha256(data).hexdigest()

def inject(data, anchor, addition, *, after):
    if data.count(anchor) != 1 or FLAG in data:
        raise ValueError("Unexpected QA flag anchor or duplicate flag")
    updated = data.replace(anchor, anchor + addition if after else addition + anchor, 1)
    if updated.count(addition) != 1 or updated.count(FLAG) != 1:
        raise ValueError("QA flag insertion not unique")
    if updated.replace(addition, "", 1) != data:
        raise ValueError("QA flag reverse replay failed")
    return updated

def transform(values):
    flags, metadata, feature, header = (d.decode("utf-8") for d in values)
    if flags.count(INCLUDE) != 1 or feature.count(DEFAULT) != 1 or header.count(DECL) != 1:
        raise ValueError("Stock default/API unavailable")
    return (inject(flags, FLAGS_ANCHOR, FLAGS_BLOCK, after=True).encode("utf-8"),
            inject(metadata, METADATA_ANCHOR, METADATA_BLOCK, after=False).encode("utf-8"),
            values[2], values[3])

def stage(src, *, check=False):
    src = Path(src)
    paths = [src / rel for rel in FILES]
    if any(p.is_symlink() or not p.is_file() for p in paths):
        raise ValueError("Requires exact ordinary post-overlay Chromium sources")
    before = tuple(p.read_bytes() for p in paths)
    if tuple(map(digest, before)) != PRE:
        raise ValueError("Wrong preimage SHA; do not rebase or loosen pins")
    after = transform(before)
    if tuple(map(digest, after)) != POST:
        raise ValueError("Wrong postimage SHA")
    if not check:
        for p, data in zip(paths[:2], after[:2]):
            p.write_bytes(data)
    return dict(zip(FILES, zip(PRE, POST)))

def self_test():
    base = (INCLUDE+"\n"+FLAGS_ANCHOR,
            METADATA_ANCHOR, DEFAULT, DECL)
    values = tuple(s.encode() for s in base)
    result = transform(values)
    assert result[0].decode() == base[0] + FLAGS_BLOCK
    assert result[1].decode() == METADATA_BLOCK + base[1]
    assert result[2:] == values[2:]
    for i, corrupt in ((0, FLAGS_BLOCK), (0, FLAGS_ANCHOR),
                       (1, METADATA_BLOCK), (1, METADATA_ANCHOR),
                       (2, "x"), (3, "x")):
        altered = list(values)
        if i in (2,3): altered[i] = corrupt.encode()
        else: altered[i] += corrupt.encode()
        try: transform(altered)
        except ValueError: pass
        else: raise AssertionError("Malformed fixture accepted")
    print("QA flag transform and 6 negatives passed")

if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    elif len(sys.argv) in (2,3) and (len(sys.argv)==2 or sys.argv[2]=="--check"):
        print(stage(sys.argv[1], check=len(sys.argv)==3))
    else:
        raise SystemExit("usage: stage_android_manual_begin_frame_ab.py SRC [--check] | --self-test")
