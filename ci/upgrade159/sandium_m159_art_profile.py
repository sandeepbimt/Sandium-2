#!/usr/bin/env python3
"""Compile observed Sandium ART rules for the exact M159 final release DEX set.

Uses the official, Chromium-DEPS-pinned SDK Profgen. Reuses Chromium's current
MergeDexAndServices DEX numbering for multi-jar builds; binary profiles are
never copied from another build. No signer or private keys are accessed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.parse
import zipfile

PROFILE_ENTRY = "assets/art-profile/baseline.prof"
MAGIC_S = b"pro\0" + b"015\0"
DEX = re.compile(r"classes(?:[2-9]|[1-9][0-9]+)?\.dex\Z")
DESC = r"(?:\[*[ZBSCIJFD]|\[*L[^;\s]+;)"
METHOD = re.compile(r"([HSP]+)(L[^;\s]+;->[^\s(]+\((?:"+DESC+r")*\)(?:V|"+DESC+r"))\Z")
CLASS = re.compile(r"\[*L[^;\s]+;|\[+[ZBSCIJFD]")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def file_digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def read_rules(raw):
    rules={}
    inline=arrays=0
    for line in raw.decode("utf-8").splitlines():
        line=line.strip()
        if not line: continue
        if "+" in line:
            line,suffix=line.split("+",1)
            if not suffix.startswith("]") or not METHOD.fullmatch(line):
                raise ValueError("Unknown inline-cache annotation")
            inline+=1
        method=METHOD.fullmatch(line)
        if method:
            flags,desc=method.groups()
            if len(flags)!=len(set(flags)):
                raise ValueError("Repeated profile flags")
            rules.setdefault(desc,set()).update(flags)
        elif CLASS.fullmatch(line):
            if line.startswith("["):
                # Profgen intentionally cannot represent these runtime array
                # class entries; never mis-report them as retained.
                arrays+=1
            else:
                rules.setdefault(line,set())
        else:
            raise ValueError("Bad exact ART profile descriptor: "+repr(line[:128]))
    if not rules or not any(flags for flags in rules.values()):
        raise ValueError("No usable measured ART methods")
    return rules,inline,arrays

def write_rules(path,rules):
    Path(path).write_text("".join("".join(f for f in "HSP" if f in flags)+desc+"\n"
                                 for desc,flags in sorted(rules.items())),encoding="utf-8")

def check_coverage(wanted,returned):
    actual,inline,arrays=read_rules(returned)
    missing=set(wanted)-set(actual)
    extra=set(actual)-set(wanted)
    flags_loss=[d for d in wanted.keys() & actual.keys()
                if not wanted[d].issubset(actual[d])]
    if missing or extra or flags_loss:
        raise ValueError(f"Strict profile coverage mismatch: missing={len(missing)}, "
                         f"extra={len(extra)}, flag_loss={len(flags_loss)}")
    return {"unique_nonarray_rules":len(wanted),
            "methods":sum(bool(v) for v in wanted.values()),
            "classes":sum(not v for v in wanted.values()),
            "roundtrip_coverage":1.0, "flags_lost":0}

def merged_dex(dex_jars):
    # M159 build/android/gyp/dex.py:MergeDexAndServices names dex files
    # by incoming jar order and lexicographically ordered dex member paths.
    # Service metadata is irrelevant to profgen. Byte contents and names
    # are identical to the final package.
    idx=0
    seen=set()
    for jar in dex_jars:
        with zipfile.ZipFile(jar,"r") as z:
            names=sorted(n for n in z.namelist() if n.endswith(".dex"))
            if len(names)!=len(set(names)):
                raise ValueError("Duplicate input DEX names")
            for name in names:
                dest=name if len(dex_jars)==1 else f"classes{idx+1 if idx>0 else ''}.dex"
                if not DEX.fullmatch(dest) or dest in seen:
                    raise ValueError("Unexpected final DEX member: "+dest)
                data=z.read(name)
                if not data.startswith(b"dex\n"):
                    raise ValueError("Non-DEX member: "+dest)
                seen.add(dest);idx+=1
                yield dest,data
    if "classes.dex" not in seen:
        raise ValueError("Missing primary DEX")

def load_inputs(profile,provenance):
    raw=Path(profile).read_bytes()
    manifest=json.loads(Path(provenance).read_text(encoding="utf-8"))
    expected={"schema","target_kind","profile_sha256","diagnostic_dex_archive_sha256",
              "diagnostic_dex_receipt_sha256","diagnostic_checkout","dex_sha256",
              "r8_mapping_sha256","observed_source_commit","observed_profile_sha256",
              "equivalence_report_sha256"}
    if set(manifest)!=expected or manifest["schema"]!="sandium-m159-art-profile-input-v1" or manifest["target_kind"]!="unsigned_dex_only":
        raise ValueError("Wrong exact unsigned M159 DEX profile provenance schema")
    if digest(raw)!=manifest["profile_sha256"]:
        raise ValueError("Source profile hash mismatch")
    for k in ("profile_sha256","diagnostic_dex_archive_sha256","diagnostic_dex_receipt_sha256",
              "r8_mapping_sha256","observed_profile_sha256","equivalence_report_sha256"):
        if not re.fullmatch("[0-9a-f]{64}",manifest[k]):
            raise ValueError("Missing exact profile provenance SHA: "+k)
    if not re.fullmatch("[0-9a-f]{40}",manifest["diagnostic_checkout"]):
        raise ValueError("Missing exact diagnostic source commit")
    if (manifest["observed_source_commit"]!="c850598ee8eaacce34cdb26e027b7e45bc0d62c2"
            or manifest["observed_profile_sha256"]!="9d773b8a155fa03cb95f813b5293c5a460d9a5294db0aaf65f495c5b0dd8caa0"):
        raise ValueError("Wrong exact original sanitized observed profile lineage")
    ds=manifest["dex_sha256"]
    if (not isinstance(ds,dict) or not ds or set(ds)!={"classes"+(str(i+1) if i else "")+".dex" for i in range(len(ds))}
            or not all(DEX.fullmatch(k) and re.fullmatch("[0-9a-f]{64}",v) for k,v in ds.items())):
        raise ValueError("Incomplete/noncontiguous exact diagnostic DEX SHA receipt")
    rules,inline,arrays=read_rules(raw)
    if inline or arrays:
        raise ValueError("Derived profile contains unsupported inline/array rules")
    return manifest,rules,inline,arrays

def run_profgen(java,classpath,*args):
    subprocess.run([str(java),"-cp",str(classpath),"com.android.tools.profgen.cli.MainKt",
                    *map(str,args)],check=True,timeout=180)

def generate(args):
    manifest,rules,inline,arrays=load_inputs(args.profile,args.provenance)
    out=Path(args.output);report=Path(args.report)
    out.parent.mkdir(parents=True,exist_ok=True);report.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sandium-art-") as d:
        d=Path(d);dexapk=d/"base.apk";hrf=d/"input.prof.txt";prof=d/"baseline.prof";roundtrip=d/"roundtrip.txt"
        hashes={}
        with zipfile.ZipFile(dexapk,"w",compression=zipfile.ZIP_STORED) as z:
            for name,data in merged_dex(args.dex):
                hashes[name]=digest(data);z.writestr(name,data)
        if hashes!=manifest["dex_sha256"]:
            raise ValueError("Candidate DEX differs from exact reviewed diagnostic DEX; do not apply stale obfuscated names.")
        write_rules(hrf,rules)
        run_profgen(args.java,args.classpath,"bin",hrf,"--apk",dexapk,
                    "--profile-format","V0_1_5_S","--output",prof)
        b=prof.read_bytes()
        if not b.startswith(MAGIC_S): raise ValueError("Wrong ART profile format")
        run_profgen(args.java,args.classpath,"dumpProfile","--profile",prof,
                    "--apk",dexapk,"--output",roundtrip)
        stats=check_coverage(rules,roundtrip.read_bytes())
        stats.update(profile_sha256=digest(b),source_profile_sha256=manifest["profile_sha256"],
                     diagnostic_dex_archive_sha256=manifest["diagnostic_dex_archive_sha256"],
                     diagnostic_dex_receipt_sha256=manifest["diagnostic_dex_receipt_sha256"],
                     diagnostic_checkout=manifest["diagnostic_checkout"],
                     equivalence_report_sha256=manifest["equivalence_report_sha256"],
                     dex_sha256=hashes,inline_cache_annotations_omitted=inline,
                     array_class_rules_not_representable=arrays,format="V0_1_5_S",
                     asset=PROFILE_ENTRY)
        out.write_bytes(b)
        report.write_text(json.dumps(stats,sort_keys=True,indent=2)+"\n",encoding="utf-8")
        print("SANDIUM_ART_PROFILE_GENERATED",json.dumps(stats,sort_keys=True),flush=True)

def verify(args):
    manifest,rules,inline,arrays=load_inputs(args.profile,args.provenance)
    apk=Path(args.apk)
    with zipfile.ZipFile(apk) as z:
        if z.namelist().count(PROFILE_ENTRY)!=1:
            raise ValueError("Missing or duplicate embedded native ART profile")
        dex_names=[n for n in z.namelist() if DEX.fullmatch(n)]
        if len(dex_names)!=len(set(dex_names)):
            raise ValueError("Duplicate final DEX names")
        hashes={n:digest(z.read(n)) for n in dex_names}
        if hashes!=manifest["dex_sha256"]: raise ValueError("Final APK DEX SHA mismatch")
        b=z.read(PROFILE_ENTRY)
        if not b.startswith(MAGIC_S): raise ValueError("Bad native ART profile")
    with tempfile.TemporaryDirectory(prefix="sandium-art-verify-") as d:
        d=Path(d);p=d/"baseline.prof";r=d/"roundtrip.txt";p.write_bytes(b)
        run_profgen(args.java,args.classpath,"dumpProfile","--profile",p,
                    "--apk",apk,"--output",r)
        stats=check_coverage(rules,r.read_bytes())
    stats.update(apk_sha256=file_digest(apk),profile_sha256=digest(b),dex_sha256=hashes,
                 source_profile_sha256=manifest["profile_sha256"],
                 diagnostic_dex_archive_sha256=manifest["diagnostic_dex_archive_sha256"],
                 diagnostic_dex_receipt_sha256=manifest["diagnostic_dex_receipt_sha256"],
                 diagnostic_checkout=manifest["diagnostic_checkout"],
                 equivalence_report_sha256=manifest["equivalence_report_sha256"],
                 inline_cache_annotations_omitted=inline,array_class_rules_not_representable=arrays)
    print("SANDIUM_ART_PROFILE_APK_VERIFIED",json.dumps(stats,sort_keys=True),flush=True)
    if args.report: Path(args.report).write_text(json.dumps(stats,indent=2,sort_keys=True)+"\n",encoding="utf-8")

def list_jars(args):
    root=Path(args.source_root).resolve()
    main=Path(args.classpath).resolve()
    lib=main.parent
    todo=[main];seen=set()
    while todo:
        jar=todo.pop()
        if jar in seen: continue
        if not jar.is_file() or not jar.is_relative_to(lib) or not jar.is_relative_to(root):
            raise ValueError("Unreviewed profgen classpath path")
        seen.add(jar)
        with zipfile.ZipFile(jar) as z:
            if "META-INF/MANIFEST.MF" not in z.namelist(): continue
            raw=z.read("META-INF/MANIFEST.MF").decode("utf-8")
        attrs={}
        for line in raw.replace("\r\n","\n").split("\n"):
            if not line: break
            if line.startswith(" "):
                attrs[key]+=line[1:];continue
            key,sep,val=line.partition(": ")
            if not sep: raise ValueError("Malformed JAR manifest")
            attrs[key]=val
        for ref in attrs.get("Class-Path","").split():
            u=urllib.parse.urlsplit(ref)
            if u.scheme or u.netloc or u.query or u.fragment:
                raise ValueError("Unexpected nonlocal classpath")
            child=(jar.parent/urllib.parse.unquote(u.path)).resolve()
            if child.suffix!=".jar": raise ValueError("Non-JAR classpath")
            todo.append(child)
    print(json.dumps(["//"+p.relative_to(root).as_posix() for p in sorted(seen)]))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    for cmd in ("build","verify"):
        q=sub.add_parser(cmd)
        for f in ("profile","provenance","java","classpath"):
            q.add_argument("--"+f,required=True,type=Path)
        q.add_argument("--report",type=Path,required=cmd=="build")
        if cmd=="build":
            q.add_argument("--dex",action="append",required=True,type=Path)
            q.add_argument("--output",required=True,type=Path)
        else:q.add_argument("--apk",required=True,type=Path)
    q=sub.add_parser("list-jars")
    q.add_argument("--classpath",required=True,type=Path)
    q.add_argument("--source-root",required=True,type=Path)
    a=p.parse_args()
    {"build":generate,"verify":verify,"list-jars":list_jars}[a.command](a)

if __name__=="__main__":
    main()
