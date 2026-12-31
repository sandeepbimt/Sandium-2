#!/usr/bin/env python3
"""HELD strict production native-link-only diagnostic, C remains disabled.

Must pin actual independently verified #2107 native proof before commit.
Full stock libchrome.so graph is a separate fact from independently complete
header/ABI dependency closure. No signing or APK target, no cache publication.
"""
import hashlib
import gzip
import shutil
import json
import os
import re
import runpy
import stat
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import full_workspace_backup as b
import reconstructed_readback as rr
import resolve_native_owners as resolver
import sdm2c_first_raster_shadow_native_outofline_retry as n

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/"ci/upgrade159"
BRANCH="experiment/sandium-m159-sdm2c-first-raster-shadow-native-link-dec31"
JOB="m159-sdm2c-first-raster-shadow-native-link"
PARENT="addc3a9638c07d4d497716d62bd840e317221ef0"
PARENT_TREE="0eb7bab00e7e06d780a6615b4320816cf1ad0352"
PARENT_CONFIG="ada49885d0f50ceb442d33fa51a330c36df5802b"
CONFIG="bcc3821abeb98b4ff231404995d2d3bbb3ec3b03"
NATIVE_PROOF="sdm2c-first-raster-shadow-native-proof-2107.json"
NATIVE_PROOF_SHA="a74af3e667b1e573d898a13844037c1e408ce6be882887598dc906f6fdc8ab75"
NATIVE_PARENT_SCRIPT_SHA="6a05ea3f8508f235a8ad5f023e5b75774a8235a5118c2106d0319113ccb2e0af"
DELTA={"M\t.circleci/config.yml",
       "A\tci/upgrade159/sdm2c_first_raster_shadow_native_link.py",
       "A\tci/upgrade159/"+NATIVE_PROOF}
REPORT=ROOT/"artifacts/sdm2c-first-raster-shadow-native-link"
TARGET="libchrome.so"
SLICES=2
SLICE_SECONDS=2400
MAX_JOURNAL_BYTES=512*1024**2
MAX_COMPRESSED_JOURNAL_BYTES=128*1024**2
HEX=re.compile(r"[0-9a-f]{64}\Z")
OBJ=re.compile(r"obj/[A-Za-z0-9_./+-]+\.o\Z")
REMOTE_PIN="935073af8fba037d454cc5579a2a4d00f5c612478972299259d724277ca8f7c8"
VERIFIER_PIN="75e2d64260f2f5e5a641d42b28ec74b4a7db23efa648e6dc38ec3d19ac133516"
GATES_PIN="bdd57e4776dbf30bad9f3aea16837ee661246fd99eb1ada2399e6da94dbabd9f"
ORDER_PIN="ee9d9cfa9aef8c3b361a909859a8f721b965b362f1f86a4ce7b54eb005d1de6b"
SIGNING_GRAPH_PIN="e463c070a8f099ca1e5372337defa685ce726f391e6b1ded8a8ffeb0cf9c2c33"
BACKEND_SOURCE_SHA="51f1fb45513ae50f988109b255256efe61bfe2cd8810a202a6ad0a5709a19238"
WORKER_IMAGE="docker://gcr.io/chops-public-images-prod/rbe/siso-chromium/linux@sha256:2ab815965d0886100cec5495c53757698d7c73fa21b344b42ff182234391e47a"

def expected_sources(c,h,a,m,retry):
    final={}
    for d in (c,h,a):
        final.update({k:v[1] for k,v in d["source_postimages"].items()})
    final.update({k:v["post_sha256"] for k,v in m["files"].items()})
    final.update(n.VIRTUAL_OWNER_PINS)
    final.update({k:v["post_sha256"] for k,v in retry["files"].items()})
    return final

