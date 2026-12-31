#!/usr/bin/env python3
"""UI compile-only candidate: exact M159 restore, Java/resources, no APK/link/sign."""
import os,sys,stat,subprocess,tempfile,json
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
ROOT=Path(__file__).resolve().parents[2]
PARENT='483c3d730766ab951b104b2ef3c71522a28dc9fd'
UI_CHECKOUT='2bf54247705a371d6d534ae2da2c6e972feeef2b'
PARENT_TREE='7cbd18e0759cf8b840e2f35fc48efcf1e03d455f'
BRANCH='experiment/sandium-m159-settings-ui-final-dex-dec31'
JOB='m159-settings-ui-final-dex'
CONFIG='66965bb609167380fc5932610032161464194621'
DELTA={'M\tci/upgrade159/settings_ui_final_dex.py'}
PATCH=ROOT/'ci/upgrade159/settings-combined-ui.patch'
PATCH_SHA='cf71205fcce7f49bdcc6b32e9b3856ab80961db1652e43a653050d367a15a304'
HASHES=ROOT/'ci/upgrade159/settings-combined-ui-hashes.json'
HASHES_SHA='aba66d144b83566feb02288bf29f481af6f065bb74c5439bef9ff94d678b4578'
REPORT=ROOT/'artifacts/settings-ui-final-dex'
UI_PROOF=ROOT/'ci/upgrade159/settings-ui-compile-proof.json'
UI_OWNERS=ROOT/'ci/upgrade159/settings-ui-2120-owners.json'
UI_OUTPUTS=ROOT/'ci/upgrade159/settings-ui-2120-compiled-outputs.json'
UI_PROOF_SHA='28507de68afa247f2b23537c6e7fe16914a984866c4f68567e78e76fd75a3594'
UI_OWNERS_SHA='ee71803fc992986c86d5f0c3037e3f77760c6145cafd96935a0f627448459374'
UI_OUTPUTS_SHA='1fa5dedb5584bd21be91c00156b33ed3ce2506be0c7dfefcaa19f08e0e8686ac'
EXPORTER_SHA='fcda12d06295db5a25d73df7a715a214ccbd0e443860f9575d1b20c7b1b6fb2c'
PROFGEN_SHA='a7816817e7099c516dfe6830f8fb16112c08664d3fa7970151c40cae4d46592f'
CORE_SHA='5138a77739110d86cebe4d786085293a24417e0f9e464564b0ef71ef89e91fa4'
REMOTE_SHA='935073af8fba037d454cc5579a2a4d00f5c612478972299259d724277ca8f7c8'
SOURCE_COMPAT_SHA='6e638131fdccf5317e031d15cf007399a66338a1c396df97640e4c83d4cbdd30'
LOGICAL_TARGETS=['chrome_java','chrome_app_java_resources']

def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')==JOB,'wrong isolated UI compile lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    b.need(bool(os.environ.get('BUILDBUDDY_API_KEY')),'missing existing remote execution credential')
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong direct reviewed ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='66965bb609167380fc5932610032161464194621' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong exact #2122 direct serialization-only retry delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(HASHES)==HASHES_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact patch/hash roster/readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong original verification tooling')
    b.need(b.sha(UI_PROOF)==UI_PROOF_SHA and b.sha(UI_OWNERS)==UI_OWNERS_SHA and b.sha(UI_OUTPUTS)==UI_OUTPUTS_SHA,'wrong actual independently reconciled #2120 receipts')
    b.need(b.sha(ROOT/'ci/upgrade159/export_m159_dex.py')==EXPORTER_SHA and b.sha(ROOT/'ci/upgrade159/sandium_m159_art_profile.py')==PROFGEN_SHA and b.sha(ROOT/'ci/upgrade159/dex_export_core.py')==CORE_SHA,'wrong independently reviewed export inputs')
    prior=b.js(UI_PROOF)
    b.need(prior['checkout']==UI_CHECKOUT and prior['parent']=='e94ac5fcb837780db302c63020c254ecf78f2d2a' and str(prior['pipeline'])=='2120' and prior['java_resource_compile_verified'] is True and prior['apk_produced'] is False and prior['signing_attempted'] is False and prior['original_apk_unchanged'] is True and prior['runtime_verified'] is False and prior['source_hashes']==b.js(HASHES) and prior['reviewed_ui_targets_sha256']==UI_OWNERS_SHA and prior['reviewed_ui_compiled_outputs_sha256']==UI_OUTPUTS_SHA and prior['targets']==b.js(UI_OWNERS)['compile_targets'],'wrong exact #2120 successful evidence')
    r=b.js(rr.RECEIPT_PATH)
    b.need(r['producer_checkout']==rr.PRODUCER and r['reconstruction_checkout']==rr.RECOVERY and r['physical_key']==rr.KEY and r['output_proof']['apk_sha256']==rr.APK_SHA and r['workspace_absolute_path']==str(rr.WORK),'wrong exact authenticated M159 receipt')
    return head,r

