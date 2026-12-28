#!/usr/bin/env python3
"""Code-only exact final M159 DEX and R8 mapping export. No APK/signing."""
import argparse, hashlib, json, os, re, stat, struct, subprocess, zipfile, zlib
from pathlib import Path, PurePosixPath
ROOT=Path(__file__).resolve().parents[2]
CHROMIUM='d5259508ce2741a8a95a777bc5322901f84ffbf2'
DEPOT='f16280dcfa3b87960a46ddd57f019f0f6a66c683'
PRODUCT='5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
DEX_TARGET='//chrome/android:chrome_public_apk__final_dex'
PROGUARD_SCRIPT='//build/android/gyp/proguard.py'
PROGUARD_SHA='6b1e2b8d8d4fe93a28a6bfe536c70d180ac30022ee90913a3992825d1c1f6b5f'
DEX=re.compile(r'classes(?:[2-9]|[1-9][0-9]+)?\.dex\Z')
HEX=re.compile(r'[a-f0-9]{64}\Z')

def need(v,m):
    if not v:raise ValueError(m)
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    need(p.is_file() and not p.is_symlink(),'expected exact regular file')
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def safe(root,n):
    r=PurePosixPath(n);need(n and not r.is_absolute() and r.as_posix()==n and '..' not in r.parts and '\\' not in n,'unsafe output path')
    p=root
    for x in r.parts:
        p=p/x;need(not p.is_symlink(),'symlink in exact output path')
    need(p.resolve().is_relative_to(root.resolve()),'output escapes root')
    return p
def validate_dex(raw):
    need(len(raw)>=112 and re.fullmatch(rb'dex\n(?:035|037|038|039|040|041)\x00',raw[:8]),'unknown DEX header/version')
    checksum=struct.unpack_from('<I',raw,8)[0]
    file_size,header_size,endian=struct.unpack_from('<III',raw,32)
    # No multi-container or unsupported extended representation is silently
    # admitted. The actual Chromium output must satisfy standalone DEX.
    need(file_size==len(raw) and header_size in (112,120) and endian==0x12345678,'wrong standalone DEX size/header/endian')
    need(hashlib.sha1(raw[32:]).digest()==raw[12:32] and zlib.adler32(raw[12:])&0xffffffff==checksum,'wrong DEX internal signature/checksum')
    if header_size==120:
        container,offset=struct.unpack_from('<II',raw,112)
        need(container==len(raw) and offset==0,'unexpected multi-DEX container')
    return {'sha256':digest(raw),'bytes':len(raw),'dex_version':raw[4:7].decode('ascii')}
def merge_dex(jars):
    # Exact M159 MergeDexAndServices ordering: source jar order, sorted member
    # names, one jar preserves names; multiple jars renumber sequentially.
    index=0;seen=set()
    for jar in jars:
        with zipfile.ZipFile(jar) as z:
            allnames=z.namelist();need(len(allnames)==len(set(allnames)),'duplicate DEX jar member')
            for n in sorted(x for x in allnames if x.endswith('.dex')):
                dest=n if len(jars)==1 else 'classes'+(str(index+1) if index else '')+'.dex'
                need(DEX.fullmatch(dest) and dest not in seen and z.getinfo(n).file_size<=512*1024**2,'invalid DEX name/member')
                raw=z.read(n);proof=validate_dex(raw);seen.add(dest);index+=1;yield dest,raw,proof
    need(seen=={'classes'+(str(i+1) if i else '')+'.dex' for i in range(len(seen))} and seen,'non-contiguous final DEX')
def git(p,*args):return subprocess.check_output(['git','-C',str(p),*args],text=True,timeout=60).strip()

def graph_from_payload(payload,deps,src,out):
    need(isinstance(payload,dict) and set(payload)=={DEX_TARGET},'wrong actual exact final DEX action label')
    row=payload[DEX_TARGET];need(row.get('type')=='action' and row.get('script')==PROGUARD_SCRIPT,'final DEX is not exact release R8 action')
    outputs=row.get('outputs');args=row.get('args')
    need(isinstance(outputs,list) and outputs and len(outputs)==len(set(outputs)) and all(isinstance(x,str) for x in outputs) and isinstance(args,list) and all(isinstance(x,str) for x in args),'invalid actual R8 action outputs/arguments')
    prefix='//out/'+out.name+'/'
    need(all(x.startswith(prefix) and not x.endswith(('.apk','.idsig')) for x in outputs),'R8 action output escapes isolated output or signs APK')
    rel=[x[len(prefix):] for x in outputs]
    for x in rel:safe(out,x)
    jars=[x for x in rel if x.endswith('.r8dex.jar')]
    mappings=[x for x in rel if x.endswith('.mapping')]
    need(len(jars)==len(mappings)==1,'actual release R8 action lacks a unique final DEX jar/mapping')
    def bound(flag,expected):
        indexes=[i for i,x in enumerate(args) if x==flag]
        need(len(indexes)==1 and indexes[0]+1<len(args),'missing exact R8 output argument '+flag)
        value=args[indexes[0]+1];need((out/value).resolve()==safe(out,expected).resolve(),'actual R8 action argument differs from declared output '+flag)
    bound('--output-path',jars[0]);bound('--mapping-output',mappings[0])
    deptext=json.dumps(deps,sort_keys=True,separators=(',',':'))
    need('chrome_public_apk__create' not in deptext and 'ChromePublic.apk.idsig' not in deptext and '__sandium_art_profile' not in deptext,'DEX-only dependency graph reaches APK/sign/profile action')
    return {'schema':'sandium-m159-dex-action-graph-v1','target':DEX_TARGET,'script':PROGUARD_SCRIPT,'script_sha256':PROGUARD_SHA,
            'outputs':outputs,'compile_target':jars[0],'jar_paths':jars,'mapping_path':mappings[0],
            'action_graph_sha256':digest(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()),
            'dependency_graph_sha256':digest(deptext.encode())}


