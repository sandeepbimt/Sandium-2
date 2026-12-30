#!/usr/bin/env python3
"""Bounded C-disabled first-raster SHADOW native-object diagnostic ONLY.

Restores the immutable #2046 workspace, replays authenticated #2089 source
patch chain, then applies reviewed 12-path shadow patch. Compile exact
production-reachable object owners, not libchrome.so, APK or signing.
Virtual/header closure and runtime explicitly NOT verified.
"""
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

import full_workspace_backup as b
import reconstructed_readback as rr
import resolve_native_owners as resolver

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "ci/upgrade159"
BRANCH = "experiment/sandium-m159-sdm2c-first-raster-shadow-native-outofline-retry-dec31"
JOB = "m159-sdm2c-first-raster-shadow-native-outofline-retry"
PARENT = "6e1b375d5d5b1a819748d48319f223e27bf05d29"
PARENT_TREE = "cbc5e6d64791e66c5a4e52171c1544e82f624673"
PARENT_CONFIG = "bc356c48548197edd4c5e723363e43a722fb6eee"
CONFIG = "ada49885d0f50ceb442d33fa51a330c36df5802b"
RETRY_PARENT = "72f272a81027dd0542effad4a60f154bd2620307"
RETRY_PARENT_TREE = "390a7de7a3169b3fc1b61617d711f89af854c1d9"
RETRY_PARENT_CONFIG = "89b211abcbe7604bd43bfd65b24719187cc8f216"
RETRY_PATCH = "sdm2c-first-raster-shadow-outofline-retry.patch"
RETRY_MANIFEST = "sdm2c-first-raster-shadow-outofline-retry-manifest.json"
RETRY_GRAPH = "sdm2c-first-raster-shadow-2104-owner-graph.json"
RETRY_PIPELINE = 2104
FAILED_LOG_SHA = "99027b39432c093e41f58c34633d1e37fda327868a00dd77474f6bd2f341155b"
RETRY_SOURCE = "cc/paint/paint_image_generator.cc"
RETRY_HEADER = "cc/paint/paint_image_generator.h"
DELTA = {
    "M\t.circleci/config.yml",
    "A\tci/upgrade159/sdm2c_first_raster_shadow_native_outofline_retry.py",
    "A\tci/upgrade159/"+RETRY_PATCH,
    "A\tci/upgrade159/"+RETRY_MANIFEST,
    "A\tci/upgrade159/"+RETRY_GRAPH,
}
REPORT = ROOT / "artifacts/sdm2c-first-raster-shadow-native-outofline-retry"
C_PATCH = "sdm2c-native-compile.patch"
HIDDEN_PATCH = "sdm2c-hidden-safety-native.patch"
ALPHA_PATCH = "sdm2c-alpha-witness-trace-only.patch"
SHADOW_PATCH = "sdm2c-first-raster-shadow-diagnostic-held.patch"
SHADOW_MANIFEST = "sdm2c-first-raster-shadow-source-manifest.json"
PARENT_RECEIPT = "sdm2c-first-raster-shadow-parent2089-receipt.json"
SHA = {
    RETRY_PATCH: "872e1186d9d953f90f1fe397865fe444b4b1d9882a64605f8338184e754e4c36",
    RETRY_MANIFEST: "2590ee31ad8025039471b8445f51d26cf77bd34bc0729e658b2b01d97138cc80",
    RETRY_GRAPH: "82744b46b48cbfe5785ee208a9f4ce4ecc7faf2bf0994b6366d8005503ad2218",
    "sdm2c_first_raster_shadow_native.py": "e2f732dfb098c0fd16503713596c9b4c6bd019eb37109b39cc58dd5ba7c07f5d",
    C_PATCH: "224dfbbac9fdf6dc42caca5b2f1504fbfaf4d661d88dfc3d993933875a936882",
    HIDDEN_PATCH: "65bf2a757ff95e6a83700cb80b41ef2bdc142f59653cc4a1cbd16c2b787e8534",
    ALPHA_PATCH: "13e0ee3afdf436f43a0e0c537238274289eb87ac11c7e47dac838b8a7fd8badb",
    SHADOW_PATCH: "510b31c90f185dec23813ef34316d441315f0e8d457f0bd42cbe6ddabc43661a",
    SHADOW_MANIFEST: "a7582e48a7bd139ec25390af25134d207aa255ef8acdc094c1cd47e56cc695c8",
    PARENT_RECEIPT: "95ce7a020c636b920fc202533f5d28a4f27ae123fedda0b0461c6bf8e72ffb57",
    "sdm2c-native-proof.json": "86ce3767c08a97d0574cfea0b3ec77f6f53a50ad85f730ca5124df12f7bd8e75",
    "sdm2c-hidden-safety-native-proof.json": "14d8c016ee43b1c2e72030057c737291b113808006289a2880563cb6bd9a64a0",
    "sdm2c-alpha-witness-trace-native-proof.json": "ebea5ed01260860878e54cf793b1fe48a9a0e8ba305d5af43551a7c78ef47e45",
    "sdm2c-alpha-native-link-evidence-proof.json": "430f137d335d796eee629bd41834a75f18816dc5a5381dab75caa48a9c41d0b4",
    "sdm2c-alpha-owner-comparison-proof.json": "be37a13d97283611b2b0ef92670b45a616f754ca3f48330345b2aaf2b98b7047",
    "sdm2c-alpha-box-owner-native-proof.json": "5671eff7568892a866455990b8c58b6900dc2b8414c2631ebe53c651da17d7f5",
    "reconstructed_readback.py": "57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf",
    "full_workspace_backup.py": "d1c836bb6479a0cd3a2386441525482db6c9301a4672f0e708d8dceb6761a7ee",
    "reconstruct_full_backup.py": "cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970",
    "resolve_native_owners.py": "567828ce7ec713c0c3bb37574e67e33657a54840266835094284511dde751d06",
    "full_mode.py": "a85e23033a99d5b691554b992587c0cb3b45742caa31758babba2793edcb477e",
    "full_admission.json": "566917731554d171d01c961eed80e3570b8f4084f1b3d60885bf9d10bf22e6d2",
    "reconstructed-producer-receipt.json": "4af57be093b2252cde1951bedc948cbff36515b8196a11d3d81a3b3b95cac8a2",
    "reconstruction-proof-pins.json": "73bfb1f1ead4d226eaa7de79da01e14ae444a457dbfb6607f95cbfa800fd3e79",
}
HEADER = "third_party/blink/renderer/core/paint/sandium_brand_contrast.h"
PAINTER = "third_party/blink/renderer/core/paint/image_painter.cc"
ALPHA_SCOPE = "third_party/blink/renderer/platform/graphics/"
NEW_HEADER = ALPHA_SCOPE + "sandium_logo_pixel_witness.h"
SHADOW_SOURCES = {
    "cc/paint/paint_image.cc",
    "cc/paint/paint_op.cc",
    "cc/paint/paint_op_buffer_serializer.cc",
    "cc/paint/paint_op_writer.cc",
    PAINTER,
    ALPHA_SCOPE + "decoding_image_generator.cc",
    ALPHA_SCOPE + "image_decoder_wrapper.cc",
}
# Both known production generator vtable-owner implementations in cc/paint.
# These are a targeted ABI-sensitive compile witness, NOT a complete list
# of all subclasses/dependents across Chromium. We never link this result.
VIRTUAL_OWNER_PINS = {
    "cc/paint/paint_image_generator.cc": "cad4838c4080d6f95102907eb11f7931406c74f332c56ae39710bea34f328d20",
    "cc/paint/skia_paint_image_generator.cc": "b6245727966a698211ff18252292a516315029ea0e56213822439109f5007fc5",
    "cc/paint/skia_paint_image_generator.h": "0cbf576064031d7053bdaf786603926081c6694eb233757027fe65e4cedea90a",
    "cc/paint/BUILD.gn": "118ae7a37ee9adf2e45affeb09390f705eb0f3b8891223f2d942762bc93b5e85",
}
VIRTUAL_OWNERS = {p for p in VIRTUAL_OWNER_PINS if p.endswith(".cc")}
MAX_TARGETS = 32
NATIVE_TIMEOUT_SECONDS = 1800
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")

