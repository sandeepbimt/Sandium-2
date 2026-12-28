#!/usr/bin/env python3
"""Opt-in official M159 ARM64 orderfile without changing args.gn/cache identity.

Uses the already-required official public CIPD package for Android ARM64 PGO,
not an external binary/profile. Only the native link configuration changes.
No signing, restore/archive logic, or artifact contents are modified by stage.
Do not integrate until startup gate candidate is evaluated.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile
import zlib

FILE = Path("build/config/compiler/BUILD.gn")
PRE = "925dbcbcc5139268fe71b59a20fd667c6f5aec843988636d4643f9bdbc5e22b2"
POST = "7c53cdb496bce85874d556922616a593d5220343bd9c32bba431e5573a05a425"
TOKEN_FILE = Path("chrome/build/android-arm64.orderfile.txt")
TOKEN = b"KMLBYI5RSGeQI-UkbFzNRoitso6HABIzACTi7fW24LcC\n"
DIR = Path("chrome/android/orderfiles/arm64")
# Exact central-directory values from official public package token, verified
# through a bounded 65536-byte tail; installer itself verifies instance hash.
ENTRIES = {
    "orderfile.arm64.out": (10754138, 0x2c872429),
    "pgo_profile.arm64.profdata": (241974336, 0xa670e282),
}
OLD = """        } else if (current_cpu == "arm" || current_cpu == "x86") {
          chrome_orderfile_path =
              "//chrome/android/orderfiles/arm/orderfile.arm.out"
        }
      }
    }
  }
}
"""
NEW = """        } else if (current_cpu == "arm" || current_cpu == "x86") {
          chrome_orderfile_path =
              "//chrome/android/orderfiles/arm/orderfile.arm.out"
        }
      } else if (is_desktop_android && is_official_build &&
                 target_cpu == "arm64" && current_cpu == "arm64") {
        # Sandium public ARM64 uses the same pinned CIPD orderfile as its
        # existing phase-2 PGO profile. No secondary ABI or debug override.
        chrome_orderfile_path =
            "//chrome/android/orderfiles/arm64/orderfile.arm64.out"
      }
    }
  }
}
"""
def sha(b): return hashlib.sha256(b).hexdigest()

def transform(data):
    if sha(data) != PRE:
        raise ValueError("Unexpected exact compiler GN preimage")
    source=data.decode("utf-8")
    if source.count(OLD)!=1:
        raise ValueError("Orderfile anchor mismatch")
    changed=source.replace(OLD,NEW,1)
    if changed.count(NEW)!=1 or changed.replace(NEW,OLD,1).encode()!=data:
        raise ValueError("Non-reversible native orderfile insertion")
    if sha(changed.encode()) != POST:
        raise ValueError("Unexpected exact M159 compiler GN postimage")
    return changed.encode()

def validate_pair(root):
    token=root/TOKEN_FILE
    if token.is_symlink() or token.read_bytes()!=TOKEN:
        raise ValueError("Wrong exact public ARM64 CIPD package token")
    profile_dir=root/DIR
    if profile_dir.is_symlink() or not profile_dir.is_dir():
        raise ValueError("Pinned Android ARM64 profile/orderfile directory absent")
    receipt={}
    for name,(size,crc_expected) in ENTRIES.items():
        path=profile_dir/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=size:
            raise ValueError("Wrong/missing pinned package entry: "+name)
        h=hashlib.sha256(); crc=0; seen=0
        with path.open("rb") as f:
            for block in iter(lambda:f.read(1024*1024),b""):
                h.update(block); crc=zlib.crc32(block,crc); seen+=len(block)
        if seen!=size or crc!=crc_expected:
            raise ValueError("Pinned package entry content mismatch: "+name)
        receipt[name]={"bytes":seen,"crc32":f"{crc:08x}","sha256":h.hexdigest()}
    return receipt

def stage(root, check=False):
    path=root/FILE
    if path.is_symlink():
        raise ValueError("Symlinked compiler configuration refused")
    data=path.read_bytes()
    post=transform(data)
    receipt=validate_pair(root)
    if not check:
        path.write_bytes(post)
    print("SANDIUM_ARM64_ORDERFILE_STAGE_READY=1",sha(post),json.dumps(receipt,sort_keys=True),flush=True)

def verify_resolved_args(pgo,path,ldflags):
    if not re.search(r"(?m)^chrome_pgo_phase\s*=\s*2\s*$",pgo):
        raise ValueError("Expected existing phase-2 native PGO")
    if not re.search(r'(?m)^chrome_orderfile_path\s*=\s*"//chrome/android/orderfiles/arm64/orderfile\.arm64\.out"\s*$',path):
        raise ValueError("Expected exact resolved ARM64 linker orderfile")
    if ldflags.count("--symbol-ordering-file")!=1 or not re.search(
            r"(?m)^.*chrome/android/orderfiles/arm64/orderfile\.arm64\.out\s*$",ldflags):
        raise ValueError("libchrome does not use exactly one expected linker orderfile")
    return True

def verify_gn(gn,out,root):
    def call(*args):
        return subprocess.check_output([str(gn),*map(str,args)],cwd=root,text=True,timeout=90)
    pgo=call("args",out,"--list=chrome_pgo_phase","--short")
    order=call("args",out,"--list=chrome_orderfile_path","--short")
    ldflags=call("desc",out,"//chrome/android:libchrome","ldflags")
    verify_resolved_args(pgo,order,ldflags)
    print("SANDIUM_ARM64_ORDERFILE_LINK_FLAGS_VERIFIED=1",flush=True)

def verify_apk(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if "lib/arm64-v8a/libchrome.so" not in names:
            raise ValueError("Expected final ARM64 libchrome")
        if any(n.rsplit("/",1)[-1] in ENTRIES for n in names):
            raise ValueError("Native optimization inputs should not be distributed in APK")
    print("SANDIUM_ARM64_ORDERFILE_NOT_PACKAGED=1",flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("--check",action="store_true")
    ap.add_argument("--verify-gn",type=Path)
    ap.add_argument("--out",type=Path)
    ap.add_argument("--verify-apk",type=Path)
    a=ap.parse_args()
    if a.verify_gn:
        if not a.out: ap.error("--verify-gn requires --out")
        verify_gn(a.verify_gn,a.out,a.root)
    elif a.verify_apk: verify_apk(a.verify_apk)
    else: stage(a.root,a.check)