def resolve_graph(src,out,dep):
    need(sha(src/PROGUARD_SCRIPT[2:])==PROGUARD_SHA,'wrong actual exact M159 R8 source owner')
    def gn(*args):return json.loads(subprocess.check_output([str(dep/'gn'),'desc',str(out),DEX_TARGET,*args,'--format=json'],cwd=src,text=True,timeout=120))
    return graph_from_payload(gn(),gn('deps','--all'),src,out)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True,type=Path);parser.add_argument('--artifact',required=True,type=Path);parser.add_argument('--checkout',required=True);parser.add_argument('--admission',required=True,type=Path);a=parser.parse_args()
    out=a.out.resolve();src=out.parents[1];dep=src.parent/'depot_tools';art=a.artifact
    admission=json.loads(a.admission.read_bytes());need(admission['approved'] is True and admission['mode']=='dex' and admission['chromium']==CHROMIUM and admission['product_parent']==PRODUCT,'wrong DEX-only admission')
    need(git(ROOT,'rev-parse','HEAD')==a.checkout==os.environ['CIRCLE_SHA1'] and git(src,'rev-parse','HEAD')==CHROMIUM and git(dep,'rev-parse','HEAD')==DEPOT,'wrong actual source identity')
    need(not (out/'apks/ChromePublic.apk').exists() and not (out/'apks/ChromePublic.apk.idsig').exists(),'DEX-only lane produced signed output')
    cfg=admission['dex_export']
    source_rows=json.loads((art/'actual-source-postimages.json').read_bytes())
    need(len(source_rows)==len({v[0] for v in source_rows}) and len(source_rows)>=admission['overlay_file_count'],'wrong actual source postimage inventory')
    for name,h,mode in source_rows:
        need(not any(x in ('.git','out') for x in PurePosixPath(name).parts),'unsafe actual source postimage')
        path=safe(src,name)
        need((path.is_file() and sha(path)==h and stat.S_IMODE(path.stat().st_mode)==mode) if h is not None else not path.exists(),'actual candidate source changed during DEX compile: '+name)
    graph=resolve_graph(src,out,dep);need(graph==json.loads((art/'dex-graph.json').read_bytes()),'actual R8 graph changed after code compile')
    jars=[safe(out,n) for n in graph['jar_paths']]
    mapping=safe(out,graph['mapping_path']);need(mapping.is_file() and mapping.stat().st_size<=256*1024**2,'actual R8 mapping missing')
    mapping_raw=mapping.read_bytes();need(mapping_raw and re.search(rb'(?m)^\S+ -> \S+:$',mapping_raw),'invalid R8 mapping')
    dest=art/'dex-code.zip';records={}
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_STORED) as z:
        for name,raw,proof in merge_dex(jars):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED;info.external_attr=0o100644<<16
            z.writestr(info,raw);records[name]=proof
    mapdst=art/'r8-mapping.txt'
    with mapdst.open('xb') as f:f.write(mapping_raw)
    helper=safe(ROOT,cfg['profile_helper']['path']);need(sha(helper)==cfg['profile_helper']['sha256'],'wrong reviewed Profgen helper')
    cp=src/'third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar'
    refs=json.loads(subprocess.check_output(['python3',str(helper),'list-jars','--classpath',str(cp),'--source-root',str(src)],text=True,timeout=60))
    need(refs and len(refs)==len(set(refs)) and all(n.startswith('//') for n in refs),'wrong pinned Profgen JAR deps')
    jarsha={n:sha(safe(src,n[2:])) for n in refs}
    receipt={'schema':'sandium-m159-dex-export-v1','checkout':a.checkout,'chromium':CHROMIUM,'depot':DEPOT,'product_parent':PRODUCT,
        'target_kind':'unsigned_dex_only','apk_produced':False,'signing_attempted':False,'admission_sha256':sha(a.admission),
        'overlay_sha256':admission['reviewed_overlay']['sha256'],'overlay_postimages_sha256':sha(art/'admitted-overlay-postimages.json'),'actual_source_postimages_sha256':sha(art/'actual-source-postimages.json'),
        'args_sha256':sha(out/'args.gn'),'gn_action_graph_sha256':graph['action_graph_sha256'],
        'dex_target':DEX_TARGET,'dex_dependency_graph_sha256':graph['dependency_graph_sha256'],'dex_graph_receipt_sha256':sha(art/'dex-graph.json'),
        'jar_inputs':{n:sha(safe(out,n)) for n in graph['jar_paths']},'dex_archive_sha256':sha(dest),
        'dex_sha256':{n:v['sha256'] for n,v in records.items()},'dex_records':records,'r8_mapping_sha256':sha(mapdst),
        'profgen_jars_sha256':jarsha,'jdk_release_sha256':sha(src/'third_party/jdk/current/release'),'clang_revision':(src/'third_party/llvm-build/Release+Asserts/cr_build_revision').read_text().strip()}
    need(receipt['args_sha256']==admission['args_sha256'] and HEX.fullmatch(receipt['dex_dependency_graph_sha256']),'actual DEX graph args/dependency proof changed')
    p=art/'dex-export-receipt.json'
    with p.open('x') as f:json.dump(receipt,f,indent=2,sort_keys=True);f.write('\n')
    print('M159_EXACT_DEX_ONLY_EXPORT_VERIFIED '+sha(p),flush=True)
if __name__=='__main__':main()
