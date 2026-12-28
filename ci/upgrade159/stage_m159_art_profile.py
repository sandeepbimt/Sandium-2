#!/usr/bin/env python3
"""M159 packaging stage: exact DEX-only-derived ART hint before stock signing.

The profile is derived from identical normalized code, not device-observed
on the candidate. The target compatibility manifest pins exact final DEX.
Original signing action and keys, DEX layout and profile-independent policy
remain unchanged. Full GN/CI and device verification are still required.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import runpy

RULES=Path("build/config/android/rules.gni")
INTERNAL=Path("build/config/android/internal_rules.gni")
HELPER=Path("build/android/gyp/sandium_art_profile.py")
PROFILE=Path("chrome/android/sandium_art_profile_derived.txt")
PROVENANCE=Path("chrome/android/sandium_art_profile_derived_exact_dex.json")
DERIVATION=Path("chrome/android/sandium_art_profile_derivation.json")
HELPER_SHA="a7816817e7099c516dfe6830f8fb16112c08664d3fa7970151c40cae4d46592f"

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
        _sandium_art_hrf = "//chrome/android/sandium_art_profile_derived.txt"
        _sandium_art_provenance = "//chrome/android/sandium_art_profile_derived_exact_dex.json"
        _sandium_art_derivation = "//chrome/android/sandium_art_profile_derivation.json"
        _sandium_profgen_cp = "__SANDIUM_CLASSPATH__"
        action(_sandium_art_target) {
          script = "//build/android/gyp/sandium_art_profile.py"
          deps = [ _final_dex_target_dep ]
          inputs = _final_dex_paths + java_paths_for_inputs + [
                     _sandium_art_hrf,
                     _sandium_art_provenance,
                     _sandium_art_derivation,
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
    if "_sandium_art_derivation" in s or "_sandium_art_target" in s:raise ValueError("ART profile already staged")
    block=DEX_STAGE.replace("__SANDIUM_CLASSPATH__",cp).replace(
        "__SANDIUM_JARS__","\n".join("                     \""+j+"\"," for j in jars))
    out=once(s,DEX_ANCHOR,DEX_ANCHOR+block)
    out=once(out,APK_ANCHOR,APK_STAGE+APK_ANCHOR)
    if once(once(out,APK_STAGE+APK_ANCHOR,APK_ANCHOR),DEX_ANCHOR+block,DEX_ANCHOR).encode()!=raw:
        raise ValueError("Unexpected GN change outside reviewed scope")
    return out.encode()

def transform_internal(raw):
    s=raw.decode("utf-8")
    if "invoker.extra_asset_inputs" in s:raise ValueError("ART asset inputs already staged")
    out=once(s,ASSET_ANCHOR,ASSET_ANCHOR+ASSET_STAGE)
    if once(out,ASSET_ANCHOR+ASSET_STAGE,ASSET_ANCHOR).encode()!=raw:
        raise ValueError("Unexpected packaging change outside input annotation")
    return out.encode()

def need(v,m):
    if not v:raise ValueError(m)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--admission",type=Path,required=True)
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    root=a.source.resolve(strict=True);repo=a.admission.resolve().parents[2]
    admission=json.loads(a.admission.read_bytes());art=admission["art"]
    need(admission["approved"] is True and admission["mode"]=="full" and admission["chromium"]=="d5259508ce2741a8a95a777bc5322901f84ffbf2" and art["approved"] is True,"wrong fresh M159 ART admission")
    def pinned(field):
        rel=art[field];path=repo/rel
        need(path.is_file() and path.resolve()==path and path.is_relative_to(repo),"unsafe/missing exact ART input")
        data=path.read_bytes();need(sha(data)==admission["pinned_files"][rel],"wrong exact pinned ART input "+field);return path,data
    hp,helper=pinned("helper_path");profile,raw=pinned("profile_path");provenance,manifest=pinned("exact_profile_input_path")
    dp,derived=pinned("derivation_path");rp,recraw=pinned("dex_receipt_path")
    ep,eqraw=pinned("equivalence_report_path");op,obs=pinned("observed_profile_path")
    need(sha(helper)==HELPER_SHA and sha(manifest)==art["exact_profile_input_sha256"] and sha(recraw)==art["target_dex_receipt_sha256"],"wrong exact M159 ART compiler or DEX input")
    mod=runpy.run_path(str(hp));exact,rules,inline,arrays=mod["load_inputs"](profile,provenance)
    source_rules,_,_=mod["read_rules"](obs)
    need(sha(obs)==exact["observed_profile_sha256"] and all(k in source_rules and flags==source_rules[k] for k,flags in rules.items()),"derived profile is not exact observed-rule subset with unchanged flags")
    rec=json.loads(recraw);audit=json.loads(derived)
    need(rec["schema"]=="sandium-m159-dex-export-v1" and rec["target_kind"]=="unsigned_dex_only" and rec["apk_produced"] is False and rec["signing_attempted"] is False and rec["chromium"]==admission["chromium"] and rec["checkout"]=="c33fe569d1a2ee3114af38da0b95e0f8341bdcb5" and rec["admission_sha256"]=="899ac8d4b819679bdcbfebe1504ac996e0a817c05b0b3876ab22d64e849f36c4","invalid exact M159 DEX-only receipt")
    need(exact["diagnostic_dex_receipt_sha256"]==sha(recraw) and exact["diagnostic_checkout"]==rec["checkout"] and exact["diagnostic_dex_archive_sha256"]==rec["dex_archive_sha256"] and exact["r8_mapping_sha256"]==rec["r8_mapping_sha256"] and exact["dex_sha256"]==rec["dex_sha256"]==art["dex_sha256"] and exact["equivalence_report_sha256"]==sha(eqraw),"wrong actual M159 DEX/profile lineage")
    need(rec["overlay_sha256"]==admission["reviewed_overlay"]["sha256"] and rec["args_sha256"]==admission["args_sha256"],"DEX/ART source or args differs from final")
    need(audit["schema"]=="sandium-m159-derived-art-v1" and audit["profile_origin"]=="derived_static_dex_equivalence_not_runtime_observed_on_candidate" and audit["selection"]=="direct" and audit["target_exact_dex_profile_input"]==exact and audit["rule_subset_of_source"] is True and audit["private_urls_or_content"] is False and audit["audit_source_sha256"]=="1f31867614836f83a8f11b59509c9efd41a882d712a610d2c69b9580712b6424" and audit["equivalence_report_sha256"]==sha(eqraw),"wrong reviewed semantic equivalence proof")
    need(audit["methods"]==sum(bool(v) for v in rules.values()) and audit["owner_classes"]==sum(not v for v in rules.values()) and inline==arrays==0,"wrong actual derived ART counts")
    need(audit["audit_dependencies_sha256"]=={"dexlib2-2.5.2.jar":"5a5c8982d8bd7d6e3bb1a0713049e3c78b719ec32b20f6b619885cec30a0dd61","guava-27.1-android.jar":"686404f2d1d4d221911f96bd627ff60dac2226a5dfa6fb8ba517073eb97ec0ef","jsr305-3.0.2.jar":"766ad2a0783f2687962c8ad74ceecc38a28b9f72a2d085ee438b7813e928d0c7"},"wrong audited equivalence dependencies")
    cp=root/"third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar"
    need(cp.is_file(),"missing pinned M159 SDK Profgen")
    cp_gn="//"+cp.resolve().relative_to(root).as_posix()
    jars=json.loads(subprocess.check_output([sys.executable,str(hp),"list-jars","--classpath",str(cp),"--source-root",str(root)],text=True,timeout=30))
    need(jars and cp_gn in jars and len(jars)==len(set(jars)),"wrong Profgen classpath dependencies")
    need({j:sha((root/j[2:]).read_bytes()) for j in jars}==rec["profgen_jars_sha256"],"Profgen tool bytes changed from diagnostic")
    need(sha((root/"third_party/jdk/current/release").read_bytes())==rec["jdk_release_sha256"],"JDK release differs from DEX diagnostic")
    for f,pre in ((RULES,art["rules_pre_sha256"]),(INTERNAL,art["internal_pre_sha256"])):
        need((root/f).is_file() and (root/f).resolve()==root/f and sha((root/f).read_bytes())==pre,"wrong exact reviewed M159 ART GN preimage")
    outputs={RULES:transform_rules((root/RULES).read_bytes(),cp_gn,jars),
             INTERNAL:transform_internal((root/INTERNAL).read_bytes()),
             HELPER:helper,PROFILE:raw,PROVENANCE:manifest,DERIVATION:derived}
    need(sha(outputs[RULES])==art["rules_post_sha256"] and sha(outputs[INTERNAL])==art["internal_post_sha256"],"wrong exact reviewed M159 ART GN postimage")
    for f in (HELPER,PROFILE,PROVENANCE,DERIVATION):
        need(not (root/f).is_symlink() and not (root/f).exists(),"refuse stale/unrelated ART source overwrite")
    for f,body in outputs.items():
        if not a.check:(root/f).write_bytes(body)
        print("M159_ART_PROFILE_STAGE",str(f),sha(body),flush=True)
    print("M159_ART_PROFGEN_CLASSPATH="+cp_gn,flush=True)

if __name__=="__main__":
    main()