def pin_inputs():
    for name, want in SHA.items():
        b.need(b.sha(b.safe(HERE, name)) == want, "wrong exact reviewed input " + name)

def identical_dicts(a, b0, overlap_message):
    """Reject inconsistent shared keys instead of allowing silent override."""
    b.need(all(a[k] == b0[k] for k in set(a) & set(b0)), overlap_message)
    return {**a, **b0}

def validate_lineage():
    c = b.js(HERE / "sdm2c-native-proof.json")
    h = b.js(HERE / "sdm2c-hidden-safety-native-proof.json")
    a = b.js(HERE / "sdm2c-alpha-witness-trace-native-proof.json")
    box = b.js(HERE / "sdm2c-alpha-box-owner-native-proof.json")
    parent = b.js(HERE / PARENT_RECEIPT)
    m = b.js(HERE / SHADOW_MANIFEST)
    # Exact byte pins above authenticate every prior proof; identity and
    # cross-receipt checks prevent mixing source/object lineages.
    expected_lineage = (
        (c, "sandium-sdm2c-native-compile-diagnostic-v1", "c880277f8778e168782d6175b7b9041d27495f3d", C_PATCH),
        (h, "sandium-sdm2c-hidden-safety-native-diagnostic-v1", "db0eba09a8ac5f0f8001b449a349f4c099e9fa2a", HIDDEN_PATCH),
        (a, "sandium-sdm2c-alpha-witness-trace-native-diagnostic-v1", "c004bfe69721e63c5f5eb440231e54df6c3580f2", ALPHA_PATCH),
        (box, "sandium-m159-sdm2c-alpha-box-owner-native-diagnostic-v1", "cde7d9c432cdd0ca3f47bb74a0142d4712e4fb36", ALPHA_PATCH),
    )
    for d, schema, checkout, patch in expected_lineage:
        b.need(d["schema"] == schema and d["checkout"] == checkout and
               d["patch_sha256"] == SHA[patch] and d["native_compile_verified"] is True and
               d["original_apk_unchanged"] is True and d["original_apk_sha256"] == rr.APK_SHA and
               d["apk_produced"] is False and d["signing_attempted"] is False,
               "wrong prior native receipt identity")
        b.need(len(d["targets"]) == len(set(d["targets"])) == len(d["owners"]) and
               set(d["targets"]) == set(d["old_objects"]) == set(d["new_objects"]),
               "wrong prior owner proof roster")
    b.need(h["owners"] == c["owners"] and h["old_objects"] == c["old_objects"] and
           h["base_patch_sha256"] == SHA[C_PATCH] and
           h["base_native_receipt_sha256"] == SHA["sdm2c-native-proof.json"],
           "prior C and hidden safety lineage differs")
    b.need(a["prior_product_source_postimages"] == h["source_postimages"] and
           a["hidden_safety_patch_sha256"] == SHA[HIDDEN_PATCH] and
           a["hidden_native_receipt_sha256"] == SHA["sdm2c-hidden-safety-native-proof.json"] and
           a["base_patch_sha256"] == SHA[C_PATCH], "alpha source lineage differs")
    b.need(box["source_postimages"] == a["source_postimages"] and
           box["prior_product_source_postimages"] == h["source_postimages"] and
           box["alpha_native_receipt_sha256"] == SHA["sdm2c-alpha-witness-trace-native-proof.json"] and
           box["native_link_evidence_sha256"] == SHA["sdm2c-alpha-native-link-evidence-proof.json"] and
           box["owner_comparison_sha256"] == SHA["sdm2c-alpha-owner-comparison-proof.json"],
           "box owner proof lineage differs")
    old = identical_dicts(h["old_objects"], a["old_objects"], "baseline owner mismatch")
    old = identical_dicts(old, box["old_objects"], "box baseline owner mismatch")
    prior_owners = identical_dicts({x["target"]: x for x in h["owners"]},
                                   {x["target"]: x for x in a["owners"]},
                                   "shared prior owner graph mismatch")
    prior_owners = identical_dicts(prior_owners, {x["target"]: x for x in box["owners"]},
                                   "box graph mismatch")
    # Alpha trace superseded image_painter; #2086 exact box proof superseded
    # the earlier isolated box after bitmap-image header changes.
    parent_objects = {**h["new_objects"], **a["new_objects"], **box["new_objects"]}
    b.need(len(old) == len(prior_owners) == len(parent_objects) == 9 and
           set(old) == set(prior_owners) == set(parent_objects),
           "wrong exact nine prior SDM object owners")
    b.need(parent["schema"] == "sandium-m159-sdm2c-alpha-witness-trace-test-apk-v1" and
           parent["checkout"] == PARENT and parent["pipeline_number"] == 2089 and
           parent["parent"] == "cde7d9c432cdd0ca3f47bb74a0142d4712e4fb36" and
           parent["apk_sha256"] == "64b3a2f7010ef7e1dca43b67c5b05d042b8e2035c76f1ff4bc9b1b9bf1e62cc3" and
           parent["baseline_apk_sha256"] == rr.APK_SHA and
           parent["all_nine_independent_native_match"] is True and
           parent["native_compile_object_match"] is True and
           parent["stock_full_incremental_apk_graph_completed"] is True and
           parent["test_only"] is True and parent["trace_only"] is True and
           parent["all_nine_independent_native_objects_sha256"] == parent_objects and
           parent["source_postimages"] == a["source_postimages"] and
           parent["prior_product_source_postimages"] == h["source_postimages"] and
           parent["patch_sha256"] == SHA[ALPHA_PATCH] and
           parent["hidden_safety_patch_sha256"] == SHA[HIDDEN_PATCH] and
           parent["base_patch_sha256"] == SHA[C_PATCH] and
           parent["independent_box_native_receipt_sha256"] == SHA["sdm2c-alpha-box-owner-native-proof.json"] and
           parent["exact_nine_owner_comparison_sha256"] == "d0ae8a1ded3f771cb81ae1309085b5ecd4957c855a44cc9aced1afe9b30c09ac",
           "wrong exact actual #2089 candidate receipt")
    files = m["files"]
    b.need(m["schema"] == "sandium-m159-sdm2c-first-raster-shadow-held-v1" and
           m["base_checkout"] == PARENT and m["base_pipeline"] == 2089 and
           m["chromium"] == b.CHROMIUM and
           m["overlay_sha256"] == "ef3b3998bdb4b8d05642cee8584563da1a5b0e4be0e6d93df3c199d81c1b484b" and
           m["patch_sha256"] == SHA[SHADOW_PATCH] and
           m["base_c_patch_sha256"] == SHA[C_PATCH] and
           m["hidden_safety_patch_sha256"] == SHA[HIDDEN_PATCH] and
           m["alpha_patch_sha256"] == SHA[ALPHA_PATCH] and
           m["shadow_only"] is True and m["candidate_c_rendering_DISABLED"] is True and
           m["original_safe_gate_unchanged"] is True and m["local_source_apply_checked"] is True and
           m["full_native_compile_verified"] is False and m["test_apk"] is False and
           m["signing_attempted"] is False and len(files) == 12 and
           set(k for k in files if k.endswith(".cc")) == SHADOW_SOURCES and
           set(k for k,v in files.items() if v["pre_sha256"] is None) == {NEW_HEADER},
           "wrong reviewed shadow-only source contract")
    for name, r in files.items():
        path=PurePosixPath(name)
        b.need(path.as_posix()==name and not path.is_absolute() and
               all(x not in (".","..") for x in path.parts), "unsafe manifest name")
        b.need(SHA_RE.fullmatch(r["post_sha256"]) is not None and
               (r["pre_sha256"] is None or SHA_RE.fullmatch(r["pre_sha256"]) is not None) and
               r["post_bytes"] > 0 and r["pre_bytes"] >= 0,
               "malformed exact manifest row " + name)
    previous = {**{k:v[1] for k,v in h["source_postimages"].items()},
                **{k:v[1] for k,v in a["source_postimages"].items()}}
    b.need(all(files[k]["pre_sha256"] == previous[k] for k in set(files) & set(previous)),
           "shadow preimages differ from exact #2089 postimages")
    b.need(set(c["source_postimages"]) == set(h["source_postimages"]) == {HEADER,PAINTER},
           "unexpected C/hidden source scope")
    # Prior hidden safety edit modifies only HEADER, same image_painter.
    b.need(c["source_postimages"][PAINTER] == h["source_postimages"][PAINTER],
           "hidden safety unexpectedly changes the image painter")
    return c,h,a,parent,m,old,prior_owners,parent_objects

