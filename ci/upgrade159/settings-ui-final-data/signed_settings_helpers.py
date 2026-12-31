"""Read-only exact evidence checks and narrowly staged settings/ART sources.
Called only from reviewed signed test lane; original full verifier remains immutable.
"""
import os,stat,subprocess,runpy,json,copy,zipfile,hashlib,urllib.request,sys
from pathlib import Path
OLD_ART={
'chrome/android/sandium_art_profile_derivation.json':('c1474c028be2c915830e5c15b615380bc96caeeffc42852ffea180fe412a8bfd','equivalence-report.json'),
'chrome/android/sandium_art_profile_derived.txt':('70a77aba773a3125ed25a7f121c9ed5bfd3d6930e3bb3235f24920715d6fe56d','derived-profile.txt'),
'chrome/android/sandium_art_profile_derived_exact_dex.json':('378e4b26f3307b6ebc0649c55455011b7224af3c3eafa2567a3697a4b60e0458','derived-exact-dex.json')}
def stage(src,proof,data,b):
    files=b.js(data/'ui-hashes.json');rows=b.js(proof/'actual-source-postimages.json')
    roster={n:(h,m) for n,h,m in rows};b.need(len(roster)==len(rows) and len(files)==14 and sum(v['pre'] is None for v in files.values())==5,'wrong UI source roster')
    legacy={};extensions={};art_changes={}
    for n,v in files.items():
        p=b.safe(src,n)
        if v['pre'] is None:
            b.need(n not in roster and not p.exists() and not p.is_symlink(),'new UI source already exists')
        else:
            b.need(n in roster and roster[n]==(v['pre'],stat.S_IMODE(p.stat().st_mode)) and b.sha(p)==v['pre'],'wrong UI source preimage '+n)
    subprocess.run(['git','apply','--check',str(data/'ui.patch')],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(data/'ui.patch')],cwd=src,check=True,timeout=30)
    for n,v in files.items():
        p=b.safe(src,n);b.need(p.is_file() and not p.is_symlink() and b.sha(p)==v['post'],'wrong UI source postimage '+n)
        mode=0o644 if v['pre'] is None else roster[n][1]
        if stat.S_IMODE(p.stat().st_mode)!=mode:p.chmod(mode)
        if v['pre'] is None:extensions[n]=(v['post'],mode)
        else:legacy[n]=(v['pre'],v['post'])
    for n,(pre,filename) in OLD_ART.items():
        p=b.safe(src,n);b.need(roster[n]==(pre,stat.S_IMODE(p.stat().st_mode)) and b.sha(p)==pre,'wrong original ART data preimage '+n)
        raw=(data/filename).read_bytes();new=b.sha(data/filename)
        if new!=pre:
            p.write_bytes(raw);art_changes[n]=(pre,new);legacy[n]=(pre,new)
        b.need(b.sha(p)==new and stat.S_IMODE(p.stat().st_mode)==roster[n][1],'wrong new ART data/mode '+n)
    return {'legacy_changes':legacy,'extensions':extensions,'art_changes':art_changes}
def verify_extensions(src,state,b):
    b.need(len(state['extensions'])==5,'wrong exact new UI source roster')
    for n,(h,m) in state['extensions'].items():
        p=b.safe(src,n);b.need(p.is_file() and not p.is_symlink() and b.sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m,'new UI source drift '+n)
def verify_owners(src,out,gn,env,data,report,b,phase):
    mod=runpy.run_path(str(data/'ui_owner_verifier.py'))
    result=mod['inspect'](src,out,b.js(data/'ui-hashes.json'),gn,env,report/('ui-graph-'+phase))
    b.need(result==b.js(data/'ui-targets.json'),'actual UI owner graph differs from #2120')
    return result
def verify_dex_graph(src,out,dep,here,data,b):
    e=runpy.run_path(str(here/'export_m159_dex.py'))
    b.need(b.sha(here/'export_m159_dex.py')=='fcda12d06295db5a25d73df7a715a214ccbd0e443860f9575d1b20c7b1b6fb2c','wrong R8 export adapter')
    graph=e['resolve_graph'](src,out,dep)
    b.need(graph==b.js(data/'dex-graph.json'),'actual signed R8 graph differs #2125')
    return e,graph
def verify_actual_dex(src,out,dep,here,data,b):
    e,g=verify_dex_graph(src,out,dep,here,data,b);expected=b.js(data/'dex-receipt.json')
    jars=[b.safe(out,n) for n in g['jar_paths']]
    b.need({n:b.sha(b.safe(out,n)) for n in g['jar_paths']}==expected['jar_inputs'],'actual R8 jar drift')
    b.need(b.sha(b.safe(out,g['mapping_path']))==expected['r8_mapping_sha256'],'actual R8 mapping drift')
    actual={name:record for name,raw,record in e['merge_dex'](jars)}
    b.need(actual==expected['dex_records'],'actual R8 DEX differs from #2125')