def validate_native_proof(q,state):
    c,h,a,parent,m,old,prior_owners,parent_objects=state
    retry,prior_graph=n.validate_retry(m,prior_owners)
    want={"schema":"sandium-m159-sdm2c-first-raster-shadow-native-outofline-retry-v1",
          "checkout":PARENT,"parent":n.RETRY_PARENT,"pipeline_number":2107,"baseline_pipeline":2046,
          "retry_of_native_pipeline":n.RETRY_PIPELINE,
          "retry_correction_patch_sha256":n.SHA[n.RETRY_PATCH],
          "retry_correction_manifest_sha256":n.SHA[n.RETRY_MANIFEST],
          "prior_2104_owner_graph_sha256":n.SHA[n.RETRY_GRAPH],
          "owner_graph_sha256":n.SHA[n.RETRY_GRAPH],
          "failed_2104_log_sha256":n.FAILED_LOG_SHA,
          "parent_trace_pipeline":2089,"prior_signed_trace_receipt_sha256":n.SHA[n.PARENT_RECEIPT],
          "manifest_sha256":n.SHA[n.SHADOW_MANIFEST],"patch_sha256":n.SHA[n.SHADOW_PATCH],
          "original_apk_sha256":rr.APK_SHA,"native_compile_exit_code":0,
          "original_args_sha256":"a507108637e45b5ca1043ba7b006b6f332e5c13ecc60065067c8ed351765d640"}
    b.need(all(q.get(k)==v for k,v in want.items()),"wrong independent #2107 receipt identity")
    for k in ("native_compile_verified","original_apk_unchanged","original_libchrome_unchanged",
              "shadow_only","candidate_c_rendering_DISABLED","original_safe_gate_unchanged_source_proof",
              "same_2104_native_owner_graph_verified"):
        b.need(q.get(k) is True,"unverified #2107 required native flag "+k)
    for k in ("native_link_attempted","abi_safe_link_verified","all_reachable_header_dependents_proven",
              "full_header_closure_proven","apk_produced","apk_published","signing_attempted",
              "runtime_verified","quality_gate_complete"):
        b.need(q.get(k) is False,"invalid #2107 native-only scope "+k)
    for k in ("owner_graph_sha256","dependency_audit_sha256","source_postimages_sha256",
              "native_command_sha256","native_compile_log_sha256","new_object_roster_sha256",
              "old_object_roster_sha256","original_libchrome_sha256"):
        b.need(HEX.fullmatch(q[k]) is not None,"wrong #2107 receipt hash "+k)
    b.need(q["native_compile_log_bytes"]>0 and
           q["prior_patch_sha256"]=={k:n.SHA[k] for k in (n.C_PATCH,n.HIDDEN_PATCH,n.ALPHA_PATCH)},
           "wrong #2107 exact prior source chain/log")
    source=expected_sources(c,h,a,m,retry)
    b.need(set(q["source_postimages"])==set(source) and
           all(q["source_postimages"][k][0]==v for k,v in source.items()) and
           q["source_postimages"][n.NEW_HEADER][1]==0o644,"wrong #2107 exact source postimages")
    owners={o["target"]:o for o in q["owners"]}
    required={o["source"] for o in prior_owners.values()}|n.SHADOW_SOURCES|n.VIRTUAL_OWNERS
    b.need(len(owners)==len(q["owners"])==len(required)==16 and
           {o["source"] for o in owners.values()}==required and
           {k:owners.get(k) for k in prior_owners}==prior_owners and
           q["direct_targets"]==prior_graph["targets"]==sorted(owners) and
           q["owners"]==prior_graph["owners"],"wrong #2107 direct native graph")
    for o in owners.values():
        resolver.target_name(o["target"])
        b.need(HEX.fullmatch(o["graph_sha256"]) and HEX.fullmatch(o["edge_sha256"]),
               "wrong #2107 graph edge hash")
    targets=q["targets"];extras=q["compiled_extra_targets"]
    b.need(targets==sorted(set(targets)) and len(targets)<=32 and
           set(targets)==set(owners)|set(extras) and set(owners).isdisjoint(extras) and
           set(targets)==set(q["old_objects"])==set(q["new_objects"]),
           "wrong #2107 bounded object target proof")
    for t in targets:
        resolver.target_name(t)
        b.need(HEX.fullmatch(q["old_objects"][t]) and HEX.fullmatch(q["new_objects"][t]),
               "wrong #2107 object hash")
    b.need(q["prior_nine_baseline_objects"]==old and q["prior_nine_parent_objects"]==parent_objects and
           {k:q["old_objects"].get(k) for k in old}==old,"wrong #2107 prior nine objects")
    direct_changed={t for t,o in owners.items() if o["source"] in n.SHADOW_SOURCES|{n.RETRY_SOURCE}}
    b.need(len(direct_changed)==8 and q["changed_direct_shadow_owners"]==sorted(direct_changed) and
           all(q["old_objects"][t]!=q["new_objects"][t] for t in direct_changed) and
           all(q["new_objects"][t]!=parent_objects[t] for t in direct_changed & set(parent_objects)),
           "changed #2107 direct object evidence missing")
    return required