"""Held exact M159 direct Java/resource action ownership verifier.
Use inside authenticated #2118 retry after verified restore, digest/mode patch, GN gen.
No APK action. Pure helpers permit local fault rehearsal without fake CI proof.
"""
import hashlib,json,os,re,subprocess,zipfile
from pathlib import Path
UG='//chrome/android:chrome_java'
RG='//chrome/android:chrome_app_java_resources'
UA=UG+'__compile_java'
RA=RG+'__prepare'
APK='//chrome/android:chrome_public_apk'
SOURCE_PINS={
 'chrome/android/BUILD.gn':'5adeb80999a74a5d7294e9e642810a277d8cc0ed57f686e3c09170ed91768992',
 'build/config/android/rules.gni':'4754664c31997c627a83c7a497825808eade95824b2cf23b48dcde141454814b',
 'build/config/android/internal_rules.gni':'99d1d50f994ebfab3b863971956a5a83122d7cafaa937b4e6493d6fa8598645f',
 'build/android/gyp/prepare_resources.py':'203fa7dbaad40b1506372fd3872bd6cebbe63987b03c2cc09225c4c01ecee656',
 'build/android/gyp/compile_java.py':'609f692a3d5b49ee09e7b2ebc8e7d2201a1b83c6a5cd406ab622aba06db85d9e',
}
def need(v,m):
    if not v:raise ValueError(m)
def sha(p):
    need(p.is_file() and not p.is_symlink(),'expected regular file '+str(p))
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def bare(label):return label.split('(',1)[0]
def collect_labels(obj):
    if isinstance(obj,str):return {bare(obj)} if obj.startswith('//') and ':' in obj else set()
    if isinstance(obj,list):
        return set().union(*(collect_labels(x) for x in obj))
    if isinstance(obj,dict):
        return {bare(k) for k in obj if isinstance(k,str) and k.startswith("//") and ":" in k}|set().union(*(collect_labels(x) for x in obj.values()))
    return set()
def desc(table,label):
    need(isinstance(table,dict) and len(table)==1,'ambiguous GN target desc '+label)
    name,row=next(iter(table.items()))
    need(bare(name)==label and isinstance(row,dict),'wrong GN label '+label)
    return row
def listfield(row,key):
    v=row.get(key)
    need(isinstance(v,list) and v and all(isinstance(x,str) for x in v),'missing list '+key)
    return v
def safe_out(src,out,logical):
    prefix='//out/'+out.name+'/'
    need(logical.startswith(prefix),'output path outside verified output '+logical)
    rel=logical[len(prefix):]
    p=out/rel
    need(p.resolve().is_relative_to(out.resolve()) and not p.is_symlink() and '..' not in Path(rel).parts and not Path(rel).is_absolute(),'unsafe output path '+logical)
    return p
