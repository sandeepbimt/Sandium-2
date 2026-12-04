"""Align the RawS browser picker handoff with the existing CSS artwork renderer."""
from hashlib import sha256
from pathlib import Path

SESSION = "chrome/browser/raws/raws_color_session.h"
BEFORE = "5c27cb2e4c804c687c99b5473fe8104bac12e4833e945c805414ae5893d73e21"
AFTER = "4dc1371e32493c14a27ff81dec1fc5f6c06c787ec953f805b7800170777b2976"
OLD = '''    if (visit_only == !!candidate ||
        (candidate && (EncodeRule(*candidate, wire::RawSColorProperty::kForeground,
                                  0).empty() || artwork != (candidate->tag == "img")))) {'''
NEW = '''    // The artwork bit only chooses the initial editor mode. For a CSS
    // wordmark, the persistent identity describes its markup owner, not an
    // IMG. The renderer still validates the actual painted layer before tint.
    const bool invalid_artwork_hint = candidate &&
        (candidate->tag == "img"
             ? !artwork
             : artwork && candidate->tag != "a" && candidate->tag != "div" &&
                   candidate->tag != "span");
    if (visit_only == !!candidate || invalid_artwork_hint ||
        (candidate && EncodeRule(*candidate, wire::RawSColorProperty::kForeground,
                                 0).empty())) {'''


def transform(source: str) -> str:
    if source.count(OLD) != 1:
        raise ValueError("Unexpected RawS artwork handoff selection predicate")
    return source.replace(OLD, NEW, 1)


def stage(src: Path) -> None:
    target = Path(src) / SESSION
    if target.is_symlink() or not target.is_file():
        raise ValueError("Missing or invalid RawS artwork handoff owner")
    previous = target.read_bytes()
    if sha256(previous).hexdigest() != BEFORE:
        raise ValueError("Unexpected #1670 artwork handoff preimage")
    replacement = transform(previous.decode("utf-8")).encode("utf-8")
    if sha256(replacement).hexdigest() != AFTER:
        raise ValueError("Unexpected RawS artwork handoff postimage")
    target.write_bytes(replacement)
