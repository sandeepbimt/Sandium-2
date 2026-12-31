"""Combined resource gate, actual GN bound linker/optimizer/emit-ID outputs."""
import os,subprocess,runpy,json,zipfile,hashlib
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
    emitted=value(link,'--emit-ids-out','outputs')
    proto=value(optimize,'--input-path','inputs');optimized=value(optimize,'--optimized-output-path','outputs')
    pathmap=value(optimize,'--resources-path-map-out-path','outputs')
    if value(create,'--resource-apk','inputs')!=optimized:raise ValueError('resource APK input not actual optimizer output')
    return {'rtxt':rtxt,'proto':proto,'optimized':optimized,'pathmap':pathmap,'emitted_ids':emitted},{'link':hashlib.sha256(json.dumps(link,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'optimizer':hashlib.sha256(json.dumps(optimize,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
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
def compare_linked_resources(src,out,gn,env,apk,baseline,data,report,b,allowed):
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
        # Baseline here is the exact authenticated original #2046 APK,
        # not the later #2124 wrapper APK. No baseline resource difference.
        b.need(not delta,'sealed original resource payload differs actual baseline optimizer '+repr(delta))
    with zipfile.ZipFile(apk) as a,zipfile.ZipFile(paths['optimized']) as z:
        b.need(resource_entries(a,True)==resource_entries(z,True),'final APK resource payload not exact actual resource optimizer output')
    # Convert the actual *pre-name-collapse*, R8-shrunk link products to binary
    # preserving genuine resource names. Fail closed if aapt retains collapsed
    # names or unpacking/identity ambiguous; no broad resource exemptions.
    old_named=report/'baseline-resources-named.apk';new_named=report/'candidate-resources-named.apk'
    for source,dest in ((report/'resource-baseline-proto',old_named),(paths['proto'],new_named)):
        subprocess.run([str(aapt),'convert','--output-format','binary','-o',str(dest),str(source)],check=True,timeout=180)
    # Bind actual final and baseline signed manifest bytes to the actual named
    # conversions. Both also matched the genuine optimizer output above.
    with zipfile.ZipFile(baseline) as a,zipfile.ZipFile(apk) as z,zipfile.ZipFile(old_named) as u,zipfile.ZipFile(new_named) as v:
        b.need(a.read('AndroidManifest.xml')==u.read('AndroidManifest.xml') and z.read('AndroidManifest.xml')==v.read('AndroidManifest.xml'),'actual signed manifest not exact named conversion bytes')
    verifier=runpy.run_path(str(data/'verify_resource_delta.py'))
    result=verifier['verify'](aapt,old_named,new_named,allowed,resource_only=True)
    # Actual graph-bound AAPT emitted IDs include internal generated drawables.
    # Java R.txt alone has style dot/underscore spelling and omits inner resources.
    binding=[]
    for p,link,ids in ((old_named,report/'resource-baseline-rtxt',report/'resource-baseline-emitted_ids'),(new_named,paths['rtxt'],paths['emitted_ids'])):
        dump=subprocess.check_output([str(aapt),'dump','resources',str(p)],text=True,timeout=180)
        proof=verifier['linked_symbol_proof'](dump,ids.read_text(),link.read_text())
        binding.append(proof)
    result['actual_linked_symbol_bindings']=binding
    result['actual_link_emitted_ids_sha256']=b.sha(paths['emitted_ids'])
    result['actual_optimizer_output_sha256']=b.sha(paths['optimized'])
    result['actual_optimizer_proto_sha256']=b.sha(paths['proto'])
    result['actual_link_rtxt_sha256']=b.sha(paths['rtxt'])
    result['actual_resource_pathmap_sha256']=b.sha(paths['pathmap'])
    return result