def manifest(src,out,row,logical,arg_prefix,required):
    p=safe_out(src,out,logical)
    need(logical in listfield(row,'inputs'),'generated source manifest not declared input '+logical)
    args=listfield(row,'args')
    expected=arg_prefix+os.path.relpath(p,out)
    # Java RSP exact arg @gen/...; resource --res-sources-path=gen/...
    need(args.count(expected)==1,'generated source manifest not uniquely bound to action argument '+expected)
    raw=p.read_text(encoding='utf-8')
    lines=raw.splitlines()
    need(lines and all(x and x==x.strip() for x in lines),'invalid generated source manifest')
    paths=[(out/x).resolve() for x in lines]
    need(all(x.is_relative_to(src.resolve()) for x in paths) and len(paths)==len(set(paths)),'invalid/duplicate generated manifest paths')
    need({(src/n).resolve() for n in required}<=set(paths),'reviewed source missing from action source manifest '+logical)
    return {'path':logical,'sha256':sha(p),'reviewed_entries':sorted(required)}
def graph(src,out,files,tables,dep_tables):
    rows={label:desc(tables[label],label) for label in (UG,RG,UA,RA)}
    need(rows[UG].get('type')=='group' and rows[RG].get('type')=='group','unexpected actual library group types')
    jav=rows[UA];res=rows[RA]
    need(jav.get('type')=='action' and jav.get('script')=='//build/android/gyp/compile_java.py','not exact ordinary Java compiler action')
    need(res.get('type')=='action' and res.get('script')=='//build/android/gyp/prepare_resources.py','not exact Android AAPT prepare action')
    for label,child in ((UG,UA),(RG,RA),(APK,UA),(APK,RA)):
        need(child in collect_labels(dep_tables[label]),'required actual action not reachable '+child+' via '+label)
    jnames=sorted(n for n in files if n.endswith('.java'))
    rnames=sorted(n for n in files if n.endswith('.xml'))
    need(jnames and rnames and len(jnames)+len(rnames)==len(files)-2,'unexpected changed UI source categories')
    ji=listfield(jav,'inputs');rs=listfield(res,'sources')
    for n in jnames:need(ji.count('//'+n)==1,'reviewed Java not unique actual compile input '+n)
    for n in rnames:need(rs.count('//'+n)==1,'reviewed resource not unique actual prepare source '+n)
    prefix='//out/'+out.name+'/gen/chrome/android/'
    jm=manifest(src,out,jav,prefix+'chrome_java.sources','@',jnames)
    rm=manifest(src,out,res,prefix+'chrome_app_java_resources.res.sources','--res-sources-path=',rnames)
    need('--strip-drawables' not in listfield(res,'args'),'resource owner strips drawables')
    jo=listfield(jav,'outputs');ro=listfield(res,'outputs')
    outputs={}
    for label,output_list,extension in ((UA,jo,'.javac.jar'),(RA,ro,'.resources.zip'),(RA,ro,'_R.txt')):
        hits=[n for n in output_list if n.endswith(extension)]
        need(len(hits)==1,'missing unique exact action output '+extension)
        safe_out(src,out,hits[0]);outputs[extension]=hits[0]
    need(outputs['.resources.zip']+'.info' in ro,'missing exact generated resource provenance sidecar')
    # Verify argument/output binding, not just filenames declared from graph.
    for row,key,arg in ((jav,'.javac.jar','--jar-path='),(res,'.resources.zip','--resource-zip-out'),(res,'_R.txt','--r-text-out')):
        value=os.path.relpath(safe_out(src,out,outputs[key]),out);args=listfield(row,'args')
        if arg.endswith('='):need(args.count(arg+value)==1,'actual output not bound to compiler argument '+arg)
        else:
            need(args.count(arg)==1 and args.index(arg)+1<len(args) and args[args.index(arg)+1]==value,'actual output not bound to compiler argument '+arg)
    targets=[safe_out(src,out,outputs[k]).relative_to(out).as_posix() for k in ('.javac.jar','.resources.zip')]
    need(all(not n.endswith(('.apk','.idsig')) for n in targets),'unexpected APK target')
    return {'schema':'sandium-m159-ui-direct-action-owners-v1','java':{'label':UA,'script':jav['script'],'sources':jnames,'manifest':jm,'action_sha256':digest(tables[UA])},
            'resources':{'label':RA,'script':res['script'],'sources':rnames,'manifest':rm,'action_sha256':digest(tables[RA])},
            'group_and_apk_dependency_graph_sha256':{k:digest(v) for k,v in dep_tables.items()},
            'outputs':outputs,'compile_targets':targets}
