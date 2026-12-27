#!/usr/bin/env python3
"""Independent held metrics candidate native object proof (no build/CI/signing).
Run on exact generated Chromium source and output after a reviewed successful
compile. Requires actual LLVM object call references and exact Ninja edges;
does not infer call targets from source comments or stripped APK strings.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

BASE_COMMIT = "ad1ec80b5c414ddbc45e746e85eb8955cd3efd88"
M158 = "52bdd21723d5db0c9ab11716d38feac74828cf84"
POST = {
 "components/signin/core/browser/account_investigator.cc": "93cd5d84a36ecf4baf07370bdbdccd0c93ccc695e9bf138c3738eb2504c93907",
 "components/sync/service/sync_session_durations_metrics_recorder.cc": "469fc6ad204ff62fe64b2ae86a3531f2feed3e3896f66b4de0d31a5357607b16",
}
UNCHANGED = {
 "components/signin/public/identity_manager/identity_manager.cc": "6ec0c150eb7a38f28f30085713d9d3f6d99ab7dff917cb675660e2053cf3122c",
 "components/signin/public/base/signin_switches.cc": "0e14dfdb0e670b92680d81d9339648af540ae80979e20bc2cdc92453bb4b669c",
}
CACHE = "signin::IdentityManager::GetCachedAccountsInCookieJar() const"
FETCH = "signin::IdentityManager::GetAccountsInCookieJar() const"
OBJECTS = {
 "components/signin/core/browser/account_investigator.cc": "obj/components/signin/core/browser/browser/account_investigator.o",
 "components/sync/service/sync_session_durations_metrics_recorder.cc": "obj/components/sync/service/service/sync_session_durations_metrics_recorder.o",
}
GRAPHS = {
 "components/signin/core/browser/account_investigator.cc": "obj/components/signin/core/browser/browser.ninja",
 "components/sync/service/sync_session_durations_metrics_recorder.cc": "obj/components/sync/service/service.ninja",
}
GRAPH_DIRS = {
 "components/signin/core/browser/account_investigator.cc": "obj/components/signin/core/browser",
 "components/sync/service/sync_session_durations_metrics_recorder.cc": "obj/components/sync/service",
}
def need(cond,msg):
    if not cond: raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def fsha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
      for chunk in iter(lambda:f.read(1<<20),b""):h.update(chunk)
    return h.hexdigest()
def safe_file(root,rel):
    p=root/rel
    need(p.is_file() and not p.is_symlink() and p.resolve().relative_to(root).as_posix()==rel,"Invalid exact path: "+rel)
    return p
def parse_symbols(raw):
    symbols=set()
    for line in raw.decode("utf-8").splitlines():
      m=re.fullmatch(r"\s*U\s+(.+?)\s*",line)
      if m:symbols.add(m.group(1))
    need(CACHE in symbols and FETCH not in symbols,"Metrics object must reference cached getter, not network-triggering getter")
    # Do not log thousands of unrelated symbols; just the selected proof.
    return {"cached_getter_undefined_reference":True,"network_getter_undefined_reference":False,
      "undefined_symbol_count":len(symbols),"nm_stdout_sha256":digest(raw)}
def locate_compile_edge(src,out,rel):
    target=safe_file(src,rel)
    d=out/GRAPH_DIRS[rel]
    need(d.is_dir() and d.resolve().relative_to(out).as_posix()==GRAPH_DIRS[rel],"Unexpected object graph dir")
    hits=[]
    for graph in sorted(d.glob("*.ninja")):
      need(graph.is_file() and not graph.is_symlink() and graph.stat().st_size<=64<<20,"Unexpected Ninja graph")
      raw=graph.read_bytes()
      for line in re.sub(rb"\$\r?\n[ \t]*",b"",raw).splitlines():
        if not line.startswith(b"build ") or b": " not in line:continue
        outputs,inputs=line[6:].split(b": ",1)
        parts=inputs.split()
        if len(parts)<2 or not re.fullmatch(rb"[A-Za-z_0-9]*cxx[A-Za-z_0-9]*",parts[0]):continue
        try: owner=(out/parts[1].decode("utf-8")).resolve()
        except Exception:continue
        if owner!=target:continue
        names=[n.decode("utf-8") for n in outputs.split() if n.endswith(b".o")]
        need(len(names)==1,"Unexpected object output set for "+rel)
        obj=safe_file(out,names[0])
        need(names[0]==OBJECTS[rel] and graph.relative_to(out).as_posix()==GRAPHS[rel],"Unexpected exact metrics native object or graph name")
        with obj.open("rb") as f:head=f.read(20)
        if head.startswith(b"\x7fELF"):
          need(head[4:6]==b"\x02\x01" and int.from_bytes(head[18:20],"little")==183,"Non-AArch64 ELF")
        else:need(head.startswith((b"BC\xc0\xde",b"\xde\xc0\x17\x0b")),"Invalid LLVM object format")
        hits.append((obj,graph,digest(raw),digest(line)))
    need(len(hits)==1,"Exact object compile edge not unique: "+rel)
    return hits[0]
def prove(src,out,apk,candidate_commit):
    need(re.fullmatch(r"[0-9a-f]{40}",candidate_commit) and candidate_commit!=BASE_COMMIT,"Invalid candidate checkout")
    src=src.resolve(strict=True);out=out.resolve(strict=True);apk=apk.resolve(strict=True)
    need(apk.is_file() and out.is_dir() and src.is_dir(),"Missing exact compile input")
    head=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True,timeout=20).strip()
    need(head==M158,"Wrong pinned Chromium revision")
    for rel,h in {**POST,**UNCHANGED}.items():need(fsha(safe_file(src,rel))==h,"Final source drift: "+rel)
    tool_dir=(src/"third_party/llvm-build/Release+Asserts/bin").resolve(strict=True)
    need(tool_dir.relative_to(src).as_posix()=="third_party/llvm-build/Release+Asserts/bin","Unexpected compiler binary directory")
    nm_path=tool_dir/"llvm-nm"
    nm=nm_path.resolve(strict=True)
    need(nm.is_file() and nm.parent==tool_dir,"Compiler nm path escaped pinned toolchain")
    owners={}
    for rel in POST:
      obj,graph,ghash,ehash=locate_compile_edge(src,out,rel)
      raw=subprocess.check_output([str(nm),"--undefined-only","--demangle",str(obj)],timeout=60)
      owners[rel]={"source_sha256":POST[rel],"object_path":obj.relative_to(out).as_posix(),
          "object_sha256":fsha(obj),"object_bytes":obj.stat().st_size,
          "ninja_graph":graph.relative_to(out).as_posix(),"ninja_graph_sha256":ghash,
          "ninja_edge_sha256":ehash,**parse_symbols(raw)}
    return {"schema":"sandium-2004-metrics-native-calls-v1","base_checkout":BASE_COMMIT,
      "candidate_checkout":candidate_commit,"chromium_revision":M158,"apk_sha256":fsha(apk),
      "source_post_sha256":POST,"unchanged_identity_source_sha256":UNCHANGED,
      "llvm_nm_sha256":fsha(nm),"llvm_nm_resolved_name":nm.name,"owners":owners,"actual_native_object_call_targets_verified":True,
      "runtime_verified":False,"linked_callsites_not_proven_by_stripped_elf_alone":True}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--src",required=True,type=Path);p.add_argument("--out",required=True,type=Path);p.add_argument("--apk",required=True,type=Path);p.add_argument("--candidate-commit",required=True)
    a=p.parse_args();print(json.dumps(prove(a.src,a.out,a.apk,a.candidate_commit),sort_keys=True,indent=2))
if __name__=="__main__":main()