def pre_about(src,out,dep,data,report,b,env,ui_state):
    from ci_remote import remote_command,run_logged,audit
    gn=dep/'gn'
    run_logged([str(gn),'gen',str(out)],report/'ui-pre-about-gn.log',phase='settings-pre-about-gn',cwd=src,env=env,check=True)
    owners=verify_owners(src,out,gn,env,data,report,b,'pre-about')
    metrics=report/'ui-pre-about-metrics.jsonl';log=report/'ui-pre-about-compile.log'
    targets=owners['compile_targets']
    command=remote_command(out,str(metrics),targets[0],1800,m159_extended=True)+targets[1:]
    run_logged(command,log,phase='settings-ui-pre-about-compile',cwd=src,env=env,check=True)
    b.write(report/'ui-pre-about-remote-audit.json',audit(metrics,require_fresh=False))
    mod=runpy.run_path(str(data/'ui_owner_verifier.py'));result=mod['output_proof'](src,out,owners)
    b.write(report/'ui-pre-about-outputs.json',result)
    b.need(b.sha(report/'ui-pre-about-outputs.json')==b.sha(data/'ui-compiled-outputs.json'),'exact #2120 UI compiler outputs not reproduced before About')
    res=mod['safe_out'](src,out,owners['outputs']['.resources.zip'])
    import shutil;shutil.copyfile(res,report/'ui-pre-about-resources.zip')
    b.need(b.sha(report/'ui-pre-about-resources.zip')==result['output_sha256']['resources.zip'],'pre-About resource archive copy drift')
    verify_extensions(src,ui_state,b)
def verify_compiler_outputs(src,out,owners,data,report,b):
    mod=runpy.run_path(str(data/'ui_owner_verifier.py'));actual=mod['output_proof'](src,out,owners);expected=b.js(data/'ui-compiled-outputs.json')
    b.write(report/'ui-final-compiler-outputs.json',actual)
    ma=dict(actual);me=dict(expected);ah=ma.pop('output_sha256');eh=me.pop('output_sha256')
    b.need(json.loads(json.dumps(ma))==me and all(ah[k]==eh[k] for k in ('javac.jar','R.txt','resources.zip.info')),'final UI class/resource symbols or non-About outputs drift')
    current=mod['safe_out'](src,out,owners['outputs']['.resources.zip'])
    first=report/'ui-pre-about-resources.zip'
    b.need(b.sha(first)==eh['resources.zip'],'wrong exact pre-About resource archive')
    with zipfile.ZipFile(first) as a,zipfile.ZipFile(current) as z:
        before=a.namelist();after=z.namelist();b.need(len(before)==len(set(before)) and len(after)==len(set(after)) and set(before)==set(after),'compiled resource roster drift')
        changed=[n for n in before if a.read(n)!=z.read(n)]
        b.need(len(changed)==1 and changed[0].endswith('xml_about_chrome_preferences.xml.flat'),'unexpected changed compiled resource payload '+repr(changed))
    b.write(report/'ui-compiler-about-delta.json',{'pre_sha256':eh['resources.zip'],'post_sha256':ah['resources.zip'],'changed_entries':changed})
def candidate_admission(original,here,data,b):
    # The exact original full admission stays on disk unchanged. The candidate
    # admission is a separate reviewed data-only copy for original full gate.
    a=copy.deepcopy(original);art=a['art'];root=here.parents[1]
    old_keys=set(art)
    for field,name in {'profile_path':'derived-profile.txt','exact_profile_input_path':'derived-exact-dex.json','derivation_path':'equivalence-report.json','equivalence_report_path':'equivalence-report.json','dex_receipt_path':'dex-receipt.json'}.items():
        file=data/name;rel=file.relative_to(root).as_posix();art[field]=rel;a['pinned_files'][rel]=b.sha(file)
    art['exact_profile_input_sha256']=b.sha(data/'derived-exact-dex.json')
    art['target_dex_receipt_sha256']=b.sha(data/'dex-receipt.json')
    art['dex_sha256']=b.js(data/'dex-receipt.json')['dex_sha256']
    b.need(set(art)==old_keys and all(a[k]==original[k] for k in original if k not in ('art','pinned_files')) and all(a['pinned_files'][k]==v for k,v in original['pinned_files'].items()),'original admission gates changed')
    dst=here/'settings-ui-final-admission.json';b.need(not dst.exists(),'stale candidate admission');b.write(dst,a)
    return a,dst