def gate():
    b.need(HEX.fullmatch(NATIVE_PROOF_SHA) is not None,
           "HOLD: actual independently verified #2107 native receipt not pinned")
    b.need(os.environ.get("CIRCLE_BRANCH")==BRANCH and
           os.environ.get("CIRCLE_PROJECT_REPONAME")=="Sandium-2" and
           os.environ.get("CIRCLE_JOB")==JOB,"wrong isolated native link-only lane")
    b.need(not any(k.startswith("RAWS_") and any(x in k for x in ("KEYSTORE","KEY_PASSWORD","SIGNING"))
                   for k in os.environ),"signing credentials prohibited")
    head=b.git(ROOT,"rev-parse","HEAD")
    b.need(head==os.environ["CIRCLE_SHA1"] and
           b.git(ROOT,"rev-list","--parents","-n","1",head).split()==[head,PARENT] and
           b.git(ROOT,"rev-parse",PARENT+"^{tree}")==PARENT_TREE and
           b.git(ROOT,"rev-parse",PARENT+":.circleci/config.yml")==PARENT_CONFIG and
           b.git(ROOT,"rev-parse",head+":.circleci/config.yml")==CONFIG and
           b.git(ROOT,"rev-list","--parents","-n","1",PARENT).split()==[PARENT,n.RETRY_PARENT] and
           b.git(ROOT,"rev-parse",n.RETRY_PARENT+"^{tree}")==n.RETRY_PARENT_TREE and
           b.git(ROOT,"rev-parse",n.RETRY_PARENT+":.circleci/config.yml")==n.RETRY_PARENT_CONFIG and
           set(b.git(ROOT,"diff","--no-renames","--name-status",n.RETRY_PARENT,PARENT).splitlines())==n.DELTA and
           set(b.git(ROOT,"diff","--no-renames","--name-status",PARENT,head).splitlines())==DELTA,
           "wrong exact #2107 link-only child ancestry/delta/config")
    b.need(b.sha(Path(n.__file__))==NATIVE_PARENT_SCRIPT_SHA and
           b.sha(b.safe(HERE,NATIVE_PROOF))==NATIVE_PROOF_SHA,
           "wrong independent #2107 driver or actual proof")
    n.pin_inputs()
    state=n.validate_lineage()
    q=b.js(HERE/NATIVE_PROOF)
    required=validate_native_proof(q,state)
    admission=b.js(HERE/"full_admission.json")
    b.need(admission["approved"] is True and admission["mode"]=="full" and
           admission["chromium"]==b.CHROMIUM,"wrong original product admission")
    for name,digest in admission["pinned_files"].items():
        b.need(b.sha(b.safe(ROOT,name))==digest,"original exact pin differs "+name)
    specific={"tools/ci_remote.py":REMOTE_PIN,
              "ci/upgrade159/verify_m159_feature_proofs.py":VERIFIER_PIN,
              "ci/upgrade159/prior-feature-gates.json":GATES_PIN,
              "ci/upgrade159/stage_public_arm64_orderfile_m159.py":ORDER_PIN,
              "ci/upgrade159/verify_m159_signing_graph.py":SIGNING_GRAPH_PIN}
    for name,digest in specific.items():
        b.need(b.sha(b.safe(ROOT,name))==digest,"wrong strict remote/original gate "+name)
    for row in (admission["about_stage"],admission["about_binary_verifier"],
                admission["signing_graph_verifier"],admission["final_verifier"],
                admission["final_verifier"]["owner_resolver"]):
        b.need(b.sha(b.safe(ROOT,row["path"]))==row["sha256"],"wrong original verifier "+row["path"])
    r=b.js(rr.RECEIPT_PATH)
    b.need(r["producer_checkout"]==rr.PRODUCER and r["producer_pipeline_number"]==2046 and
           r["reconstruction_checkout"]==rr.RECOVERY and r["physical_key"]==rr.KEY and
           r["workspace_absolute_path"]==str(rr.WORK) and r["output_proof"]["apk_sha256"]==rr.APK_SHA,
           "wrong immutable #2046 restore receipt")
    number=os.environ.get("M159_PIPELINE","")
    b.need(re.fullmatch(r"[1-9][0-9]{0,9}",number),"missing actual pipeline number")
    return head,int(number),r,state,q,required,admission

def apk_inventory(out):
    """Seal existing APK/idsig outputs; no creation/signing/publication."""
    folder=b.safe(out,"apks")
    b.need(folder.is_dir(),"missing existing APK output directory")
    paths=sorted(p.relative_to(out).as_posix() for p in folder.rglob("*")
                 if p.suffix in (".apk",".idsig"))
    b.need("apks/ChromePublic.apk" in paths and len(paths)<=32,"wrong bounded original APK roster")
    return {k:{"bytes":b.safe(out,k).stat().st_size,"sha256":b.sha(b.safe(out,k))} for k in paths}

def native_reachable(src,out,archive=None):
    """Read-only exact default native object labels from the real root."""
    with tempfile.TemporaryFile() as f:
        subprocess.run([str(rr.WORK/"depot_tools/ninja"),"-C",str(out),"-t","inputs",TARGET],
                       cwd=src,stdout=f,check=True, timeout=180)
        b.need(f.tell()<=512*1024**2,"native production input list exceeds bound")
        f.seek(0);digest=hashlib.sha256();objects=set()
        for raw in f:
            digest.update(raw);value=raw.decode("utf-8",errors="strict").rstrip("\r\n")
            if OBJ.fullmatch(value):
                objects.add(resolver.target_name(value))
        if archive is not None:
            # Raw production root input list is needed to independently
            # demonstrate the exact default reachable roster, not merely a count.
            f.seek(0)
            with archive.open("xb") as dest:
                with gzip.GzipFile(filename="",mode="wb",fileobj=dest,mtime=0,compresslevel=1) as compressed:
                    shutil.copyfileobj(f,compressed,length=1024*1024)
            b.need(0<archive.stat().st_size<=MAX_COMPRESSED_JOURNAL_BYTES,
                   "production graph input archive exceeds artifact bound")
    b.need(objects and len(objects)<=100000,"unexpected bounded production object roster")
    return objects,digest.hexdigest()

def metric_materialization(metrics,reachable):
    """Count actual strict remote/cache action outputs, not no-exec or progress."""
    objects=set();fresh=set();cached=set();links=[]
    for index,path in enumerate(metrics,1):
        b.need(path.is_file() and 0<path.stat().st_size<=512*1024**2,
               "missing or oversized strict metrics")
        with path.open() as f:
            for line in f:
                if not line.strip():continue
                row=json.loads(line)
                if not isinstance(row,dict) or not row.get("step_id"):continue
                if any(row.get(k) is True for k in ("err","scandeps_err","deps_log_err")):
                    raise ValueError("strict metric reports failed action")
                action=row.get("action")
                if action not in ("cc","cxx","solink","link"):continue
                remote=row.get("is_remote") is True;hit=row.get("cached") is True
                b.need(remote or hit,"local noncached C/C++ or link action forbidden")
                if row.get("no_exec") is True:continue
                # Pin to a recorded action digest, not merely a plausible
                # output label. Existing exact strict metrics use hash/size.
                if not isinstance(row.get("digest"),str) or not re.fullmatch(
                        r"[0-9a-f]{64}/[0-9]+",row["digest"]):
                    continue
                outputs=row.get("outputs")
                if not isinstance(outputs,list) or not all(isinstance(x,str) for x in outputs):
                    continue  # no exact output labels => no coverage witness
                if action in ("solink","link") and TARGET in outputs:
                    links.append({"slice":index,"step_id":row["step_id"],"action":action,
                                  "cached":hit,"remote":remote,"action_digest":row["digest"]})
                if action not in ("cc","cxx"):continue
                for t in outputs:
                    if t in reachable:
                        objects.add(t)
                        (cached if hit else fresh).add(t)
    return {"materialized_objects":sorted(objects),"fresh_remote_objects":sorted(fresh),
            "cache_action_objects":sorted(cached),"native_link_output_actions":links}

