#!/usr/bin/env python3
"""Build-only feasibility proof. No APK, source mutation, evaluation or device.
Creates one new GN target in an explicitly selected exact M158 checkout only.
Run --check-crx for offline proof; --stage requires exact source blob identities.
Do not wire this target into the APK. It tests upstream cross generation first.
"""
from pathlib import Path
import argparse, hashlib, json, sys, zipfile

CHROMIUM='52bdd21723d5db0c9ab11716d38feac74828cf84'
V8='b601a2347f005e8bfadd32f285df97ffba5cf1bd'
CRX_SHA='c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590'
GRAPH_SHA='93e23ddcfd83e888a8f1d94cdfdad7c9778e95a90fd73f6bf4b8b2e5da102e19'
OUT=Path('tools/code_cache_generator/sandium_ubo_feasibility')
BLOBS={
    'tools/code_cache_generator/code_cache_generator.cc':'539698f351423a838e201ea49b576c150032fa32',
    'tools/code_cache_generator/BUILD.gn':'1004b084dd2cfa3e263b15f91517709816bdc97b',
    'ui/webui/resources/tools/generate_code_cache.gni':'239583ec2443b0753993e558f912d9bc14d0961d',
    'third_party/blink/renderer/core/exported/web_bundled_code_cache_generator.cc':'b32f3042829d8881e12e775a83ddf329c169ece8',
    'third_party/blink/public/web/web_bundled_code_cache_generator.h':'f65f09275490b1e29dec6eb97cb47e9249ac2656',
    'tools/v8_context_snapshot/v8_context_snapshot.gni':'ebce96fb84a8607c63db69175c557cbb83a1d6f3',
    'tools/v8_context_snapshot/BUILD.gn':'659e07bbaea110a3139c054a9eb2a73774c936f5',
    'build/toolchain/linux/BUILD.gn':'fa3d1ba0cb4ea11312bf94cf482e0152f59225e4',
    'v8/gni/snapshot_toolchain.gni':'37ed262640d048a6fa5923279ae0388c1c0ae766',
    'v8/src/snapshot/code-serializer.h':'a665c3ad6fe7cc25f4f4880dc0e36389111f0a05',
    'v8/src/snapshot/code-serializer.cc':'b8a3a507d5cb6a774e79120bf0e53e0cb6d39ac9',
    'v8/src/snapshot/snapshot.cc':'4e8e1b44f76c8c47ec706d09cd521b75c7555272',
    'third_party/blink/renderer/platform/loader/fetch/cached_metadata.h':'3148111e1207f7fb820560d567634d855a6ebc1f',
    'third_party/blink/renderer/platform/loader/fetch/url_loader/cached_metadata_handler.h':'64a508bfafdfef0e5c75ea1275ae985ccfdab87b',
}
PATHS='''js/arglist-parser.js
js/assets.js
js/background.js
js/biditrie.js
js/broadcast.js
js/cachestorage.js
js/commands.js
js/console.js
js/contextmenu.js
js/cosmetic-filtering.js
js/dynamic-net-filtering.js
js/filtering-context.js
js/filtering-engines.js
js/hnswitches.js
js/hntrie.js
js/html-filtering.js
js/httpheader-filtering.js
js/i18n.js
js/jsonpath.js
js/logger.js
js/make-scriptlets.js
js/make-utils.js
js/messaging.js
js/mrucache.js
js/pagestore.js
js/publicsuffix.js
js/redirect-engine.js
js/redirect-resources.js
js/regex-analyzer.js
js/resources/abort-current-script.js
js/resources/attribute.js
js/resources/base.js
js/resources/cookie.js
js/resources/create-html.js
js/resources/href-sanitizer.js
js/resources/json-edit.js
js/resources/json-prune.js
js/resources/localstorage.js
js/resources/noeval.js
js/resources/object-prune.js
js/resources/parse-replace.js
js/resources/prevent-addeventlistener.js
js/resources/prevent-bab.js
js/resources/prevent-clipboard-write.js
js/resources/prevent-dialog.js
js/resources/prevent-fetch.js
js/resources/prevent-innerHTML.js
js/resources/prevent-navigation.js
js/resources/prevent-settimeout.js
js/resources/prevent-xhr.js
js/resources/proxy-apply.js
js/resources/replace-argument.js
js/resources/run-at.js
js/resources/safe-self.js
js/resources/scriptlets.js
js/resources/set-constant.js
js/resources/shared.js
js/resources/spoof-css.js
js/resources/stack-trace.js
js/resources/utils.js
js/resources/vod.js
js/reverselookup.js
js/s14e-serializer.js
js/safe-replace.js
js/scriptlet-filtering-core.js
js/scriptlet-filtering.js
js/start.js
js/static-ext-filtering-db.js
js/static-ext-filtering.js
js/static-filtering-io.js
js/static-filtering-parser.js
js/static-net-filtering.js
js/storage.js
js/tab.js
js/tasks.js
js/text-encode.js
js/text-utils.js
js/traffic.js
js/trusted-sites.js
js/trusted-tokens.js
js/ublock.js
js/uri-utils.js
js/url-net-filtering.js
js/urlskip.js
js/utils.js
js/vapi-background-ext.js
js/vapi-background.js
js/vapi-common.js
js/vapi-contexts.js
js/vapi-network.js
js/vapi-scripting.js
js/vapi-toolbar.js
js/webext.js
lib/csstree/css-tree.js
lib/publicsuffixlist/publicsuffixlist.js
lib/punycode.js
lib/regexanalyzer/regex.js'''.splitlines()

