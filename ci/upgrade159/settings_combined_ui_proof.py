#!/usr/bin/env python3
"""UI compile-only candidate: exact M159 restore, Java/resources, no APK/link/sign."""
import os,sys,stat,subprocess,tempfile,json
from pathlib import Path
import full_workspace_backup as b
import reconstructed_readback as rr
ROOT=Path(__file__).resolve().parents[2]
PARENT='e94ac5fcb837780db302c63020c254ecf78f2d2a'
PARENT_TREE='440f214af70dee8f27fed0ca0c0f1e65473e5c74'
BRANCH='experiment/sandium-m159-settings-combined-ui-proof-dec31'
JOB='m159-settings-combined-ui-proof'
CONFIG='ae3b16da48b142eea7c8a0f639ab063cd09ec80f'
DELTA={'M\tci/upgrade159/settings_combined_ui_proof.py'}
PATCH=ROOT/'ci/upgrade159/settings-combined-ui.patch'
PATCH_SHA='cf71205fcce7f49bdcc6b32e9b3856ab80961db1652e43a653050d367a15a304'
HASHES=ROOT/'ci/upgrade159/settings-combined-ui-hashes.json'
HASHES_SHA='aba66d144b83566feb02288bf29f481af6f065bb74c5439bef9ff94d678b4578'
REPORT=ROOT/'artifacts/settings-combined-ui-proof'
LOGICAL_TARGETS=['chrome_java','chrome_app_java_resources']

def gate():
    b.need(os.environ.get('CIRCLE_BRANCH')==BRANCH and os.environ.get('CIRCLE_PROJECT_REPONAME')=='Sandium-2' and os.environ.get('CIRCLE_JOB')==JOB,'wrong isolated UI compile lane')
    b.need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing credentials prohibited')
    os.environ.pop('BUILDBUDDY_API_KEY',None)
    head=b.git(ROOT,'rev-parse','HEAD')
    b.need(head==os.environ['CIRCLE_SHA1'] and b.git(ROOT,'rev-list','--parents','-n','1',head).split()==[head,PARENT] and b.git(ROOT,'rev-parse',PARENT+'^{tree}')==PARENT_TREE,'wrong direct reviewed ancestry')
    b.need(b.git(ROOT,'rev-parse',PARENT+':.circleci/config.yml')=='ae3b16da48b142eea7c8a0f639ab063cd09ec80f' and b.git(ROOT,'rev-parse',head+':.circleci/config.yml')==CONFIG and set(b.git(ROOT,'diff','--no-renames','--name-status',PARENT,head).splitlines())==DELTA,'wrong reviewed exact direct #2118 one-file owner retry delta')
    b.need(b.sha(PATCH)==PATCH_SHA and b.sha(HASHES)==HASHES_SHA and b.sha(Path(rr.__file__))=='57204e5d623f6bba449d23b1e5a2e6a8801d2ffbc973f028296cd2069c228bbf','wrong exact patch/hash roster/readback helper')
    b.need(b.sha(Path(b.__file__))==rr.HELPER_SHA and b.sha(Path(rr.reconstruction.__file__))=='cef619f11adebe681ca21f22f1600869fb20242b2362ae947829e9637ddfe970' and b.sha(rr.PINS)==rr.PINS_SHA and b.sha(rr.RECEIPT_PATH)==rr.RECEIPT_SHA,'wrong original verification tooling')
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
    binary=src/'third_party/siso/cipd/siso';b.need(binary.is_file() and os.access(binary,os.X_OK),'missing pinned Siso')
    # Only independent Java/resource library targets; no APK action.
    with tempfile.TemporaryDirectory(prefix='sat-appearance-ui-siso-') as logs,(REPORT/'ui-compile.log').open('w') as log:
        result=subprocess.run([str(binary),'ninja','-C',str(out),'-offline','-config','googlechrome,remote-link','-j','4','-log_dir',os.path.relpath(logs,out)]+targets,cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1500)
    b.need(b.sha(apk)==rr.APK_SHA,'original APK changed')
    b.need(result.returncode==0,'Java/resource compile failed; inspect ui-compile.log')
    b.need(inspect(src,out,files,gn,env,REPORT/'graph-after')==owners,'actual UI action graph changed during compile')
    artifacts=output_proof(src,out,owners)
    b.write(REPORT/'reviewed-ui-compiled-outputs.json',artifacts)
    for name,v in files.items():
        p=b.safe(src,name);b.need(p.is_file() and b.sha(p)==v['post'],'reviewed UI source drift '+name)
        if v['pre'] is None:b.need(stat.S_IMODE(p.stat().st_mode)==0o644,'new UI source mode drift '+name)

    for name,digest,mode in b.js(proof/'actual-source-postimages.json'):
        p=b.safe(src,name);expected=files[name]['post'] if name in files else digest
        b.need((p.is_file() and b.sha(p)==expected and stat.S_IMODE(p.stat().st_mode)==mode) if expected is not None else not p.exists(),'unexpected source drift '+name)
    result={'schema':'sandium-settings-combined-ui-proof-v1','checkout':head,'parent':PARENT,'pipeline':os.environ.get('M159_PIPELINE'),'patch_sha256':PATCH_SHA,'source_hashes':files,'hashes_sha256':HASHES_SHA,'targets':targets,'logical_targets':LOGICAL_TARGETS,'reviewed_ui_compiled_outputs_sha256':b.sha(REPORT/'reviewed-ui-compiled-outputs.json'),'reviewed_ui_targets_sha256':b.sha(REPORT/'reviewed-ui-targets.json'),'original_apk_sha256':rr.APK_SHA,'original_apk_unchanged':True,'java_resource_compile_verified':True,'apk_produced':False,'signing_attempted':False,'runtime_verified':False}
    b.write(REPORT/'ui-compile-proof.json',result)
    print('SANDIUM_SETTINGS_COMBINED_UI_COMPILE_VERIFIED',flush=True)

if __name__=='__main__':
    h,r=gate()
    if sys.argv[1:]==['preflight']:
        for p in (rr.WORK,ROOT/b.SHARDS,ROOT/b.MANIFEST,ROOT/b.RECEIPT):b.need(not p.exists() and not p.is_symlink(),'fresh UI worker required')
    elif sys.argv[1:]==['compile']:run(h,r)
    else:raise ValueError('unknown UI proof mode')