def inspect(src,out,files,gn,env,evidence):
    evidence.mkdir(parents=True,exist_ok=False)
    actual={n:sha(src/n) for n in SOURCE_PINS}
    (evidence/'source-pins.json').write_text(json.dumps(actual,sort_keys=True,indent=2)+'\n')
    need(actual==SOURCE_PINS,'pinned M159 build/action sources drift')
    def query(label,*args):
        name=label.split(':')[-1]+('-deps' if args else '')+'.json'
        raw=subprocess.check_output([str(gn),'desc',str(out),label,*args,'--format=json'],cwd=src,env=env,timeout=120)
        need(len(raw)<=64*1024**2,'GN graph too large')
        (evidence/name).write_bytes(raw)
        return json.loads(raw)
    tables={k:query(k) for k in (UG,RG,UA,RA)}
    deps={k:query(k,'deps','--all') for k in (UG,RG,APK)}
    for name in ('chrome_java.sources','chrome_app_java_resources.res.sources'):
        p=out/'gen/chrome/android'/name
        if p.is_file() and not p.is_symlink() and p.stat().st_size<16*1024**2:
            (evidence/name).write_bytes(p.read_bytes())
    result=graph(src,out,files,tables,deps)
    result['source_pins']=actual
    return result
def output_proof(src,out,graph):
    # Read actual compiled artifact payloads; not mock R.txt/class listing.
    java=safe_out(src,out,graph['outputs']['.javac.jar'])
    res=safe_out(src,out,graph['outputs']['.resources.zip'])
    rt=safe_out(src,out,graph['outputs']['_R.txt'])
    info=res.with_name(res.name+'.info')
    required_classes={n.split('/java/src/',1)[1][:-5]+'.class' for n in graph['java']['sources']}
    with zipfile.ZipFile(java) as z:
        names=z.namelist()
        need(len(names)==len(set(names)) and required_classes<=set(names),'actual javac JAR lacks reviewed classes')
    # R.txt proves resource symbol generation. Values XML is compiled into .arsc flat;
    # exact manifest and compiled resource zip plus symbol names jointly attest owner.
    rows=rt.read_text(encoding='utf-8').splitlines()
    symbols={(r.split()[1],r.split()[2]) for r in rows if len(r.split())>=3 and r.split()[0] in ('int','int[]')}
    expected=set()
    import xml.etree.ElementTree as ET
    for n in graph['resources']['sources']:
        p=Path(n);kind=p.parent.name.split('-',1)[0]
        if kind=='values':
            for el in ET.parse(src/n).getroot():
                if el.tag=='string':expected.add(('string',el.attrib['name']))
        else:expected.add((kind,p.stem))
    need(expected and expected<=symbols,'actual compiled R.txt lacks reviewed resource symbols '+str(sorted(expected-symbols)))
    with zipfile.ZipFile(res) as z:
        names=z.namelist()
        need(len(names)==len(set(names)) and any(n.endswith('.flat') for n in names),'actual resource ZIP lacks compiled flat payload')
        for kind,name in expected:
            if kind in ('drawable','xml'):
                need(any(n.endswith(kind+'_'+name+'.xml.flat') for n in names),'actual resource ZIP missing reviewed '+kind+' '+name)
    return {'java_class_count':len(required_classes),'reviewed_classes':sorted(required_classes),'resource_symbol_count':len(expected),'reviewed_resource_symbols':sorted(expected),
            'output_sha256':{n:sha(p) for n,p in {'javac.jar':java,'resources.zip':res,'R.txt':rt,'resources.zip.info':info}.items()}}