def need(cond,msg):
    if not cond: raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def git_blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def validate_crx(crx):
    raw=crx.read_bytes()
    need(len(raw)==4450487 and sha(raw)==CRX_SHA,'incorrect signed publisher package')
    need(PATHS==sorted(set(PATHS)) and len(PATHS)==97 and sha(('\n'.join(PATHS)+'\n').encode())==GRAPH_SHA,'incorrect module graph')
    with zipfile.ZipFile(crx) as z:
        need(len(z.namelist())==791 and len(set(z.namelist()))==791,'unexpected package contents')
        m=json.loads(z.read('manifest.json'))
        need(m['manifest_version']==2 and m['version']=='1.78.2','wrong version')
        payload={p:z.read(p) for p in PATHS}
        for p,b in payload.items():
            need(not p.startswith('/') and '..' not in Path(p).parts and p.endswith('.js'),'unsafe graph entry')
            need(b and b.decode('utf8').encode('utf8')==b,'nonexact UTF8 in '+p)
    receipt={'chromium':CHROMIUM,'v8':V8,'crx_sha256':CRX_SHA,'static_graph_plus_psl_sha256':GRAPH_SHA,'files':{p:sha(v) for p,v in payload.items()}}
    need(sum(map(len,payload.values()))==1837057,'unexpected source byte count')
    return payload,receipt