def validate_retry(m,prior_owners):
    r=b.js(HERE/RETRY_MANIFEST);g=b.js(HERE/RETRY_GRAPH)
    b.need(r["schema"]=="sandium-m159-sdm2c-shadow-outofline-compile-retry-held-v1" and
           r["failed_checkout"]==RETRY_PARENT and r["failed_pipeline"]==RETRY_PIPELINE and
           r["failed_log_sha256"]==FAILED_LOG_SHA and
           r["patch_sha256"]==SHA[RETRY_PATCH] and
           r["base_shadow_patch_sha256"]==SHA[SHADOW_PATCH] and
           r["base_shadow_manifest_sha256"]==SHA[SHADOW_MANIFEST] and
           r["prior_owner_graph_sha256"]==SHA[RETRY_GRAPH] and r["prior_owner_count"]==16 and
           r["shadow_only"] is True and r["candidate_c_rendering_DISABLED"] is True and
           r["vtable_declaration_order_unchanged"] is True and
           r["zero_default_behavior_unchanged"] is True and
           r["other_virtual_additions_reviewed"] is True and
           r["native_compile_verified"] is False and r["runtime_verified"] is False and
           r["apk_produced"] is False and r["signing_attempted"] is False,
           "wrong exact style-only failed #2104 retry manifest")
    b.need(set(r["files"])=={RETRY_HEADER,RETRY_SOURCE} and
           r["files"][RETRY_HEADER]["pre_sha256"]==m["files"][RETRY_HEADER]["post_sha256"] and
           r["files"][RETRY_SOURCE]["pre_sha256"]==VIRTUAL_OWNER_PINS[RETRY_SOURCE] and
           all(SHA_RE.fullmatch(v["post_sha256"]) for v in r["files"].values()),
           "wrong narrow out-of-line correction source contract")
    owners={o["target"]:o for o in g["owners"]}
    required={o["source"] for o in prior_owners.values()}|SHADOW_SOURCES|VIRTUAL_OWNERS
    b.need(len(owners)==len(g["owners"])==len(required)==16 and
           {o["source"] for o in owners.values()}==required and
           g["targets"]==sorted(owners) and
           {k:owners.get(k) for k in prior_owners}==prior_owners and
           g["roots_queried_inputs_only"]==["chrome_public_apk","libchrome.so"] and
           g["native_link_attempted"] is False and g["full_header_closure_proven"] is False and
           g["prior_nine_exact_graph_matched"] is True and
           r["patched_existing_owner"]==owners["obj/cc/paint/paint/paint_image_generator.o"] and
           r["patched_existing_owner"]["source"]==RETRY_SOURCE,
           "wrong exact #2104 observed mandatory owner graph")
    return r,g