def run(head,r):
    rr.restore(r);src,proof,_,base=rr.verified_folder(r);out=src/'out'/b.OUTPUT;apk=out/'apks/ChromePublic.apk'
    b.need(b.sha(apk)==rr.APK_SHA,'original APK mismatch')
    files=b.js(HASHES);b.need(len(files)==14,'wrong fourteen reviewed files')
    modes={}
    inventory=b.js(proof/'actual-source-postimages.json')
    for name,v in files.items():
        p=b.safe(src,name)
        if v['pre'] is None:b.need(not p.exists() and not p.is_symlink(),'new icon already exists')
        else:
            b.need(p.is_file() and b.sha(p)==v['pre'],'reviewed source preimage differs '+name)
            modes[name]=stat.S_IMODE(p.stat().st_mode)
            rows=[row for row in inventory if row[0]==name]
            b.need(len(rows)==1 and rows[0][1]==v['pre'] and rows[0][2]==modes[name],'source restored mode differs from authenticated inventory '+name)
    subprocess.run(['git','apply','--check',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(PATCH)],cwd=src,check=True,timeout=30)
    for name,v in files.items():
        p=b.safe(src,name);b.need(p.is_file() and b.sha(p)==v['post'],'reviewed postimage differs '+name)
        if name in modes:
            if stat.S_IMODE(p.stat().st_mode)!=modes[name]:p.chmod(modes[name])
            b.need(stat.S_IMODE(p.stat().st_mode)==modes[name],'source mode drift '+name)
        else:
            # CI restore tooling keeps a restrictive umask. A reviewed new
            # non-executable source file must have the patch's exact 0644 mode.
            b.need(not p.is_symlink(),'new source must be regular '+name)
            if stat.S_IMODE(p.stat().st_mode)!=0o644:p.chmod(0o644)
            b.need(stat.S_IMODE(p.stat().st_mode)==0o644,'new file mode differs '+name)
    REPORT.mkdir(parents=True,exist_ok=False)
    env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH'))}
    env['DEPOT_TOOLS_UPDATE']='0';env['PATH']=str(rr.WORK/'depot_tools')+os.pathsep+env.get('PATH','')
    gn=rr.WORK/'depot_tools/gn';ninja=rr.WORK/'depot_tools/ninja'
    args=b.sha(out/'args.gn')
    with (REPORT/'gn-gen.log').open('w') as log:
        subprocess.run([str(gn),'gen',str(out)],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=420)
    b.need(b.sha(out/'args.gn')==args==base['args_sha256'],'GN args changed')
    owners=inspect(src,out,files,gn,env,REPORT/'graph-before')
    b.write(REPORT/'reviewed-ui-targets.json',owners)
    targets=owners['compile_targets']
    b.need(owners==b.js(UI_OWNERS),'actual UI owner/manifest graph differs from independently verified #2120')
    old_rows=b.js(proof/'actual-source-postimages.json')
    old_names={row[0] for row in old_rows}
    b.need({n for n,v in files.items() if v['pre'] is not None}<=old_names and not ({n for n,v in files.items() if v['pre'] is None}&old_names),'UI inventory paths differ from exact restored source')
    source_rows=[[name,files[name]['post'] if name in files else digest,mode] for name,digest,mode in old_rows]
    source_rows.extend([name,v['post'],0o644] for name,v in files.items() if v['pre'] is None)
    b.need(len(source_rows)==len(old_rows)+5 and len(source_rows)==len({r[0] for r in source_rows}),'wrong source inventory delta')
    def verify_source():
        for name,digest,mode in source_rows:
            p=b.safe(src,name)
            b.need((p.is_file() and b.sha(p)==digest and stat.S_IMODE(p.stat().st_mode)==mode) if digest is not None else not p.exists(),'unexpected source drift '+name)
    verify_source()
    b.write(REPORT/'actual-source-postimages.json',source_rows)
    b.need(b.sha(ROOT/'tools/ci_remote.py')==REMOTE_SHA and b.sha(ROOT/'tools/source_compat.py')==SOURCE_COMPAT_SHA,'wrong established remote execution adapter')
    sys.path.insert(0,str(ROOT/'tools'))
    import ci_remote,source_compat
    b.need(b.sha(Path(ci_remote.__file__))==REMOTE_SHA and b.sha(Path(source_compat.__file__))==SOURCE_COMPAT_SHA,'wrong actual loaded remote execution modules')
    import export_m159_dex as exporter
    import dex_export_core as core
    b.need(b.sha(Path(exporter.__file__))==EXPORTER_SHA and b.sha(Path(core.__file__))==CORE_SHA,'wrong loaded export modules')
    def actual_dex_graph(name):
        records={}
        for suffix,extra in (('action',()),('deps',('deps','--all'))):
            raw=subprocess.check_output([str(gn),'desc',str(out),exporter.DEX_TARGET,*extra,'--format=json'],cwd=src,env=env,timeout=120)
            b.need(len(raw)<=64*1024**2,'actual DEX graph too large')
            (REPORT/(name+'-'+suffix+'.json')).write_bytes(raw)
            records[suffix]=json.loads(raw)
        graph=exporter.graph_from_payload(records['action'],records['deps'],src,out)
        labels=collect_labels(records['deps'])
        b.need({UA,RA}<=labels,'actual R8 target does not reach reviewed Java/resource compile actions')
        b.need(graph==exporter.resolve_graph(src,out,rr.WORK/'depot_tools'),'actual DEX graph differs from pinned export adapter')
        return graph
    dex_before=actual_dex_graph('dex-before')
    b.need(dex_before['action_graph_sha256']=='950fc4fa95a33e78015cfde3dedddc2ccf9d69b4ddd911aae4f3b51c6e06fafb' and dex_before['dependency_graph_sha256']=='c116243b7d5bb5d2a67b9820e0585a9fd13d7727b6bde06ea3ff649e8ce1c5fb','DEX graph drift from #2121')
    print('M159_EXACT_UI_R8_GRAPH_ADMITTED '+dex_before['action_graph_sha256'],flush=True)
    remote_env=dict(env,BUILDBUDDY_API_KEY=os.environ['BUILDBUDDY_API_KEY'])
    receipt=core.export(src,out,rr.WORK/'depot_tools',REPORT,remote_env,exporter,ROOT/'ci/upgrade159/sandium_m159_art_profile.py',rr.APK_SHA,verify_source,head,b.sha(REPORT/'actual-source-postimages.json'),UI_PROOF_SHA)
    b.need(receipt['args_sha256']==args==base['args_sha256'],'wrong final DEX arguments')
    b.need(actual_dex_graph('dex-after')==dex_before,'actual R8 graph changed during export')
    b.need(inspect(src,out,files,gn,env,REPORT/'graph-after')==owners,'actual UI action graph changed during DEX export')
    compiled=output_proof(src,out,owners)
    b.write(REPORT/'reviewed-ui-compiled-outputs.json',compiled)
    b.need(b.sha(REPORT/'reviewed-ui-compiled-outputs.json')==UI_OUTPUTS_SHA and b.js(REPORT/'reviewed-ui-compiled-outputs.json')==b.js(UI_OUTPUTS),'R8 dependency UI compiled outputs differ from exact #2120 proof')
    b.need(b.sha(apk)==rr.APK_SHA,'original APK changed')
    verify_source()
    b.write(REPORT/'ui-dex-final-proof.json',{'schema':'sandium-m159-ui-dex-final-proof-v1','checkout':head,'parent':PARENT,
       'pipeline':os.environ.get('M159_PIPELINE'),'ui_compile_checkout':UI_CHECKOUT,'strict_remote_audits_sha256':receipt['remote_audits_sha256'],'ui_compile_receipt_sha256':UI_PROOF_SHA,'ui_owner_receipt_sha256':UI_OWNERS_SHA,
       'ui_compiled_outputs_receipt_sha256':UI_OUTPUTS_SHA,'reproduced_ui_compiled_outputs':True,
       'ui_dex_export_receipt_sha256':b.sha(REPORT/'ui-dex-export-receipt.json'),'dex_sha256':receipt['dex_sha256'],
       'actual_source_postimages_sha256':receipt['actual_source_postimages_sha256'],'original_apk_unchanged':True,
       'dex_export_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False})
    print('SANDIUM_SETTINGS_UI_FINAL_DEX_EXPORT_VERIFIED',flush=True)

if __name__=='__main__':
    h,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh UI worker required')
    elif sys.argv[1:]==['compile']:run(h,r)
    else:raise ValueError('unknown UI proof mode')