def parse_dependency_rows(lines,src,out,reachable,headers):
    """Conservative coverage of EVERY default reachable object.

    Duplicate, malformed, stale or missing rows cannot establish exhaustive
    header closure. Only exact normalized paths of admitted headers are stored.
    """
    wanted={str((src/k).resolve()):k for k in headers}
    records={};duplicates=set();malformed=set();current=None
    def end():
        nonlocal current
        if current is None:return
        t,status,declared,actual,hits=current
        if t in reachable:
            if t in records:duplicates.add(t)
            else:records[t]=(status,hits)
            if declared!=actual:malformed.add(t)
        current=None
    digest=hashlib.sha256();count=0
    for raw in lines:
        digest.update(raw);count+=len(raw)
        b.need(count<=MAX_JOURNAL_BYTES,"dependency journal byte bound exceeded")
        line=raw.decode("utf-8",errors="replace").rstrip("\r\n")
        if not line.startswith((" ","\t")):
            if not line.strip():continue
            end()
            m=re.fullmatch(r"(.+): #deps (\d+), deps mtime .+ \((VALID|STALE)\)",line)
            if m:
                current=[m.group(1),m.group(3),int(m.group(2)),0,set()]
            continue
        if current is not None and line.strip():
            current[3]+=1
            if current[0] in reachable:
                key=wanted.get(os.path.normpath(os.path.join(str(out),line.strip())))
                if key is not None:current[4].add(key)
    end()
    invalid=duplicates|malformed
    valid={t for t,(status,_) in records.items() if status=="VALID" and t not in invalid}
    stale={t for t,(status,_) in records.items() if status=="STALE"}
    hits={k:sorted(t for t in valid if k in records[t][1]) for k in sorted(headers)}
    return {"journal_readable":bool(records),"raw_journal_captured":False,
            "journal_sha256":digest.hexdigest(),
            "journal_bytes":count,"reachable_valid_targets":sorted(valid),
            "reachable_stale_targets":sorted(stale),"duplicate_targets":sorted(duplicates),
            "malformed_targets":sorted(malformed),"missing_valid_targets":sorted(reachable-valid),
            "changed_header_dependents":hits,
            "fallback_reason":None if records else "no parsed reachable dependency rows"}

def journal_capability_probe(src,out,one_target):
    """Bounded, read-only wrapper capability signal before expensive link."""
    with tempfile.TemporaryFile() as f:
        try:
            ret=subprocess.run([str(rr.WORK/"depot_tools/ninja"),"-C",str(out),"-t","deps",one_target],
                               cwd=src,stdout=f,stderr=subprocess.STDOUT,timeout=60)
        except subprocess.TimeoutExpired:
            return {"target":one_target,"query_timed_out":True,"wrapper_access_observed":False}
        size=f.tell()
        if size>4*1024**2:
            return {"target":one_target,"query_bytes":size,"wrapper_access_observed":False,
                    "reason":"single-record query exceeded bound"}
        f.seek(0);raw=f.read()
        return {"target":one_target,"query_exit":ret.returncode,"query_bytes":size,
                "query_sha256":b.digest(raw),"wrapper_access_observed":ret.returncode==0}
        
def dependency_closure(src,out,reachable,headers):
    """Use ONLY the pinned wrapper; no Siso state bypass."""
    fallback={"journal_readable":False,"raw_journal_captured":False,"reachable_valid_targets":[],"reachable_stale_targets":[],
              "duplicate_targets":[],"malformed_targets":[],"missing_valid_targets":sorted(reachable),
              "changed_header_dependents":{k:[] for k in sorted(headers)}}
    with tempfile.TemporaryFile() as f:
        try:
            ret=subprocess.run([str(rr.WORK/"depot_tools/ninja"),"-C",str(out),"-t","deps"],
                               cwd=src,stdout=f,stderr=subprocess.STDOUT,timeout=180)
        except subprocess.TimeoutExpired:
            return {**fallback,"fallback_reason":"pinned dependency journal query timed out"}
        if ret.returncode!=0:
            return {**fallback,"fallback_reason":"pinned wrapper did not permit/read journal",
                    "journal_tool_exit":ret.returncode}
        if f.tell()>MAX_JOURNAL_BYTES:
            return {**fallback,"fallback_reason":"dependency journal exceeded byte bound"}
        f.seek(0)
        journal=parse_dependency_rows(f,src,out,reachable,headers)
        # Only a potentially exhaustive journal warrants preserving the
        # actual raw bounded dependency output for independent re-parsing.
        # A compact summary alone cannot authorize header/ABI closure.
        valid=set(journal["reachable_valid_targets"])
        if (journal["journal_readable"] and valid==reachable and
                not journal["reachable_stale_targets"] and
                not journal["duplicate_targets"] and not journal["malformed_targets"] and
                all(journal["changed_header_dependents"][k] for k in headers)):
            raw_path=REPORT/"postlink-dependency-journal-raw.txt.gz"
            b.need(not raw_path.exists() and not raw_path.is_symlink(),"unexpected raw journal output")
            f.seek(0)
            with raw_path.open("xb") as dest:
                with gzip.GzipFile(filename="",mode="wb",fileobj=dest,mtime=0,compresslevel=1) as compressed:
                    shutil.copyfileobj(f,compressed,length=1024*1024)
            if raw_path.stat().st_size>MAX_COMPRESSED_JOURNAL_BYTES:
                raw_path.unlink()
                journal["fallback_reason"]="raw independent journal archive exceeded artifact bound"
            else:
                journal.update({"raw_journal_captured":True,
                                "raw_journal_gzip_sha256":b.sha(raw_path),
                                "raw_journal_gzip_bytes":raw_path.stat().st_size,
                                "source_root":str(src.resolve()),"output_root":str(out.resolve())})
        return journal