def gate():
    b.need(os.environ.get("CIRCLE_BRANCH")==BRANCH and
           os.environ.get("CIRCLE_PROJECT_REPONAME")=="Sandium-2" and
           os.environ.get("CIRCLE_JOB")==JOB, "wrong isolated native-only lane")
    b.need(not any(k.startswith("RAWS_") and any(x in k for x in
               ("KEYSTORE","KEY_PASSWORD","SIGNING")) for k in os.environ),
           "signing credentials prohibited")
    os.environ.pop("BUILDBUDDY_API_KEY",None)
    head = b.git(ROOT,"rev-parse","HEAD")
    b.need(head==os.environ["CIRCLE_SHA1"] and
           b.git(ROOT,"rev-list","--parents","-n","1",head).split()==[head,RETRY_PARENT] and
           b.git(ROOT,"rev-parse",RETRY_PARENT+"^{tree}")==RETRY_PARENT_TREE and
           b.git(ROOT,"rev-parse",RETRY_PARENT+":.circleci/config.yml")==RETRY_PARENT_CONFIG and
           b.git(ROOT,"rev-parse",head+":.circleci/config.yml")==CONFIG and
           set(b.git(ROOT,"diff","--no-renames","--name-status",RETRY_PARENT,head).splitlines())==DELTA,
           "wrong exact native-only successor ancestry/delta/config")
    pin_inputs()
    admission = b.js(HERE / "full_admission.json")
    b.need(admission["approved"] is True and admission["mode"]=="full" and
           admission["chromium"]==b.CHROMIUM, "wrong original #2046 product admission")
    for name,digest in admission["pinned_files"].items():
        b.need(b.sha(b.safe(ROOT,name))==digest,"wrong original product pin "+name)
    for row in (admission["about_stage"],admission["about_binary_verifier"],
                admission["signing_graph_verifier"],admission["final_verifier"],
                admission["final_verifier"]["owner_resolver"]):
        b.need(b.sha(b.safe(ROOT,row["path"]))==row["sha256"],
               "wrong original verifier pin "+row["path"])
    state = validate_lineage()
    validate_retry(state[4],state[6])
    r = b.js(rr.RECEIPT_PATH)
    b.need(r["producer_checkout"]==rr.PRODUCER and r["producer_pipeline_number"]==2046 and
           r["reconstruction_checkout"]==rr.RECOVERY and r["physical_key"]==rr.KEY and
           r["workspace_absolute_path"]==str(rr.WORK) and r["output_proof"]["apk_sha256"]==rr.APK_SHA,
           "wrong authenticated reconstructed workspace receipt")
    number = os.environ.get("M159_PIPELINE","")
    b.need(re.fullmatch(r"[1-9][0-9]{0,9}",number),"missing real pipeline number")
    return head,int(number),r,state

