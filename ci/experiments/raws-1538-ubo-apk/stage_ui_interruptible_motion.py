"""Apply the reviewed RawS UI motion postimages after #1658 source staging."""
import hashlib
from pathlib import Path
import subprocess

PATCH_SHA = 'fbe4886a1dc65a885b39e1599d242c037d854b5899d447a891d38b7a9a6f6ccc'
PINS = {'chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java': {'before': 'ec7e40176f15f3db341a3e3c35ff988173bf954bbb8a8237a0e49a8d949bccb6', 'after': 'ea5661190ac31b88f8f135f4da5e7398f329849fded11fd20989a9f384e2bb41'}, 'chrome/android/java/src/org/chromium/chrome/browser/settings/SettingsActivity.java': {'before': 'bb5e77887b97705e65b7887806a588dcf749b1a6d3ff0c1fd30f2f03b2353958', 'after': 'f644a360a2f615f93646fcc55e6219e0933f80788b12778ff645183a878eca5c'}, 'chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/browser/ui/appmenu/SandiumPagedMenu.java': {'before': '1be2d67f03f7bd6bb0d0097d9a248527c51d48c6e51549f0f0850f6285edfca5', 'after': 'da1faee9a673d40a4db49da0ab4d7dae3acfce8b6080885125b69876e5a2ab76'}, 'chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/extensions/RawSExtensionsManagerDialog.java': {'before': '519e97574509f5ca958c98b0dd74cebfea764e9132b25188affb82dbc8a0faac', 'after': '241105aeb808a7dc6bde48ebe79f39328e9dc6803b722872a956ef3c6a094249'}}

def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Unexpected motion owner: {path.name}")
    return hashlib.sha256(path.read_bytes()).hexdigest()

def stage(src):
    src = Path(src).resolve()
    patch = Path(__file__).resolve().with_name("raws-ui-interruptible-motion.patch")
    if digest(patch) != PATCH_SHA:
        raise ValueError("Unexpected UI motion patch digest")
    for name, pins in PINS.items():
        if digest(src / name) != pins["before"]:
            raise ValueError("UI motion preimage mismatch: " + name)
    command = ["git", "apply", "--whitespace=error"]
    subprocess.run([*command, "--check", str(patch)], cwd=src, check=True)
    subprocess.run([*command, str(patch)], cwd=src, check=True)
    for name, pins in PINS.items():
        if digest(src / name) != pins["after"]:
            raise ValueError("UI motion postimage mismatch: " + name)