def compare_apks(src,out,gn,env,apk,url,expected,size,data,report,b):
    baseline=report.parent/'settings-wrapper-reference.apk'
    with urllib.request.urlopen(url,timeout=300) as response,baseline.open('xb') as f:
        import shutil;shutil.copyfileobj(response,f,1024*1024)
    b.need(baseline.stat().st_size==size and b.sha(baseline)==expected,'wrong exact independent #2124 APK')
    result=compare_linked_resources(src,out,gn,env,apk,baseline,data,report,b)
    # Independently preserve every non-resource non-signature entry.
    with zipfile.ZipFile(baseline) as a,zipfile.ZipFile(apk) as z:
        import re
        def signature(n):return n=='META-INF/MANIFEST.MF' or bool(re.fullmatch(r'META-INF/[^/]+\.(?:SF|RSA|DSA|EC)',n,re.I))
        def fixed(q):return {n:hashlib.sha256(q.read(n)).hexdigest() for n in q.namelist() if not n.startswith('res/') and not signature(n) and n not in {'resources.arsc','classes.dex','classes2.dex','assets/art-profile/baseline.prof'}}
        b.need(fixed(a)==fixed(z),'unrelated APK/native/asset payload changed')
    with zipfile.ZipFile(baseline) as a,zipfile.ZipFile(apk) as z:
        arows={n:hashlib.sha256(a.read(n)).hexdigest() for n in a.namelist()};zrows={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
        result['changed_entries']=sorted(n for n in (set(arows)|set(zrows)) if arows.get(n)!=zrows.get(n))
    b.write(report/'resource-delta.json',result)
    baseline.unlink()
    return result['changed_entries']
def verify_final_profile(apk,data,report,b):
    final=b.js(report/'art-profile-final-verified.json');expected=b.js(data/'profgen-final.json')
    b.need(final['profile_sha256']==expected['profile_sha256']==b.sha(data/'baseline.prof') and final['independent_regeneration_byte_equal'] is True,'final signed binary profile differs verified #2127')
    with zipfile.ZipFile(apk) as z:b.need(z.read('assets/art-profile/baseline.prof')==(data/'baseline.prof').read_bytes(),'embedded signed ART differs independent #2127')
def resource_paths(src,out,gn,env):
    # Actual linked resource action, from stock GN graph. Don't record create
    # raw arguments (they include signing credential); only exact resource edge.
    def one(label):
        raw=json.loads(subprocess.check_output([str(gn),'desc',str(out),label,'--format=json'],cwd=src,env=env,text=True,timeout=120))
        if set(raw)!={label}:raise ValueError('wrong resource owner label')
        return raw[label]
    owner='//chrome/android:chrome_public_apk__optimize_resources'
    linker='//chrome/android:chrome_public_apk__compile_resources'
    optimize=one(owner);link=one(linker);create=one('//chrome/android:chrome_public_apk__create')
    if optimize['script']!='//build/android/gyp/optimize_resources.py' or link['script']!='//build/android/gyp/compile_resources.py' or create['script']!='//build/android/gyp/apkbuilder.py':raise ValueError('wrong actual resource action owner')
    def value(row,flag,role):
        args=row['args'];pos=[i for i,v in enumerate(args) if v==flag];pref=[v.split('=',1)[1] for v in args if v.startswith(flag+'=')]
        values=[args[i+1] for i in pos]+pref
        if len(values)!=1:raise ValueError('ambiguous actual resource owner arg '+flag)
        p=(out/values[0]).resolve();logical='//out/'+out.name+'/'+p.relative_to(out.resolve()).as_posix()
        if logical not in row[role] or not p.is_file() or p.is_symlink():raise ValueError('resource file not actual graph-bound output/input')
        return p
    rtxt=value(optimize,'--r-text-in','inputs')
    if value(link,'--r-text-out','outputs')!=rtxt:raise ValueError('R.txt not actual linker output')
    proto=value(optimize,'--input-path','inputs');optimized=value(optimize,'--optimized-output-path','outputs')
    pathmap=value(optimize,'--resources-path-map-out-path','outputs')
    if value(create,'--resource-apk','inputs')!=optimized:raise ValueError('resource APK input not actual optimizer output')
    return {'rtxt':rtxt,'proto':proto,'optimized':optimized,'pathmap':pathmap},{'link':hashlib.sha256(json.dumps(link,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'optimizer':hashlib.sha256(json.dumps(optimize,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
def resource_entries(z,manifest=False):
    names=z.namelist()
    if len(names)!=len(set(names)):raise ValueError('duplicate resource archive entry')
    return {n:hashlib.sha256(z.read(n)).hexdigest() for n in names if n.startswith('res/') or n=='resources.arsc' or (manifest and n=='AndroidManifest.xml')}
def capture_resources(src,out,gn,env,apk,report,b):
    import shutil
    paths,graphs=resource_paths(src,out,gn,env)
    for n,p in paths.items():shutil.copyfile(p,report/('resource-baseline-'+n))
    with zipfile.ZipFile(apk) as a,zipfile.ZipFile(paths['optimized']) as z:
        b.need(resource_entries(a,True)==resource_entries(z,True),'restored APK resource payload not exact generated optimizer output')
    b.write(report/'resource-baseline-owners.json',{n:{'relative':p.relative_to(out).as_posix(),'sha256':b.sha(p)} for n,p in paths.items()})
    b.write(report/'resource-baseline-action-graphs.json',graphs)
def compare_linked_resources(src,out,gn,env,apk,baseline,data,report,b):
    paths,graphs=resource_paths(src,out,gn,env)
    old=b.js(report/'resource-baseline-owners.json')
    b.need(graphs==b.js(report/'resource-baseline-action-graphs.json'),'actual linked resource optimizer/compiler action graph differs')
    b.write(report/'resource-candidate-action-graphs.json',graphs)
    b.need({n:p.relative_to(out).as_posix() for n,p in paths.items()}=={n:x['relative'] for n,x in old.items()},'resource graph output path changed')
    for n,x in old.items():b.need(b.sha(report/('resource-baseline-'+n))==x['sha256'],'baseline resource evidence drift '+n)
    aapt=src/'third_party/android_sdk/public/build-tools/37.0.0/aapt2'
    old_opt=report/'resource-baseline-optimized'
    with zipfile.ZipFile(baseline) as a,zipfile.ZipFile(old_opt) as z:
        actual=resource_entries(a,True);prior=resource_entries(z,True)
        b.need(set(actual)==set(prior),'wrapper resource roster differs original restore')
        delta=[n for n in actual if actual[n]!=prior[n]]
        # Actual #2124 About resource location independently verified already.
        b.need(delta==['res/ScI.xml'],'wrapper resource payload differs original except About '+repr(delta))
    with zipfile.ZipFile(apk) as a,zipfile.ZipFile(paths['optimized']) as z:
        b.need(resource_entries(a,True)==resource_entries(z,True),'final APK resource payload not exact actual resource optimizer output')
    # Convert the actual *pre-name-collapse*, R8-shrunk link products to binary
    # preserving genuine resource names. Fail closed if aapt retains collapsed
    # names or unpacking/identity ambiguous; no broad resource exemptions.
    old_named=report/'baseline-resources-named.apk';new_named=report/'candidate-resources-named.apk'
    for source,dest in ((report/'resource-baseline-proto',old_named),(paths['proto'],new_named)):
        subprocess.run([str(aapt),'convert','--output-format','binary','-o',str(dest),str(source)],check=True,timeout=180)
    verifier=runpy.run_path(str(data/'verify_resource_delta.py'))
    owners=b.js(data/'ui-compiled-outputs.json');allowed={kind+'/'+name for kind,name in owners['reviewed_resource_symbols']}
    result=verifier['verify'](aapt,old_named,new_named,allowed,resource_only=True)
    # Verify link symbol inventory ties named resource table to actual IDs.
    def rmap(p):
        import re
        rows={}
        for line in p.read_text().splitlines():
            m=re.fullmatch(r'int (\S+) (\S+) (0x[0-9a-fA-F]{8})',line)
            if not m or m[1]=='styleable':continue
            kind,name,val=m.groups();key=kind+'/'+name
            if key in rows:raise ValueError('duplicate linked resource symbol')
            rows[key]=val.lower()
        if not rows:raise ValueError('missing actual linked resource symbol map')
        return rows
    for p,link in ((old_named,report/'resource-baseline-rtxt'),(new_named,paths['rtxt'])):
        dump=subprocess.check_output([str(aapt),'dump','resources',str(p)],text=True,timeout=180)
        _,ids=verifier['parse'](dump);lookup=rmap(link)
        b.need(all(lookup.get(name)==id for id,name in ids.items()),'linked R.txt cannot independently identify resource table')
    result['actual_optimizer_output_sha256']=b.sha(paths['optimized'])
    result['actual_optimizer_proto_sha256']=b.sha(paths['proto'])
    result['actual_link_rtxt_sha256']=b.sha(paths['rtxt'])
    result['actual_resource_pathmap_sha256']=b.sha(paths['pathmap'])
    return result