def apply_exact(src,patch,files,modes,new_modes=None):
    """Exact text and mode verification before AND after; reverse-check."""
    new_modes = new_modes or {}
    for name,(pre,_) in files.items():
        p = b.safe(src,name)
        if pre is None:
            b.need(name in new_modes and not p.exists() and not p.is_symlink(),
                   "unexpected existing held new header "+name)
        else:
            b.need(b.sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==modes[name],
                   "wrong exact patch preimage or mode "+name)
    path = str(b.safe(HERE,patch))
    subprocess.run(["git","apply","--check","--whitespace=nowarn",path],cwd=src,check=True,timeout=30)
    subprocess.run(["git","apply","--whitespace=nowarn",path],cwd=src,check=True,timeout=30)
    for name,(_,post) in files.items():
        p = b.safe(src,name)
        b.need(b.sha(p)==post,"wrong exact patch postimage "+name)
        mode = new_modes.get(name,modes.get(name))
        b.need(mode is not None,"missing reviewed file mode "+name)
        if stat.S_IMODE(p.stat().st_mode)!=mode:
            p.chmod(mode)
        b.need(stat.S_IMODE(p.stat().st_mode)==mode,"wrong patch postimage mode "+name)
    subprocess.run(["git","apply","--reverse","--check","--whitespace=nowarn",path],
                   cwd=src,check=True,timeout=30)

def replay_sources(src,proof,c,h,a,m):
    original = dict(c["source_postimages"])
    hidden = {HEADER:(original[HEADER][1],h["source_postimages"][HEADER][1])}
    alpha = a["source_postimages"]
    shadow = {k:(v["pre_sha256"],v["post_sha256"]) for k,v in m["files"].items()}
    retry=b.js(HERE/RETRY_MANIFEST)
    correction={k:(v["pre_sha256"],v["post_sha256"]) for k,v in retry["files"].items()}
    pre = {}
    for patch in (original,hidden,alpha,shadow,correction):
        for name,(old,new) in patch.items():
            pre.setdefault(name,old)
    modes = {}
    for name,digest in pre.items():
        p = b.safe(src,name)
        if digest is None:
            b.need(name==NEW_HEADER and not p.exists() and not p.is_symlink(),
                   "unexpected new-source preimage "+name)
        else:
            b.need(b.sha(p)==digest,"wrong exact immutable restore preimage "+name)
            modes[name]=stat.S_IMODE(p.stat().st_mode)
    for name,want in VIRTUAL_OWNER_PINS.items():
        p=b.safe(src,name);b.need(b.sha(p)==want,"wrong exact ABI owner or stock GN input "+name)
        modes[name]=stat.S_IMODE(p.stat().st_mode)
    # Prior source inventory is authenticated by verified_folder. Only the
    # two original overlay C paths may be modified; supplemental stock and
    # newly added witness header remain separate.
    rows=b.js(proof/"actual-source-postimages.json")
    original_paths={row[0] for row in rows}
    b.need(len(rows)==len(original_paths) and set(original)<=original_paths and
           (set(pre)-set(original)).isdisjoint(original_paths),
           "unexpected original source inventory/supplement overlap")
    apply_exact(src,C_PATCH,original,modes)
    apply_exact(src,HIDDEN_PATCH,hidden,modes)
    apply_exact(src,ALPHA_PATCH,alpha,modes)
    # Length check for every exact #2089 shadow preimage before patch.
    for name,row in m["files"].items():
        if row["pre_sha256"] is not None:
            b.need(b.safe(src,name).stat().st_size==row["pre_bytes"],
                   "wrong exact #2089 shadow preimage length "+name)
    apply_exact(src,SHADOW_PATCH,shadow,modes,{NEW_HEADER:0o644})
    modes[NEW_HEADER]=0o644
    for name,row in m["files"].items():
        b.need(b.safe(src,name).stat().st_size==row["post_bytes"],
               "wrong exact shadow postimage length "+name)
    for name,row in retry["files"].items():
        b.need(b.safe(src,name).stat().st_size==row["pre_bytes"],
               "wrong exact retry source preimage bytes "+name)
    apply_exact(src,RETRY_PATCH,correction,modes)
    for name,row in retry["files"].items():
        b.need(b.safe(src,name).stat().st_size==row["post_bytes"],
               "wrong exact retry source postimage bytes "+name)
    final={}
    for patch in (original,hidden,alpha,shadow):
        final.update({name:new for name,(_,new) in patch.items()})
    final.update(VIRTUAL_OWNER_PINS)
    final.update({name:new for name,(_,new) in correction.items()})
    def verify_all():
        for name,digest,mode in rows:
            p=b.safe(src,name);want=final.get(name,digest)
            b.need((b.sha(p)==want and stat.S_IMODE(p.stat().st_mode)==mode)
                   if want is not None else not p.exists(),
                   "unexpected original source drift "+name)
        for name,want in final.items():
            p=b.safe(src,name)
            b.need(b.sha(p)==want and stat.S_IMODE(p.stat().st_mode)==modes[name],
                   "wrong exact supplemental or shadow source drift "+name)
        paint=b.safe(src,PAINTER).read_bytes()
        b.need(b"shadow_only=1" in paint and b"return false;" in
               paint.split(b"shadow_only=1",1)[1].split(b"})()",1)[0],
               "C route is not proven disabled in exact shadow painter")
        b.need(b"SandiumSDMRasterWitness" in b.safe(src,"cc/paint/paint_image.cc").read_bytes(),
               "missing exact shadow diagnostic marker")
        header=b.safe(src,RETRY_HEADER).read_bytes()
        impl=b.safe(src,RETRY_SOURCE).read_bytes()
        b.need(header.count(b"virtual uint64_t SandiumRasterWitnessForDiagnostic() const;")==1 and
               b"virtual uint64_t SandiumRasterWitnessForDiagnostic() const {" not in header and
               impl.count(b"uint64_t PaintImageGenerator::SandiumRasterWitnessForDiagnostic() const {\n  return 0;\n}")==1,
               "nonempty virtual body was not moved out-of-line exactly")
    verify_all()
    return final,modes,verify_all