def closure_decision(journal,material,reachable,headers,mandatory_materialization,zero_steps,exact_objects):
    """No fallback success: all default objects' valid rows and affected actions."""
    valid=set(journal["reachable_valid_targets"])
    reported_header_sets=journal["changed_header_dependents"]
    b.need(set(reported_header_sets)==set(headers),"wrong changed header evidence roster")
    affected=set().union(*(set(v) for v in reported_header_sets.values()))
    b.need(affected<=valid<=reachable,"unexpected header dependent outside valid production graph")
    seen=set(material["materialized_objects"])
    b.need(seen<=reachable,"unexpected compiled object outside native production graph")
    required_actions=affected|mandatory_materialization
    b.need(required_actions<=reachable,"closure required action outside native graph")
    missing=required_actions-seen
    headers_present=all(reported_header_sets[k] for k in headers)
    exhaustive=(journal["journal_readable"] is True and journal["raw_journal_captured"] is True and
                not journal["fallback_reason"] and
                valid==reachable and not journal["reachable_stale_targets"] and
                not journal["duplicate_targets"] and not journal["malformed_targets"] and
                not journal["missing_valid_targets"] and headers_present and not missing)
    abi=exhaustive and zero_steps and exact_objects and bool(material["native_link_output_actions"])
    reasons=[]
    if not journal["journal_readable"]:reasons.append("pinned journal unavailable")
    if not journal["raw_journal_captured"]:reasons.append("complete raw journal not captured for independent verification")
    if valid!=reachable:reasons.append("not every production default object has one valid dependency row")
    if not headers_present:reasons.append("one or more changed headers lack observed consumers")
    if journal["reachable_stale_targets"] or journal["duplicate_targets"] or journal["malformed_targets"]:
        reasons.append("stale/duplicate/malformed dependency rows")
    if missing:reasons.append("affected/mandatory objects lack successful exact remote/cache output action")
    if not zero_steps:reasons.append("offline post-link zero-action reuse not proved")
    if not exact_objects:reasons.append("one or more independent #2107 objects differ after full native link")
    return {"independent_full_header_closure_proven":exhaustive,
            "abi_safe_link_verified":abi,
            "signed_followup_admissible":abi,
            "required_affected_or_mandatory_targets":sorted(required_actions),
            "missing_materialization_targets":sorted(missing),
            "reachable_default_count":len(reachable),
            "valid_default_count":len(valid),
            "affected_header_count":len(affected),
            "all_changed_headers_seen":headers_present,
            "hold_reasons":reasons}

def zero_action_reuse(src,out,native_hash,object_hashes,apk_before,args_before):
    """Pinned offline dry-run, no compilation. Failure is a held gate."""
    binary=b.safe(src,"third_party/siso/cipd/siso")
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in
         ("TOKEN","PASSWORD","SECRET","API_KEY","CREDENTIAL","AUTH","KEYSTORE","SIGNING","SSH_"))}
    env["DEPOT_TOOLS_UPDATE"]="0"
    try:
        with tempfile.TemporaryDirectory(prefix="sdm-shadow-native-offline-reuse-") as logs:
            result=subprocess.run([str(binary),"ninja","-C",str(out),"-offline","-n",
                                  "-config","googlechrome,remote-link","-log_dir",os.path.relpath(logs,out),TARGET],
                                  cwd=src,env=env,text=True,capture_output=True,timeout=180)
        raw=result.stdout+"\n"+result.stderr
        b.need(len(raw.encode())<=4*1024**2,"offline dry-run evidence exceeds byte bound")
        log=REPORT/"offline-native-dryrun.log"
        b.need(not log.exists() and not log.is_symlink(),"unexpected offline dry-run log")
        log.write_text(raw)
        b.need(result.returncode==0,"bounded offline Siso dry-run exited nonzero")
        evidence=b.zero_steps_proof(raw);evidence["target"]=TARGET
        evidence.update({"zero_action_reuse_verified":True,"output_sha256":b.digest(raw.encode())})
    except (subprocess.TimeoutExpired,ValueError) as exc:
        evidence={"target":TARGET,"offline":True,"dry_run":True,
                  "zero_action_reuse_verified":False,"reason":str(exc)}
    b.need(b.sha(b.safe(out,TARGET))==native_hash and b.sha(b.safe(out,"args.gn"))==args_before and
           apk_inventory(out)==apk_before and all(b.sha(b.safe(out,t))==v for t,v in object_hashes.items()),
           "offline dry-run changed sealed native/APK/object/args outputs")
    evidence["sealed_outputs_unchanged"]=True
    return evidence