GN_HEAD='''# Isolated, build-only cross-generation feasibility. No APK target depends on this.
import("//tools/v8_context_snapshot/v8_context_snapshot.gni")
import("//v8/gni/snapshot_toolchain.gni")

assert(is_android && current_cpu == "arm64" && target_cpu == "arm64")
assert(host_os == "linux" && host_cpu == "x64" && is_official_build)
assert(v8_snapshot_toolchain == "//build/toolchain/linux:clang_x64_v8_arm64")
assert(v8_use_external_startup_data && include_both_v8_snapshots &&
       use_v8_context_snapshot)
assert(v8_context_snapshot_filename == "v8_context_snapshot_64.bin")

_generator = "//tools/code_cache_generator($v8_snapshot_toolchain)"
_generator_path = get_label_info(_generator, "root_out_dir") +
                  "/code_cache_generator"
_modules = [
'''
GN_TAIL=''']

template("snapshot_cache_proof") {
  action(target_name) {
    script = "generate.py"
    _snapshot = invoker.snapshot_file
    _kind = invoker.snapshot_kind
    _out = "$target_gen_dir/$_kind"
    deps = [ _generator, invoker.snapshot_target ]
    inputs = [ "input_manifest.json", _snapshot, _generator_path ]
    outputs = [ "$_out/receipt.json" ]
    foreach(module, _modules) {
      inputs += [ "input/$module" ]
      outputs += [ "$_out/$module.code_cache" ]
    }
    args = [
      "--generator",
      rebase_path(_generator_path, root_build_dir),
      "--kind",
      _kind,
      "--snapshot",
      rebase_path(_snapshot, root_build_dir),
      "--in",
      rebase_path("input", root_build_dir),
      "--manifest",
      rebase_path("input_manifest.json", root_build_dir),
      "--out",
      rebase_path(_out, root_build_dir),
    ]
  }
}

snapshot_cache_proof("default_snapshot") {
  snapshot_file = "$root_out_dir/snapshot_blob.bin"
  snapshot_kind = "default"
  snapshot_target = "//v8:run_mksnapshot_default"
}
snapshot_cache_proof("context_snapshot") {
  snapshot_file = "$root_out_dir/$v8_context_snapshot_filename"
  snapshot_kind = "context"
  snapshot_target = "//tools/v8_context_snapshot"
}
group("proof") {
  deps = [ ":default_snapshot", ":context_snapshot" ]
}
'''
def render_gn(): return GN_HEAD+''.join('  "'+p+'",\n' for p in PATHS)+GN_TAIL

RUNNER=r'''#!/usr/bin/env python3
"""Stock exact-arm64 snapshot host generator proof; NEVER executes modules."""
from pathlib import Path
import argparse, hashlib, json, struct, subprocess

def d(raw):return hashlib.sha256(raw).hexdigest()
def need(cond,m):
    if not cond:raise ValueError(m)

# Exact M158 stock outer Blink CachedMetadataHeader is uint32 marker=3,
# uint32 type, uint64 tag. Native LE64 V8 header (DEPS b601a2347...)
# contains uint32 magic/version, 32-byte optional SHA source field,
# uint32 flag/read-only checksum/payload length/trusted length/checksum,
# aligned to 64 bytes. This is only structural metadata checking; NOT proof
# of actual consumption or source/evaluation safety, but the independent
# read-only snapshot checksum must match the exact target file.
def check_cache(b,expected_snapshot):
    need(len(b)>80,'empty or too short stock cache')
    marker,typ,tag=struct.unpack_from('<IIQ',b)
    need(marker==3 and typ!=0,'wrong Blink CachedMetadataHeader')
    v8_magic,v8_version=struct.unpack_from('<II',b,16)
    flags,snapshot,payload,trusted,check=struct.unpack_from('<IIIII',b,56)
    need(payload==len(b)-80 and payload>0 and 0<=trusted<=payload and payload%8==0 and trusted%8==0,'invalid V8 payload bounds')
    need(snapshot==expected_snapshot,'cache serialized against wrong target read-only snapshot')
    return {'bytes':len(b),'sha256':d(b),'type':typ,'tag':tag,
            'v8_magic':v8_magic,'v8_version':v8_version,'v8_flags':flags,
            'v8_readonly_checksum':snapshot,'v8_payload_bytes':payload,
            'v8_trusted_payload_bytes':trusted,'v8_payload_checksum':check,
            'v8_source_field_hex':b[24:56].hex()}

def main():
    p=argparse.ArgumentParser()
    for n in ('generator','snapshot','in','manifest','out'):p.add_argument('--'+n,required=True,type=Path)
    p.add_argument('--kind',required=True,choices=('default','context'))
    a=p.parse_args(); inp=getattr(a,'in'); print('SANDIUM_UBO_CODEGEN_PROOF_BEGIN',a.kind,flush=True)
    m=json.loads(a.manifest.read_text(encoding='utf8'))
    files=m['files']
    need(m['crx_sha256']=='c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590' and len(files)==97,'wrong input manifest')
    need(d(('\n'.join(sorted(files))+'\n').encode())=='93e23ddcfd83e888a8f1d94cdfdad7c9778e95a90fd73f6bf4b8b2e5da102e19','wrong graph')
    for f,h in files.items():
        need(not Path(f).is_absolute() and '..' not in Path(f).parts and f.endswith('.js'),'unsafe input')
        file=inp/f;need(file.is_file() and not file.is_symlink() and d(file.read_bytes())==h,'wrong module '+f)
        (a.out/f).parent.mkdir(parents=True,exist_ok=True)
    opt='--snapshot_blob' if a.kind=='default' else '--context_snapshot'
    need(a.generator.is_file() and a.snapshot.is_file() and a.snapshot.stat().st_size>0,'missing target generator/snapshot')
    # Absolute paths avoid host/target working-directory mixup. No module code is run.
    cmd=[str(a.generator.resolve()),f'--in_folder={inp.resolve()}', '--in_files='+','.join(sorted(files)),
         f'--out_folder={a.out.resolve()}','--out_file_suffix=.code_cache',opt+'='+str(a.snapshot.resolve())]
    subprocess.run(cmd,check=True)
    # Exact DEPS V8 snapshot.cc kReadOnlySnapshotChecksumOffset=12 LE32.
    # Independently compare target file's value with every generated cache.
    snapshot_data=a.snapshot.read_bytes()
    need(len(snapshot_data)>80,'truncated target snapshot')
    expected_snapshot=struct.unpack_from('<I',snapshot_data,12)[0]
    outputs={p:check_cache((a.out/(p+'.code_cache')).read_bytes(),expected_snapshot) for p in sorted(files)}
    headers={tuple(r[k] for k in ('type','v8_magic','v8_version','v8_flags','v8_readonly_checksum')) for r in outputs.values()}
    need(len(headers)==1,'inconsistent per-variant metadata headers')
    rec={**m,'kind':a.kind,'generator_sha256':d(a.generator.read_bytes()),'snapshot_sha256':d(snapshot_data),'target_snapshot_readonly_checksum':expected_snapshot,'cache_files':outputs,'total_cache_bytes':sum(r['bytes'] for r in outputs.values()),'status':'structural build-only proof; no Android consumption tested'}
    (a.out/'receipt.json').write_text(json.dumps(rec,indent=2)+'\n',encoding='utf8')
    print('SANDIUM_UBO_CODEGEN_PROOF_DONE',a.kind,rec['total_cache_bytes'],flush=True)
if __name__=='__main__': main()
'''