def graph_audit(src,out,prior_owners,sources):
    ninja=rr.WORK/"depot_tools/ninja"
    edges=resolver.graph_edges(src,out,sorted(sources))
    def selection(root):
        with tempfile.TemporaryFile() as result:
            subprocess.run([str(ninja),"-C",str(out),"-t","inputs",root],
                           cwd=src,stdout=result,check=True,timeout=180)
            b.need(result.tell()<=512*1024**2,"production graph inputs exceed bound")
            result.seek(0)
            owners=resolver.reachable_owners(result,edges,sorted(sources))
            result.seek(0);digest=hashlib.sha256();reachable=set()
            for raw in result:
                digest.update(raw)
                v=raw.decode("utf-8",errors="strict").rstrip("\r\n")
                if re.fullmatch(r"obj/[A-Za-z0-9_./+-]+\.o",v):
                    reachable.add(resolver.target_name(v))
        return owners,reachable,digest.hexdigest()
    apk_owners,apk_reachable,apk_hash=selection("chrome_public_apk")
    native_owners,native_reachable,native_hash=selection("libchrome.so")
    selected={o["target"]:o for o in apk_owners}
    b.need(apk_owners==native_owners and len(apk_owners)==len(sources) and
           {o["source"] for o in apk_owners}==sources,
           "missing, duplicate, or differing selected production-reachable owners")
    b.need({k:selected.get(k) for k in prior_owners}==prior_owners,
           "restored exact prior nine graph edges differ")
    reachable=apk_reachable & native_reachable
    b.need(set(selected)<=reachable,"selected owner absent from either graph input set")
    return apk_owners,reachable,{"schema":"sandium-sdm2c-first-raster-shadow-owner-graph-v1",
        "roots_queried_inputs_only":["chrome_public_apk","libchrome.so"],
        "apk_input_sha256":apk_hash,"native_input_sha256":native_hash,
        "apk_reachable_object_count":len(apk_reachable),
        "native_reachable_object_count":len(native_reachable),
        "intersection_count":len(reachable),"owners":apk_owners,
        "targets":sorted(selected),"prior_nine_exact_graph_matched":True,
        "native_link_attempted":False,"full_header_closure_proven":False}

