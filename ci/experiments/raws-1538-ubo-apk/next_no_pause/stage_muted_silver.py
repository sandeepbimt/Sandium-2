"""Retune the reviewed #1776 native paint paths to Muted Silver."""
from hashlib import sha256
from pathlib import Path
import sys

PREFIX = Path("third_party/blink/renderer/core/paint")
EDITS = {
    PREFIX / "text_painter.cc": (
        "547980a226711c20f54b5f8868a9514dd85ee787d90347afb6fc038392e54863",
        [
            ("const auto off_white = Color::FromRGB(0xde, 0xde, 0xde);",
             "const auto off_white = Color::FromRGB(0xc2, 0xc2, 0xc2);"),
            ("graphics_context_.SetFillColor(Color::FromRGB(0xde, 0xde, 0xde));",
             "graphics_context_.SetFillColor(Color::FromRGB(0xc2, 0xc2, 0xc2));"),
        ],
    ),
    PREFIX / "box_painter_base.cc": (
        "408bab464d4242258c93cc2072464f11d34e2927bf38589de45e8f5a4f9ff31d",
        [
            ('    const bool is_generic_surface =\n'
             '        !host.starts_with("google.") &&\n'
             '        !host.contains(".google.") && node_ != body && body_style &&',
             '    const bool google_family =\n'
             '        host.starts_with("google.") || host.contains(".google.");\n'
             '    const bool is_generic_surface =\n'
             '        !google_family && node_ != body && body_style &&'),
            ('const int level = is_generic_surface ? 0x1b : 0x12;',
             'const int level = google_family ? 0x12 : (is_generic_surface ? 0x18 : 0x10);'),
        ],
    ),
}

def transform(source, edits):
    for old, new in edits:
        if source.count(old) != 1 or new in source:
            raise ValueError("Unexpected Muted Silver anchor: " + repr(old))
        source = source.replace(old, new, 1)
    return source

def stage(root):
    staged = {}
    for rel, (pin, edits) in EDITS.items():
        target = root / rel
        if target.is_symlink() or not target.is_file():
            raise ValueError("Expected regular reviewed paint source: " + str(rel))
        raw = target.read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError("Unexpected #1776 final paint input: " + str(rel))
        staged[target] = transform(raw.decode("utf-8"), edits).encode()
    for target, data in staged.items():
        target.write_bytes(data)
    print("SANDIUM_MUTED_SILVER_PAINT_PATHS_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