def elf64_arm64_shared(path):
    with path.open("rb") as f:raw=f.read(64)
    b.need(len(raw)==64 and raw[:6]==b"\x7fELF\x02\x01" and
           struct.unpack_from("<HH",raw,16)==(3,183),"linked output not ARM64 ELF64 shared object")
    return {"elf64_le":True,"type":"ET_DYN","machine":183}

def run(head,number,r,state,q,required,admission):
    c,h,a,parent,m,old,prior_owners,parent_objects=state
    rr.restore(r);src,proof,_,outputs=rr.verified_folder(r)
    out=src/"out"/b.OUTPUT
    lib=b.safe(out,TARGET);args=b.safe(out,"args.gn")
    baseline_native=b.sha(lib);args_before=b.sha(args);apk_before=apk_inventory(out)
    b.need(apk_before["apks/ChromePublic.apk"]["sha256"]==rr.APK_SHA and
           baseline_native==q["original_libchrome_sha256"] and
           args_before==outputs["args_sha256"]==q["original_args_sha256"],
           "wrong restored sealed native/APK/args identity")
    b.need(all(b.sha(b.safe(out,t))==want for t,want in q["old_objects"].items()),
           "restored #2107 expected baseline objects differ")
    final,modes,verify_all=n.replay_sources(src,proof,c,h,a,m)
    source_postimages={k:[d,modes[k]] for k,d in sorted(final.items())}
    b.need(source_postimages==q["source_postimages"],"wrong exact #2107 native source hash/mode roster")
    REPORT.mkdir(parents=True,exist_ok=False)
    b.write(REPORT/"exact-source-postimages.json",[[k,*v] for k,v in source_postimages.items()])
    b.write(REPORT/"sealed-apk-before.json",apk_before)
    # Use the exact existing authorized BuildBuddy strict remote configuration.
    # Keep only designated remote API key among credential-like env names.
    sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"ci/experiments/raws-1538-ubo-apk")]
    from ci_remote import configure,remote_command,run_logged,audit,verify_graph_outputs
    env={k:v for k,v in os.environ.items() if k=="BUILDBUDDY_API_KEY" or not any(x in k.upper() for x in
          ("TOKEN","PASSWORD","SECRET","API_KEY","CREDENTIAL","AUTH","KEYSTORE","SIGNING","SSH_"))}
    env.update({"PATH":str(rr.WORK/"depot_tools")+os.pathsep+env.get("PATH",""),"DEPOT_TOOLS_UPDATE":"0"})
    b.need(b.sha(b.safe(src,"build/config/siso/backend_config/google.star"))==BACKEND_SOURCE_SHA,
           "wrong exact pinned public Chromium remote backend")
    env,remote=configure(src,rr.WORK/"depot_tools",env)
    b.need(remote=={"address":"remote.buildbuddy.io:443","instance":"default",
                    "worker_image":WORKER_IMAGE,"limits":"local=8,remote=80","strict_remote":True},
           "wrong exact strict remote contract / worker image")
    b.write(REPORT/"remote-configuration.json",remote)
    verify_all()
    gn=rr.WORK/"depot_tools/gn"
    # Read-only signing action graph verification; never invoke APK or key action.
    signing=b.safe(ROOT,admission["signing_graph_verifier"]["path"])
    run_logged([sys.executable,str(signing),"--source",str(src),"--out",str(out),"--gn",str(gn),
                "--report",str(REPORT/"stock-signing-graph.json")],REPORT/"signing-graph.log",
               phase="shadow-link-stock-graph-read-only",cwd=src,env=env,check=True)
    b.need(b.js(REPORT/"stock-signing-graph.json")==b.js(proof/"stock-signing-graph.json"),
           "original stock signing action graph differs (read-only gate)")
    order=b.safe(ROOT,"ci/upgrade159/stage_public_arm64_orderfile_m159.py")
    run_logged([sys.executable,str(order),str(src),"--verify-gn",str(gn),"--out",str(out)],
               REPORT/"orderfile-gn.log",phase="shadow-native-link-orderfile",cwd=src,env=env,check=True)
    diag_flags=verify_graph_outputs(src,rr.WORK/"depot_tools",out,env,REPORT,"shadow-native-link")
    feature_graph=resolver.resolve(src,out,rr.WORK/"depot_tools",
                                   b.safe(ROOT,admission["final_verifier"]["prior_gates_path"]))
    b.need(feature_graph==b.js(proof/"native-owner-graph.json"),"original feature owner graph changed")
    b.write(REPORT/"original-feature-owner-graph.json",feature_graph)
    v=runpy.run_path(str(b.safe(ROOT,admission["final_verifier"]["path"])))
    b.need(v["base64_graph_proof"](src,out)==b.js(proof/"base64-native-owner-graph.json"),
           "original exact Base64 native graph differs")
    base64_before=v["base64_graph_proof"](src,out,compiled=True)
    b.need(base64_before["rlib_sha256"]==outputs["base64_rlib_sha256"],"wrong original Base64 archive")
    b.write(REPORT/"base64-native-archive-before.json",base64_before)
    owners,intersection,graph=n.graph_audit(src,out,prior_owners,required)
    _,prior_graph=n.validate_retry(m,prior_owners)
    b.need(graph==prior_graph and owners==q["owners"] and graph["targets"]==q["direct_targets"] and set(q["targets"])<=intersection,
           "production graph differs from exact independent #2107 owners")
    raw_inputs=REPORT/"native-production-inputs-raw.txt.gz"
    reachable,input_hash=native_reachable(src,out,raw_inputs)
    b.need(input_hash==prior_graph["native_input_sha256"] and
           len(reachable)==prior_graph["native_reachable_object_count"],
           "independent #2107 raw native production input graph differs")
    requested=sorted(set(feature_graph["targets"])|set(q["targets"]))
    b.need(set(requested)<=reachable and set(requested)<=intersection and
           len(requested)<=64,"wrong bounded explicit native production owners")
    for t in requested:resolver.target_name(t)
    b.write(REPORT/"native-owner-graph.json",graph)
    b.write(REPORT/"native-production-reachable.json",
            {"root":TARGET,"input_list_sha256":input_hash,"input_list_gzip_sha256":b.sha(raw_inputs),
             "input_list_gzip_bytes":raw_inputs.stat().st_size,
             "objects":sorted(reachable),"requested_objects":requested})
    b.write(REPORT/"strict-native-command.json",{"target":TARGET,"strict_remote":True,"jobs":80,
             "slice_limit":SLICES,"slice_seconds":SLICE_SECONDS,"requested_objects":requested,
             "apk_target_requested":False,"cache_read_policy":"existing_strict_remote_contract"})
    verify_all()
    b.write(REPORT/"prelink-journal-capability.json",
            journal_capability_probe(src,out,q["direct_targets"][0]))
    audits=[];metrics_files=[];slices=[]
    for i in range(1,SLICES+1):
        path=REPORT/("metrics-slice-"+str(i)+".jsonl");log=REPORT/("compile-slice-"+str(i)+".log")
        build=run_logged(remote_command(out,str(path),TARGET,SLICE_SECONDS,m159_extended=True)+requested,
                         log,phase="sdm-shadow-strict-production-native-link-slice-"+str(i),
                         cwd=src,env=env)
        metrics_files.append(path)
        if build.returncode==124:
            summary=re.findall(r"Build Failure: \d+ done, (\d+) failed, (\d+) remaining",log.read_text())
            b.need(i<SLICES and summary and summary[-1][0]=="0" and int(summary[-1][1])>0,
                   "bounded timeout was not a clean continuation checkpoint")
        else:
            build.check_returncode()
        row=audit(path,require_fresh=False);audits.append(row)
        slices.append({"index":i,"exit":build.returncode,"audit":row,
                       "metrics_sha256":b.sha(path),"compile_log_sha256":b.sha(log)})
        verify_all()
        b.need(apk_inventory(out)==apk_before and b.sha(args)==args_before,
               "native link slice changed sealed APK/args")
        if build.returncode==0:break
    b.need(slices[-1]["exit"]==0,"bounded strict production native link incomplete")
    native_hash=b.sha(lib);b.need(native_hash!=baseline_native,"stale original native link reused unchanged")
    elf=elf64_arm64_shared(lib)
    material=metric_materialization(metrics_files,reachable)
    b.need(material["native_link_output_actions"],"no actual strict remote/cache libchrome link output witnessed")
    b.write(REPORT/"slice-remote-audits.json",slices)
    b.write(REPORT/"full-remote-audit.json",{k:sum(row[k] for row in audits) for k in audits[-1]})
    b.write(REPORT/"materialized-native-objects.json",material)
    # Collect exact linked selected objects; mismatch is held evidence, not
    # a signed successor. No native object or lib binary is published.
    linked={t:b.sha(b.safe(out,t)) for t in q["targets"]}
    compared=[]
    for t in q["targets"]:
        p=b.safe(out,t)
        with p.open("rb") as f:magic=f.read(4).hex()
        row={"target":t,"expected_independent_sha256":q["new_objects"][t],
             "baseline_sha256":q["old_objects"][t],"actual_native_link_sha256":linked[t],
             "actual_bytes":p.stat().st_size,"magic":magic,
             "exact_match":linked[t]==q["new_objects"][t]}
        compared.append(row)
    exact=all(x["exact_match"] for x in compared)
    b.write(REPORT/"owner-comparison.json",{"rows":compared,"all_independent_objects_exact":exact,
          "mismatch_count":sum(not x["exact_match"] for x in compared),"native_link_target":TARGET})
    # Full production source/native graph still exact after link.
    verify_all()
    owners_after,intersection_after,graph_after=n.graph_audit(src,out,prior_owners,required)
    reachable_after,input_after=native_reachable(src,out)
    b.need(owners_after==owners and graph_after==graph and
           intersection_after==intersection and reachable_after==reachable and input_after==input_hash,
           "production native input/owner graph drift after link")
    feature_after=resolver.resolve(src,out,rr.WORK/"depot_tools",b.safe(ROOT,
                                   admission["final_verifier"]["prior_gates_path"]))
    b.need(feature_after==feature_graph,"original feature owner graph changed after link")
    b.write(REPORT/"original-feature-owner-graph-after.json",feature_after)
    b.write(REPORT/"native-owner-graph-after.json",graph_after)
    base64_after=v["base64_graph_proof"](src,out,compiled=True)
    b.need(base64_after==base64_before,"original Base64 graph/native archive changed after link")
    b.write(REPORT/"base64-native-archive-after.json",base64_after)
    with lib.open("rb") as stream:
        g=b.js(b.safe(ROOT,admission["final_verifier"]["prior_gates_path"]))
        positives=g["linked_native_required"]+["AttemptManager::TcpUnblockedSlowQuic","fanboy-cookiemonster",
                                               "SandiumSDMAlphaPaint","SandiumSDMAlphaDecode",
                                               "SandiumSDMRasterWitness","shadow_only=1"]
        negatives=g["linked_native_forbidden"]+["SandiumSDMDoubleGate"]
        v["stream_gate"](stream,positives,negatives)
    b.write(REPORT/"linked-marker-proof.json",{"positive_count":len(set(positives)),
            "negative_count":len(set(negatives)),"required":positives,"forbidden":negatives,
            "native_only_no_apk_feature_gate_claim":True})
    # Independent header closure is stronger than the full stock target
    # completion. A missing dependency journal or action coverage stays Held.
    headers={k for k in m["files"] if k.endswith(".h")} | {k for k in a["source_postimages"] if k.endswith(".h")} | {n.HEADER,n.RETRY_HEADER}
    b.need(len(headers)==8,"unexpected changed header closure scope")
    mandatory={o["target"] for o in owners if o["source"] in n.SHADOW_SOURCES|n.VIRTUAL_OWNERS}
    b.need(len(mandatory)==9,"wrong mandatory direct/virtual materialization scope")
    journal=dependency_closure(src,out,reachable,headers)
    b.write(REPORT/"postlink-dependency-journal.json",journal)
    reuse=zero_action_reuse(src,out,native_hash,linked,apk_before,args_before)
    b.write(REPORT/"offline-zero-action-reuse.json",reuse)
    decision=closure_decision(journal,material,reachable,headers,mandatory,
                              reuse["zero_action_reuse_verified"],exact)
    b.write(REPORT/"closure-decision.json",decision)
    b.write(REPORT/"sealed-apk-after.json",apk_inventory(out))
    verify_all()
    b.need(apk_inventory(out)==apk_before and b.sha(args)==args_before and b.sha(lib)==native_hash,
           "final sealed native link/APK/args drift")
    b.need(not any(p.suffix in (".apk",".idsig",".so",".o",".a",".rlib") for p in REPORT.rglob("*")),
           "forbidden binary or APK artifact in evidence-only output")
    report_hashes={p.name:b.sha(p) for p in sorted(REPORT.iterdir()) if p.is_file()}
    result={"schema":"sandium-m159-sdm2c-first-raster-shadow-native-link-evidence-v1",
            "checkout":head,"parent":PARENT,"pipeline_number":number,"parent_native_pipeline":2107,
            "retry_of_native_pipeline":n.RETRY_PIPELINE,
            "retry_correction_patch_sha256":n.SHA[n.RETRY_PATCH],
            "retry_correction_manifest_sha256":n.SHA[n.RETRY_MANIFEST],
            "prior_2104_owner_graph_sha256":n.SHA[n.RETRY_GRAPH],
            "native_compile_proof_sha256":NATIVE_PROOF_SHA,"manifest_sha256":n.SHA[n.SHADOW_MANIFEST],
            "patch_sha256":n.SHA[n.SHADOW_PATCH],"baseline_apk_sha256":rr.APK_SHA,
            "original_apk_outputs_unchanged":True,"original_args_sha256":args_before,
            "baseline_native_link_sha256":baseline_native,"native_link_sha256":native_hash,
            "native_link_bytes":lib.stat().st_size,"native_elf":elf,
            "source_postimages":source_postimages,"native_link_completed":True,
            "stock_production_native_graph_completed":True,
            "all_independent_objects_exact":exact,
            "mismatch_count":sum(not x["exact_match"] for x in compared),
            "direct_objects_compared":len(q["direct_targets"]),"all_objects_compared":len(compared),
            "strict_remote_metrics_verified":True,"native_link_output_witnessed":True,
            "original_feature_owner_graph_unchanged":True,"original_base64_archive_unchanged":True,
            "linked_markers_verified":True,"full_feature_apk_gate_run":False,
            "offline_zero_action_reuse_verified":reuse["zero_action_reuse_verified"],
            "independent_full_header_closure_proven":decision["independent_full_header_closure_proven"],
            "abi_safe_link_verified":decision["abi_safe_link_verified"],
            "signed_followup_admissible":decision["signed_followup_admissible"],
            "closure_hold_reasons":decision["hold_reasons"],
            "report_sha256":report_hashes,"shadow_only":True,"candidate_c_rendering_DISABLED":True,
            "test_only":True,"apk_produced":False,"apk_published":False,"signing_attempted":False,
            "runtime_verified":False,"quality_gate_complete":False}
    b.write(REPORT/"native-link-evidence.json",result)
    print("SDM_SHADOW_STRICT_PRODUCTION_NATIVE_LINK_EVIDENCE_COMPLETE",
          "HEADER_ABI_CLOSURE_VERIFIED" if decision["signed_followup_admissible"] else
          "HELD_NO_SIGNING_UNPROVEN_CLOSURE_OR_OWNER_MATCH",flush=True)

if __name__=="__main__":
    head,number,r,state,q,required,admission=gate()
    if sys.argv[1:]==["preflight"]:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT,REPORT):
            b.need(not p.exists() and not p.is_symlink(),"fresh native link-only worker required")
        print("SDM_SHADOW_NATIVE_LINK_EXACT_2107_ADMISSION_VERIFIED",flush=True)
    elif sys.argv[1:]==["link"]:
        run(head,number,r,state,q,required,admission)
    else:raise ValueError("unknown native-link-only mode")
