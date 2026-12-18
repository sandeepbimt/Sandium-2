"""Apply only the reviewed semantic masthead translation classification."""
from hashlib import sha256
from pathlib import Path
import sys

TARGET = "third_party/blink/renderer/core/paint/sandium_brand_contrast.h"
BEFORE = "7cdbb2ec3f32158a51fa9915c35950fdbc93464f70328bc17d52019b9ada1888"
AFTER = "7764cc30b3e64306c4e4196fa3bc56e4c7bf0928969bae1340d00e9a83d7f89e"
PAYLOAD = "sandium_brand_positioned_translation.h"

def stage(root):
    before = Path(root) / TARGET
    payload = Path(__file__).with_name(PAYLOAD)
    if any(p.is_symlink() or not p.is_file() for p in (before,payload)):
        raise ValueError("Unexpected Sandium masthead source type")
    edited = payload.read_bytes()
    if sha256(before.read_bytes()).hexdigest()!=BEFORE or sha256(edited).hexdigest()!=AFTER:
        raise ValueError("Unexpected reviewed Sandium masthead source")
    before.write_bytes(edited)
    print("SANDIUM_POSITIONED_MASTHEAD_TRANSLATION_STAGED",flush=True)

if __name__ == "__main__":
    stage(sys.argv[1])
