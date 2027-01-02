"""Exact #2191 current SPC source replay only, from the stock source cache.
No native/compiler/sign action. Source-only restoration cannot examine old
compiled EXT object, so all exact original source hashes/modes are retained;
the actual current whole compiled checkpoint and its independent native proof
are mandatory by a separate restore gate before use.
"""
import stat,subprocess,re,runpy,hashlib,json
from pathlib import Path
PRODUCER_DRIVER_SHA='f6282a2e62ebcd9c9aef3c4f98e118590b5cd023a800ca9d306cca6bd1a99163'

def replay_retained_source_only(src,proof,driver):
    FILES=driver['FILES'];b=driver['b'];PATCH=driver['PATCH'];TRACE_DIAG=driver['TRACE_DIAG'];TRACE_DOC=driver['TRACE_DOC'];TRACE_POST=driver['TRACE_POST'];TRACE_PRE=driver['TRACE_PRE'];TRACE=driver['TRACE'];TRACE_REQUIRED=driver['TRACE_REQUIRED'];TRACE_FORBIDDEN=driver['TRACE_FORBIDDEN'];HYBRID_DIAG=driver['HYBRID_DIAG'];HYBRID=driver['HYBRID'];HYBRID_POST=driver['HYBRID_POST'];HYBRID_REQUIRED=driver['HYBRID_REQUIRED'];ENTRY_DIAG=driver['ENTRY_DIAG'];ENTRY=driver['ENTRY'];ENTRY_POST=driver['ENTRY_POST'];ENTRY_REQUIRED=driver['ENTRY_REQUIRED'];SCOPE_DIAG=driver['SCOPE_DIAG'];SCOPE=driver['SCOPE'];SCOPE_POST=driver['SCOPE_POST'];SCOPE_REQUIRED=driver['SCOPE_REQUIRED'];GENERAL_NATIVE=driver['GENERAL_NATIVE'];GENERAL_FILES=driver['GENERAL_FILES'];GENERAL=driver['GENERAL'];EXT_PROOF=driver['EXT_PROOF'];EXT_SOURCE=driver['EXT_SOURCE'];EXT_PRE=driver['EXT_PRE'];EXT_PATCH=driver['EXT_PATCH'];EXT_POST=driver['EXT_POST']
    modes={}
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==pre,'wrong reviewed SAT source preimage '+name);modes[name]=stat.S_IMODE(source.stat().st_mode)
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(PATCH)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in FILES.items():
        source=b.safe(src,name);b.need(b.sha(source)==post,'wrong exact SAT source postimage '+name)
        if stat.S_IMODE(source.stat().st_mode)!=modes[name]:source.chmod(modes[name])
        b.need(stat.S_IMODE(source.stat().st_mode)==modes[name],'wrong exact source mode '+name)
    t=b.js(TRACE_DIAG)
    trace_files=dict(FILES)
    trace_files[TRACE_DOC]=(FILES[TRACE_DOC][0],TRACE_POST)
    source=b.safe(src,TRACE_DOC)
    b.need(b.sha(source)==TRACE_PRE and stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC],'wrong exact numeric trace input')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(TRACE)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(TRACE)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==TRACE_POST,'wrong exact numeric trace output')
    if stat.S_IMODE(source.stat().st_mode)!=modes[TRACE_DOC]:source.chmod(modes[TRACE_DOC])
    raw=source.read_bytes()
    b.need(stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC] and all(x.encode() in raw for x in TRACE_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong exact numeric trace source/mode/markers')
    h=b.js(HYBRID_DIAG)
    b.need(b.sha(source)==TRACE_POST,'wrong exact hybrid source preimage')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(HYBRID)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(HYBRID)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==HYBRID_POST and stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC],'wrong hybrid source postimage/mode')
    raw=source.read_bytes();b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong hybrid markers')
    trace_files[TRACE_DOC]=(FILES[TRACE_DOC][0],HYBRID_POST)
    entry_proof=b.js(ENTRY_DIAG)
    b.need(b.sha(source)==HYBRID_POST,'wrong exact entry source preimage')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(ENTRY)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(ENTRY)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==ENTRY_POST and stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC],'wrong entry source postimage/mode')
    raw=source.read_bytes();b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong entry trace marker scope')
    scope_proof=b.js(SCOPE_DIAG)
    b.need(b.sha(source)==ENTRY_POST,'wrong scope patch preimage')
    subprocess.run(['git','apply','--check','--whitespace=nowarn',str(SCOPE)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply','--whitespace=nowarn',str(SCOPE)],cwd=src,check=True,timeout=30)
    b.need(b.sha(source)==SCOPE_POST and stat.S_IMODE(source.stat().st_mode)==modes[TRACE_DOC],'wrong scope source postimage/mode')
    raw=source.read_bytes();b.need(all(x.encode() in raw for x in TRACE_REQUIRED+HYBRID_REQUIRED+ENTRY_REQUIRED+SCOPE_REQUIRED) and all(x.encode() not in raw for x in TRACE_FORBIDDEN),'wrong scope candidate source and retained marker scope')
    trace_files[TRACE_DOC]=(FILES[TRACE_DOC][0],SCOPE_POST)
    general_proof=b.js(GENERAL_NATIVE)
    for name,(pre,post) in GENERAL_FILES.items():
        p=b.safe(src,name);b.need(b.sha(p)==pre and stat.S_IMODE(p.stat().st_mode)==0o664,'wrong exact general preimage/mode '+name)
    subprocess.run(['git','apply','--check',str(GENERAL)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(GENERAL)],cwd=src,check=True,timeout=30)
    for name,(pre,post) in GENERAL_FILES.items():
        p=b.safe(src,name);b.need(b.sha(p)==post and stat.S_IMODE(p.stat().st_mode)==0o664,'wrong exact general postimage/mode '+name)
        trace_files[name]=(FILES[name][0] if name in FILES else pre,post)
    # Independently reviewed additional native change, disjoint from SAT.
    ex=b.js(EXT_PROOF); ext=b.safe(src,EXT_SOURCE)
    ext_mode=stat.S_IMODE(ext.stat().st_mode)
    ext_rows=[x for x in b.js(proof/'actual-source-postimages.json') if x[0]==EXT_SOURCE]
    b.need(len(ext_rows)==1 and ext_rows[0][1]==EXT_PRE and ext_rows[0][2]==ext_mode and b.sha(ext)==EXT_PRE,'added feature exact source/mode/object preimage differs')
    subprocess.run(['git','apply','--check',str(EXT_PATCH)],cwd=src,check=True,timeout=30)
    subprocess.run(['git','apply',str(EXT_PATCH)],cwd=src,check=True,timeout=30)
    b.need(b.sha(ext)==EXT_POST,'added feature postimage differs')
    if stat.S_IMODE(ext.stat().st_mode)!=ext_mode: ext.chmod(ext_mode)
    b.need(stat.S_IMODE(ext.stat().st_mode)==ext_mode,'added feature mode differs')
    trace_files[EXT_SOURCE]=(EXT_PRE,EXT_POST)
    return trace_files

def replay_current_source_only(src,proof,driver):
    b=driver['b'];rr=driver['rr'];HERE=driver['HERE'];POST_MASTER_BODY=driver['POST_MASTER_BODY']
    replay_spc=driver['replay_spc'];apply_settings=driver['apply_settings'];admitted_inventory_order=driver['admitted_inventory_order'];exact_patch=driver['exact_patch']
    retained=replay_retained_source_only(src,proof,driver);inventory,rows,verify=replay_spc(src,proof,retained)
    inventory,rows,verify=apply_settings(src,inventory,rows,verify)
    verify()
    current_inventory=inventory
    prior_inventory_path=HERE/'spc-settings-signed-data/admitted-2130-source-postimages.json'
    inventory=admitted_inventory_order(current_inventory,b.js(prior_inventory_path))
    prior_ordered_inventory=inventory
    dd=HERE/'spc-settings-signed-data';changes=b.js(dd/'interim-source-hashes.json')
    before={n:(h,m) for n,h,m in inventory}
    b.need(set(changes)=={'chrome/renderer/chrome_render_frame_observer.cc','chrome/android/java/src/org/chromium/chrome/browser/settings/RawSInlineHelp.java'},'interim source scope differs')
    for n,row in changes.items():
        p=b.safe(src,n);b.need(before[n]==(row['pre_sha256'],row['mode']) and b.sha(p)==row['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==row['mode'],'wrong exact #2136 interim preimage '+n)
    for n in ('interim-renderer.patch','interim-help.patch'):exact_patch(src,dd/n)
    for n,row in changes.items():
        p=b.safe(src,n);b.need(b.sha(p)==row['post_sha256'],'wrong exact interim postimage '+n);p.chmod(row['mode'])
    inventory=[[n,changes[n]['post_sha256'] if n in changes else h,m] for n,h,m in inventory]
    rows={**rows,**{n:{**rows[n],'post_sha256':v['post_sha256']} for n,v in changes.items()}}
    prior7=b.js(dd/'prior-2137-actual-source-postimages.json')
    b.need(inventory==prior7,'exact actual prior #2137 ordered source inventory replay differs')
    prior7inventory=inventory
    repair=b.js(dd/'repair-source-hashes.json')
    name='chrome/renderer/chrome_render_frame_observer.cc'
    b.need(set(repair)=={name} and repair[name]['pre_sha256']==changes[name]['post_sha256'] and repair[name]['mode']==changes[name]['mode']==384,'wrong native-only repair admission')
    p=b.safe(src,name);b.need(b.sha(p)==repair[name]['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==repair[name]['mode'],'native-only prior #2137 source drift')
    exact_patch(src,dd/'repair-renderer.patch');b.need(b.sha(p)==repair[name]['post_sha256'],'wrong native-only postimage');p.chmod(repair[name]['mode'])
    inventory=[[n,repair[n]['post_sha256'] if n in repair else h,m] for n,h,m in inventory]
    rows={**rows,name:{**rows[name],'post_sha256':repair[name]['post_sha256']}}
    master=b.js(dd/'master-source-hashes.json')
    before={n:(h,m) for n,h,m in inventory}
    b.need(len(master)==19 and set(master)-set(rows)=={'chrome/android/java/res/values/raws_global_shield_strings.xml','chrome/android/java/src/org/chromium/chrome/browser/settings/RawSAdRuleBackupSettings.java','chrome/browser/raws/raw_element_rules.h','chrome/browser/raws/raw_user_network_rules_profile.h'},'wrong exact typed master source scope')
    for n,row in master.items():
        p=b.safe(src,n);b.need(before[n]==(row['pre_sha256'],row['mode']) and b.sha(p)==row['pre_sha256'] and stat.S_IMODE(p.stat().st_mode)==row['mode'],'exact master preimage differs '+n)
    exact_patch(src,dd/'master.patch')
    for n,row in master.items():
        p=b.safe(src,n);b.need(b.sha(p)==row['post_sha256'],'exact master postimage differs '+n);p.chmod(row['mode'])
    inventory=[[n,master[n]['post_sha256'] if n in master else h,m] for n,h,m in inventory]
    rows={**rows,**master}
    n='chrome/renderer/chrome_render_frame_observer.cc';p=b.safe(src,n);minimal=b.js(dd/'master-minimal-two-modules-hashes.json')
    b.need(set(minimal)=={n} and minimal[n]['pre_sha256']==master[n]['post_sha256']==b.sha(p) and minimal[n]['mode']==384==stat.S_IMODE(p.stat().st_mode),'initial split minimal renderer preimage mismatch')
    original=p.read_bytes();exact_patch(src,dd/'master-minimal-two-modules.patch');b.need(b.sha(p)==minimal[n]['post_sha256'],'initial split minimal renderer postimage mismatch');p.chmod(384)
    def outside_minimal(raw):
        pattern=rb'R"SANDIUMCLEANJS\(.*?\)SANDIUMCLEANJS"'
        b.need(len(re.findall(pattern,raw,re.S))==1,'wrong exact minimal cleanup raw literal')
        return re.sub(pattern,b'<JS>',raw,flags=re.S)
    b.need(outside_minimal(original)==outside_minimal(p.read_bytes()),'initial split minimal renderer changed outside isolated cleanup JS')
    inventory=[[n,minimal[n]['post_sha256'] if n in minimal else h,m] for n,h,m in inventory]
    rows={**rows,**minimal}
    frozen_inventory=b.js(dd/'admitted-master-source-postimages.json')
    b.need(inventory==frozen_inventory,'exact #2138 source inventory differs')
    if POST_MASTER_BODY:
        n='chrome/renderer/chrome_render_frame_observer.cc';p=b.safe(src,n);spec=b.js(dd/'post-master-renderer-input.json')
        b.need(spec['base_full_sha256']==minimal[n]['post_sha256']==b.sha(p)=='76df0009b07ea2dac3dc4abf93160f59eec58f761a559fa4f041f9587fcb420d' and spec['mode']==384==stat.S_IMODE(p.stat().st_mode) and spec['post_full_sha256'] is None and spec['actual_worker_computes_post_full_sha256'] is True,'wrong exact #2140 renderer full source preimage/mode')
        original=p.read_bytes();new_js=(dd/'post-master-renderer-js.js').read_bytes();b.need(b.digest(new_js)==spec['new_js_sha256'],'wrong exact admitted JS bytes')
        replace=runpy.run_path(str(dd/'replace_held_literal.py'));new=replace['transform'](original,new_js)
        p.write_bytes(new);h=b.sha(p);b.need(p.read_bytes()==new and h!=spec['base_full_sha256'] and stat.S_IMODE(p.stat().st_mode)==384,'wrong updated renderer bytes/mode')
        body={n:{'pre_sha256':spec['base_full_sha256'],'post_sha256':h,'mode':384}}
        renderer_materialization={'schema':'sandium-exact-renderer-literal-transform-v1','source':n,'pre_sha256':spec['base_full_sha256'],'post_sha256':h,'old_js_sha256':spec['old_js_sha256'],'new_js_sha256':spec['new_js_sha256'],'css_sha256':spec['css_sha256'],'only_raw_js_changed':True,'full_reverse_verified':True,'mode':384}
        inventory=[[n,body[n]['post_sha256'] if n in body else h,m] for n,h,m in inventory]
        rows={**rows,**body}
    semantic=dd/'semantic-current';native_proof=runpy.run_path(str(semantic/'admit_genuine_native.py'))['gate'](semantic)
    b.need(inventory==b.js(semantic/'prior-2150-source-postimages.json'),'exact pre-About prior #2150 source replay mismatch')
    semtmp=rr.WORK/'semantic-source-evidence'
    b.need(not semtmp.exists(),'stale semantic source proof')
    helper=runpy.run_path(str(semantic/'admit_semantic_source.py'))
    result=helper['apply'](src,semantic,semtmp)
    b.need(b.sha(semtmp/'semantic-source-admission.json')==b.sha(semantic/'semantic-source-admission.json') and b.sha(semtmp/'semantic-source-postimages.json')==b.sha(semantic/'actual-source-postimages.json'),'current exact source transform differs from independent fresh native checkpoint')
    inventory=b.js(semtmp/'semantic-source-postimages.json');header_rows=b.js(semantic/'header-roster.json')
    semantic_renderer={'pre_sha256':result['renderer_full_pre_sha256'],'post_sha256':result['renderer_full_post_sha256'],'mode':result['renderer_mode']}
    rows={**rows,**header_rows,'chrome/renderer/chrome_render_frame_observer.cc':semantic_renderer}
    generic=dd/'generic-current';gtemp=rr.WORK/'combined-source-evidence';b.need(not gtemp.exists(),'stale combined source proof')
    combined=runpy.run_path(str(generic/'apply_generic_source.py'))['apply'](src,generic,semantic,gtemp)
    inventory=b.js(gtemp/'combined-source-postimages.json')
    rows={**rows,'chrome/renderer/chrome_render_frame_observer.cc':{'pre_sha256':combined['renderer_full_pre_sha256'],'post_sha256':combined['renderer_full_post_sha256'],'mode':384}}
    def verify():
        for n,h,m in inventory:
            p=b.safe(src,n);b.need((p.is_file() and b.sha(p)==h and stat.S_IMODE(p.stat().st_mode)==m) if h is not None else not p.exists(),'interim unexpected product source drift '+n)
    verify()
    return inventory,rows