def stage(root,crx):
    root=root.resolve(strict=True);payload,rec=validate_crx(crx)
    for rel,expected in BLOBS.items():
        f=root/rel
        need(f.is_file() and not f.is_symlink() and git_blob(f.read_bytes())==expected,'unexpected exact source '+rel)
    dst=root/OUT
    need(not dst.exists() and not dst.is_symlink() and dst.parent.resolve()==(root/OUT.parent).resolve() and dst.parent.resolve().is_relative_to(root),'existing/unsafe proof dir')
    dst.mkdir()
    (dst/'BUILD.gn').write_text(render_gn(),encoding='utf8',newline='\n')
    (dst/'generate.py').write_text(RUNNER,encoding='utf8',newline='\n')
    (dst/'input_manifest.json').write_text(json.dumps(rec,indent=2)+'\n',encoding='utf8',newline='\n')
    for p,b in payload.items():
        f=dst/'input'/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b)
    print('ONLY NEW BUILD-ONLY TARGET CREATED:',dst)
    print('To build in Linux CI after normal GN configuration: ninja -C <out> tools/code_cache_generator/sandium_ubo_feasibility:proof')

def main():
    a=argparse.ArgumentParser();a.add_argument('--crx',required=True,type=Path);a.add_argument('--stage',type=Path);a.add_argument('--print-gn',action='store_true');x=a.parse_args()
    p,rec=validate_crx(x.crx)
    if x.print_gn:print(render_gn(),end='');return
    if x.stage:stage(x.stage,x.crx);return
    compile(RUNNER,'generate.py','exec')
    print(json.dumps({**{k:v for k,v in rec.items() if k!='files'},'count':len(p),'module_source_bytes':sum(map(len,p.values())),'runner_syntax':'pass','status':'offline exact inputs; no GN generation/compile/device proof'}))
if __name__=='__main__':main()
