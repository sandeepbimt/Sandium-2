#!/usr/bin/env python3
"""QA packaging-only candidate: add verified native ART profile pre-signing.

Input runtime profile must come from the *same exact final DEX bytes* as the
candidate. Existing signing action and keys remain unchanged. Full GN/CI
compile and device installation are still required. No blanket ART setting.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

RULES=Path("build/config/android/rules.gni")
INTERNAL=Path("build/config/android/internal_rules.gni")
HELPER=Path("build/android/gyp/sandium_art_profile.py")
PROFILE=Path("chrome/android/sandium_art_profile_observed.txt")
PROVENANCE=Path("chrome/android/sandium_art_profile_provenance.json")
HELPER_SHA="b14cdede66778821abe3098f7b1be28737fe7cd2c26783767025633bdb760199"

DEX_ANCHOR='''      _final_dex_target_dep = ":$_final_dex_target_name"
'''
DEX_STAGE='''

      # Sandium QA only, exact release DEX profile generated before APK signing.
      # No R8 layout/startup profile change; the profiled DEX must be byte-identical.
      if (_template_name == "chrome_public_apk" &&
          _final_apk_path == "$root_build_dir/apks/ChromePublic.apk") {
        _sandium_art_target = "${_template_name}__sandium_art_profile"
        _sandium_art_binary = "$target_out_dir/${_template_name}.sandium-art.prof"
        _sandium_art_report = "$target_out_dir/${_template_name}.sandium-art.json"
        _sandium_art_hrf = "//chrome/android/sandium_art_profile_observed.txt"
        _sandium_art_provenance = "//chrome/android/sandium_art_profile_provenance.json"
        _sandium_profgen_cp = "__SANDIUM_CLASSPATH__"
        action(_sandium_art_target) {
          script = "//build/android/gyp/sandium_art_profile.py"
          deps = [ _final_dex_target_dep ]
          inputs = _final_dex_paths + java_paths_for_inputs + [
                     _sandium_art_hrf,
                     _sandium_art_provenance,
                   ] + [
__SANDIUM_JARS__
                   ]
          outputs = [
            _sandium_art_binary,
            _sandium_art_report,
          ]
          args = [
            "build",
            "--profile",
            rebase_path(_sandium_art_hrf, root_build_dir),
            "--provenance",
            rebase_path(_sandium_art_provenance, root_build_dir),
            "--java",
            rebase_path("$android_jdk_home/bin/java", root_build_dir),
            "--classpath",
            rebase_path(_sandium_profgen_cp, root_build_dir),
            "--output",
            rebase_path(_sandium_art_binary, root_build_dir),
            "--report",
            rebase_path(_sandium_art_report, root_build_dir),
          ]
          foreach(_dex, _final_dex_paths) {
            args += [
              "--dex",
              rebase_path(_dex, root_build_dir),
            ]
          }
        }
      }
'''
APK_ANCHOR='''        output_apk_path = _final_apk_path
'''
APK_STAGE='''        if (defined(_sandium_art_target)) {
          # Native ART Service embedded profile, not Jetpack dexopt asset.
          extra_assets = [
            rebase_path(_sandium_art_binary, root_build_dir) +
                ":art-profile/baseline.prof",
          ]
          extra_asset_inputs = [ _sandium_art_binary ]
          deps += [ ":$_sandium_art_target" ]
        }

'''
ASSET_ANCHOR='''    if (defined(invoker.extra_assets)) {
      _args += [ "--assets=${invoker.extra_assets}" ]
    }
'''
ASSET_STAGE='''    if (defined(invoker.extra_asset_inputs)) {
      # Ensure generated asset files are declared before the existing signing action.
      _inputs += invoker.extra_asset_inputs
    }
'''

def sha(data):return hashlib.sha256(data).hexdigest()

def once(s,a,b):
    if s.count(a)!=1:raise ValueError("Unexpected reviewed GN anchor "+repr(a[:100]))
    return s.replace(a,b,1)

def transform_rules(raw,cp,jars):
    s=raw.decode("utf-8")
    block=DEX_STAGE.replace("__SANDIUM_CLASSPATH__",cp).replace(
        "__SANDIUM_JARS__","\n".join("                     \""+j+"\"," for j in jars))
    out=once(s,DEX_ANCHOR,DEX_ANCHOR+block)
    out=once(out,APK_ANCHOR,APK_STAGE+APK_ANCHOR)
    if once(once(out,APK_STAGE+APK_ANCHOR,APK_ANCHOR),DEX_ANCHOR+block,DEX_ANCHOR).encode()!=raw:
        raise ValueError("Unexpected GN change outside reviewed scope")
    return out.encode()

def transform_internal(raw):
    s=raw.decode("utf-8")
    out=once(s,ASSET_ANCHOR,ASSET_ANCHOR+ASSET_STAGE)
    if once(out,ASSET_ANCHOR+ASSET_STAGE,ASSET_ANCHOR).encode()!=raw:
        raise ValueError("Unexpected packaging change outside input annotation")
    return out.encode()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("profile",type=Path)
    p.add_argument("provenance",type=Path)
    p.add_argument("--helper",type=Path,default=Path(__file__).with_name("sandium_art_profile.py"))
    p.add_argument("--check",action="store_true")
    a=p.parse_args();root=a.source.resolve()
    helper=a.helper.read_bytes();raw=a.profile.read_bytes();manifest=a.provenance.read_bytes()
    if sha(helper)!=HELPER_SHA:raise ValueError("Wrong reviewed profile compiler")
    if json.loads(manifest).get("profile_sha256")!=sha(raw):raise ValueError("Wrong recorded source profile")
    cp=root/"third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar"
    if not cp.is_file():raise ValueError("Missing pinned Chromium Android SDK Profgen")
    cp_gn="//"+cp.resolve().relative_to(root).as_posix()
    jars=json.loads(subprocess.check_output([sys.executable,str(a.helper),"list-jars",
              "--classpath",str(cp),"--source-root",str(root)],text=True,timeout=30))
    if not jars or cp_gn not in jars or len(jars)!=len(set(jars)):
        raise ValueError("Incomplete pinned Profgen JAR deps")
    for f in (RULES,INTERNAL):
        if (root/f).is_symlink() or not (root/f).is_file():
            raise ValueError("Missing exact reviewed source "+str(f))
    outputs={RULES:transform_rules((root/RULES).read_bytes(),cp_gn,jars),
             INTERNAL:transform_internal((root/INTERNAL).read_bytes()),
             HELPER:helper, PROFILE:raw, PROVENANCE:manifest}
    for f in (HELPER,PROFILE,PROVENANCE):
        if (root/f).is_symlink() or ((root/f).exists() and (root/f).read_bytes()!=outputs[f]):
            raise ValueError("Refusing unrelated file overwrite "+str(f))
    for f,body in outputs.items():
        if not a.check:(root/f).write_bytes(body)
        print("SANDIUM_ART_PROFILE_STAGE",str(f),sha(body),flush=True)
    print("SANDIUM_ART_PROFGEN_CLASSPATH="+cp_gn,flush=True)

if __name__=="__main__":
    main()
