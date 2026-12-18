"""Lift only very dark tinted ink already admitted to the Sandium logo layer.

The known Android brand layer, safe effective backdrop qualification, and the
color-filter serialization/type remain unchanged. This does not alter (or
sample) document colors or broaden logo/asset admission.
"""
from hashlib import sha256
from pathlib import Path

RELPATH = "cc/paint/color_filter.cc"
PRE_SHA = 'f0cfc4feda4cfb5362f747b35d85d2eff3cbaf625c34a35f844aaf7431699d4b'
POST_SHA = '35c14400d0ee37752cc8e9b3bcb9ce4af3f1c609a8c2ab4e74b634433c738e10'
OLD = '  return inColor;\n}\n)SandiumSkSL"'
NEW = '  // Near-black tinted wordmark ink can be unreadable on dark paper even\n  // when it is not neutral gray or in the established dark-blue band.\n  // Add equal lightness to all channels to preserve their ordering and\n  // preserve transparency and already recognizable brand colors.\n  if (bright <= 32.0 / 255.0 && y <= 20.0 / 255.0) {\n    return half4((rgb + half3(154.0 / 255.0)) * inColor.a, inColor.a);\n  }\n  return inColor;\n}\n)SandiumSkSL"'


def stage(root: Path):
    path = Path(root) / RELPATH
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected reviewed regular Sandium tinted-ink source")
    previous = path.read_bytes()
    if sha256(previous).hexdigest() != PRE_SHA:
        raise ValueError("Unexpected exact Sandium tinted-ink preimage")
    source = previous.decode("utf-8")
    if source.count(OLD) != 1:
        raise ValueError("Unexpected Sandium tinted-ink shader anchor")
    output = source.replace(OLD, NEW, 1).encode("utf-8")
    if sha256(output).hexdigest() != POST_SHA:
        raise ValueError("Unexpected exact Sandium tinted-ink postimage")
    path.write_bytes(output)
    print("SANDIUM_BOUNDED_TINTED_LOGO_INK_STAGED", flush=True)

if __name__ == "__main__":
    import sys
    stage(Path(sys.argv[1]))