def dependency_audit(src,out,reachable,direct,headers):
    # Chromium's pinned wrapper may refuse "-t deps" while Siso owns state;
    # never bypass it. Existing journal cannot establish all dependents,
    # especially of a new header; at best compile bounded listed matches.
    report={"schema":"sdm2c-shadow-optional-dependency-journal-v1",
            "method":"pinned ninja -t deps (read-only, optional)",
            "journal_readable":False,"full_header_closure_proven":False,
            "all_reachable_header_dependents_proven":False,"matching_objects":{},
            "reachable_object_records":0,"valid_records":0,"stale_records":0,
            "direct_records":[],"fallback_reason":None}
    header_abs={str((src/k).resolve()):k for k in headers}
    ninja=rr.WORK/"depot_tools/ninja"
    with tempfile.TemporaryFile() as journal:
        try:
            ret=subprocess.run([str(ninja),"-C",str(out),"-t","deps"],cwd=src,
                               stdout=journal,stderr=subprocess.STDOUT,timeout=180)
        except subprocess.TimeoutExpired:
            report["fallback_reason"]="dependency journal query timed out";return report,[]
        if ret.returncode!=0:
            report["fallback_reason"]="pinned wrapper did not permit/read journal"
            report["tool_exit"]=ret.returncode;return report,[]
        if journal.tell()>512*1024**2:
            report["fallback_reason"]="dependency journal exceeded byte bound";return report,[]
        report["journal_bytes"]=journal.tell();journal.seek(0)
        digest=hashlib.sha256();matched={};seen=set();current=None
        for raw in journal:
            digest.update(raw);line=raw.decode("utf-8",errors="replace").rstrip("\r\n")
            if not line.startswith((" ","\t")):
                current=None
                m=re.fullmatch(r"(.+): #deps (\d+), deps mtime .+ \((VALID|STALE)\)",line)
                if not m:continue
                if m.group(3)=="VALID":report["valid_records"]+=1
                else:report["stale_records"]+=1
                if m.group(1) in reachable:
                    current=m.group(1);seen.add(current)
                continue
            if current is not None:
                header=header_abs.get(os.path.normpath(os.path.join(str(out),line.strip())))
                if header is not None:matched.setdefault(current,set()).add(header)
        report.update({"journal_sha256":digest.hexdigest(),
                       "reachable_object_records":len(seen),
                       "direct_records":sorted(set(direct)&seen),
                       "matching_objects":{k:sorted(v) for k,v in sorted(matched.items())},
                       "journal_readable":bool(report["valid_records"] or report["stale_records"])})
    if not report["journal_readable"]:
        report["fallback_reason"]="no parsed dependency records";return report,[]
    if set(report["direct_records"])!=set(direct):
        report["fallback_reason"]="journal lacks selected owner records";return report,[]
    extra=sorted(set(report["matching_objects"])-set(direct))
    if len(set(direct)|set(extra))>MAX_TARGETS:
        report["fallback_reason"]="discovered dependents exceed bounded native-only scope"
        return report,[]
    for target in extra:resolver.target_name(target)
    return report,extra

def run(head,number,r,state):
    c,h,a,parent,m,old,prior_owners,parent_objects=state
    rr.restore(r)
    src,proof,_,outputs=rr.verified_folder(r)
    out=src/"out"/b.OUTPUT
    apk=b.safe(out,"apks/ChromePublic.apk");lib=b.safe(out,"libchrome.so");args=b.safe(out,"args.gn")
    lib_before=b.sha(lib);args_before=b.sha(args)
    b.need(b.sha(apk)==rr.APK_SHA and args_before==outputs["args_sha256"],
           "wrong restored immutable APK/args")
    b.need(all(b.sha(b.safe(out,k))==want for k,want in old.items()),
           "wrong exact prior nine authenticated #2046 baseline objects")
    direct_sources={o["source"] for o in prior_owners.values()}|SHADOW_SOURCES|VIRTUAL_OWNERS
    b.need(len(direct_sources)==16,"wrong reviewed direct plus prior and ABI-owner source count")
    owners,reachable,graph=graph_audit(src,out,prior_owners,direct_sources)
    retry,prior_graph=validate_retry(m,prior_owners)
    b.need(graph==prior_graph,"retry mandatory native owner graph differs from actually observed #2104 graph")
    direct=graph["targets"]
    headers={k for k,v in m["files"].items() if k.endswith(".h") and v["pre_sha256"] is not None}
    headers|={k for k in a["source_postimages"] if k.endswith(".h")}|{HEADER}
    dep,extra=dependency_audit(src,out,reachable,direct,headers)
    targets=sorted(set(direct)|set(extra));dep.update({"direct_targets":direct,
          "selected_extra_targets":extra,"selected_target_count":len(targets),
          "target_limit":MAX_TARGETS,"new_header_not_in_prior_journal":NEW_HEADER,
          "selected_all_discovered_matches":not dep["fallback_reason"] and
              dep["journal_readable"] and set(dep["matching_objects"])<=set(targets)})
    b.need(len(targets)<=MAX_TARGETS and set(targets)<=reachable,
           "unsafe or unbounded native-only selected targets")
    before={t:b.sha(b.safe(out,t)) for t in targets}
    final,modes,verify_all=replay_sources(src,proof,c,h,a,m)
    REPORT.mkdir(parents=True,exist_ok=False)
    b.write(REPORT/"owner-graph.json",graph);b.write(REPORT/"dependency-audit.json",dep)
    b.write(REPORT/"exact-source-postimages.json",
            [[k,d,modes[k]] for k,d in sorted(final.items())])
    b.write(REPORT/"native-object-before.json",before)
    b.write(REPORT/"native-compile-command.json",{
        "tool":"pinned restored Siso", "mode":"ninja offline object targets only",
        "config":"googlechrome,remote-link","jobs":4,"targets":targets,
        "timeout_seconds":NATIVE_TIMEOUT_SECONDS,"apk_or_link_target_requested":False})
    print("SDM shadow native object scope: mandatory",len(direct),"optional",len(extra),
          "no link/ABI/header closure claim",flush=True)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in
              ("TOKEN","PASSWORD","SECRET","API_KEY","CREDENTIAL","AUTH","KEYSTORE","SIGNING","SSH_"))}
    env["DEPOT_TOOLS_UPDATE"]="0"
    env["PATH"]=str(rr.WORK/"depot_tools")+os.pathsep+env.get("PATH","")
    binary=b.safe(src,"third_party/siso/cipd/siso")
    b.need(binary.is_file() and os.access(binary,os.X_OK),"missing pinned restored Siso")
    with tempfile.TemporaryDirectory(prefix="sdm-shadow-native-siso-") as logs, \
         (REPORT/"native-compile.log").open("w") as log:
        cmd=[str(binary),"ninja","-C",str(out),"-offline","-config","googlechrome,remote-link",
             "-j","4","-log_dir",os.path.relpath(logs,out)]+targets
        result=subprocess.run(cmd,cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,
                              timeout=NATIVE_TIMEOUT_SECONDS)
    # Even a native compiler failure cannot be mislabeled success. Do not
    # publish any APK/lib or pass proof if compile did not complete.
    b.need(b.sha(apk)==rr.APK_SHA and b.sha(lib)==lib_before and b.sha(args)==args_before,
           "native object-only lane changed APK, native link or args")
    b.need(result.returncode==0,"bounded shadow native object compile failed; inspect native-compile.log")
    verify_all()
    after={t:b.sha(b.safe(out,t)) for t in targets}
    changed_sources=SHADOW_SOURCES|{RETRY_SOURCE}
    changed_owners={o["target"] for o in owners if o["source"] in changed_sources}
    b.need(len(changed_owners)==len(changed_sources)==8 and
           all(after[t]!=before[t] for t in changed_owners) and
           all(after[t]!=parent_objects[t] for t in changed_owners & set(parent_objects)),
           "directly changed shadow code object did not differ from baseline/prior trace")
    # Other prior/virtual/header-owner object bytes can legitimately differ
    # due header virtual changes, or remain equivalent. No fake equality gate.
    b.write(REPORT/"native-object-after.json",after)
    receipt={"schema":"sandium-m159-sdm2c-first-raster-shadow-native-outofline-retry-v1",
             "checkout":head,"parent":RETRY_PARENT,"pipeline_number":number,
             "baseline_pipeline":2046,"parent_trace_pipeline":2089,"retry_of_native_pipeline":2104,
             "retry_correction_patch_sha256":SHA[RETRY_PATCH],
             "retry_correction_manifest_sha256":SHA[RETRY_MANIFEST],
             "prior_2104_owner_graph_sha256":SHA[RETRY_GRAPH],
             "failed_2104_log_sha256":FAILED_LOG_SHA,
             "same_2104_native_owner_graph_verified":True,
             "prior_signed_trace_receipt_sha256":SHA[PARENT_RECEIPT],
             "manifest_sha256":SHA[SHADOW_MANIFEST],"patch_sha256":SHA[SHADOW_PATCH],
             "prior_patch_sha256":{k:SHA[k] for k in (C_PATCH,HIDDEN_PATCH,ALPHA_PATCH)},
             "owners":owners,"direct_targets":direct,"compiled_extra_targets":extra,"targets":targets,
             "owner_graph_sha256":b.sha(REPORT/"owner-graph.json"),
             "dependency_audit_sha256":b.sha(REPORT/"dependency-audit.json"),
             "source_postimages_sha256":b.sha(REPORT/"exact-source-postimages.json"),
             "native_command_sha256":b.sha(REPORT/"native-compile-command.json"),
             "native_compile_log_sha256":b.sha(REPORT/"native-compile.log"),
             "native_compile_log_bytes":(REPORT/"native-compile.log").stat().st_size,
             "native_compile_exit_code":result.returncode,
             "compiled_all_discovered_matches":dep["selected_all_discovered_matches"],
             "new_object_roster_sha256":b.sha(REPORT/"native-object-after.json"),
             "old_object_roster_sha256":b.sha(REPORT/"native-object-before.json"),
             "old_objects":before,"new_objects":after,
             "changed_direct_shadow_owners":sorted(changed_owners),
             "prior_nine_baseline_objects":old,"prior_nine_parent_objects":parent_objects,
             "native_compile_verified":True,"original_apk_sha256":rr.APK_SHA,
             "original_apk_unchanged":True,"original_libchrome_sha256":lib_before,
             "original_libchrome_unchanged":True,"original_args_sha256":args_before,
             "shadow_only":True,"candidate_c_rendering_DISABLED":True,
             "original_safe_gate_unchanged_source_proof":True,
             "native_link_attempted":False,"abi_safe_link_verified":False,
             "all_reachable_header_dependents_proven":False,"full_header_closure_proven":False,
             "apk_produced":False,"apk_published":False,"signing_attempted":False,
             "runtime_verified":False,"quality_gate_complete":False}
    receipt["source_postimages"]={k:[d,modes[k]] for k,d in sorted(final.items())}
    b.write(REPORT/"native-compile-proof.json",receipt)
    print("SDM2C_SHADOW_NATIVE_OUTOFLINE_RETRY_OBJECTS_VERIFIED_C_DISABLED_NO_APK_NO_LINK_NO_HEADER_CLOSURE",flush=True)

if __name__=="__main__":
    head,number,r,state=gate()
    if sys.argv[1:]==["preflight"]:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT,REPORT):
            b.need(not p.exists() and not p.is_symlink(),"fresh native worker required")
        print("SDM2C_SHADOW_NATIVE_EXACT_ADMISSION_VERIFIED",flush=True)
    elif sys.argv[1:]==["compile"]:
        run(head,number,r,state)
    else:
        raise ValueError("unknown native-only diagnostic mode")
