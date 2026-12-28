#!/usr/bin/env python3
"""Assemble exact complete M159 overlay from full source plan and pinned reviewed resolutions."""
from __future__ import annotations
import base64,hashlib,json,os,stat,subprocess,sys,zipfile
from pathlib import Path
PARTIAL_PLAN='32f01d8f050605f3ae0397720e552b995a54e5c44d759b0b8d025cc8196a49d9'
PARTIAL_ZIP='179b248385d5e4d44c9e5f8852a0d0aef4460d416992564c6065d9e646cdadb1'
STABILITY_SHA='9c609fadc4e339d696cad9188c9f9954cb23969df452ce98c56463133afee086'
NATIVE_SHA='dd3c549f24720f092acacbd61e6cfdafcea96907d89926df334d55f84d13d350'
JAVA_RECEIPT='0a788f9f2d26f25d8aa3262d14bfd4f0626529849e156a0264808b3746b54aa6'
JAVA_SCRIPT='9596e0de070309cf155c9d0721332039c78ca5492a5d080fedff63e61f1bcc96'
UNDO_SCRIPT='5c84f5a7a47f4002c2258c4001755a7c252270cf10c3be202fd5b0cd0f622a11'
UNDO_PATH='chrome/browser/tab_ui/android/java/src/org/chromium/chrome/browser/tab_ui/undo_tab_close_snackbar/UndoBarController.java'
UNDO_OLD='chrome/android/java/src/org/chromium/chrome/browser/undo_tab_close_snackbar/UndoBarController.java'
UNDO_UP='94eef794d076100a8801224e4310e80a2fa61e34d36eac7267529a93089dd72a'
UNDO_POST='1af595d07d06d21b3c8e6447b47c02eb013478a541aa4bae422032ebd60a2844'
UNDO_GIT='240876180fad213c810ddbb920d49ed710b8445d'
SEVEN_REVIEW_SHA='851df9772bda47b6fc5c26d21f4948de931c7d05092d0c080dac600f99ae0ca0'
COMPANIONS={'cc/input/browser_controls_offset_manager.h','cc/input/browser_controls_offset_manager_client.h','cc/trees/layer_tree_host_impl.h'}
COMPANION_OWNER='cc/input/browser_controls_offset_manager.cc'
SEVEN={'cc/base/features.cc','cc/input/browser_controls_offset_manager.cc','cc/mojo_embedder/async_layer_tree_frame_sink.cc','cc/paint/color_filter.cc','cc/paint/color_filter.h','cc/scheduler/scheduler.cc','testing/variations/fieldtrial_testing_config.json'}

def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read_blob(z,h,folder):
    if h is None:return None
    b=z.read(folder+'/'+h);need(sha(b)==h,'wrong exact review blob '+h);return b

def replay(v,row,z):
    need(row['classification']=='conflict' and all(v[k]==row[k] for k in ('old_sha256','feature_sha256','upstream_sha256')),'review data vs actual source mismatch '+v['path'])
    d=row['review_blobs']['conflict_markup'];need(v['conflict_markup_sha256']==d and d is not None,'wrong actual conflict markup')
    s=read_blob(z,d,'conflict-blobs').decode();repl=v['replacements']
    if all('start_char' in t for t in repl):
        last=len(s)
        for t in sorted(repl,key=lambda t:t['start_char'],reverse=True):
            a,b=t['start_char'],t['end_char'];need(0<=a<=b<=last and s[a:b]==t['before'],'wrong exact conflict offset');s=s[:a]+t['after']+s[b:];last=a
    else:
        for t in repl:
            need(s.count(t['before'])==1,'wrong exact unique substitution');s=s.replace(t['before'],t['after'],1)
    b=s.encode();need(sha(b)==v['resolved_sha256'] and all(x not in s for x in ('<<<<<<< M159 upstream','||||||| M158 preimage','>>>>>>> Sandium M158 feature')),'reviewed resolved source mismatch')
    return b,v['rationale']

def pack(src,full_dir,partial_zip,inputs,output):
    need(file_sha(partial_zip)==PARTIAL_ZIP,'wrong exact earlier merge review archive')
    full_path=full_dir/'merge-plan.json';p=json.loads(full_path.read_bytes());need(p['schema']=='sandium-m159-feature-merge-plan-v2' and p['review_only_incomplete_source'] is False and not p['unresolved_export_paths'] and len(p['base_recipe_coverage'])==2032 and not p['base_paths_requiring_review'],'full merge is not complete')
    rows={v['path']:v for v in p['files']};need(len(rows)==len(p['files']) and len(rows)==2513,'wrong complete file count')
    with zipfile.ZipFile(partial_zip) as z:
        raw=z.read('merge-plan.json');need(sha(raw)==PARTIAL_PLAN,'wrong earlier review JSON');q=json.loads(raw);old={v['path']:v for v in q['files']}
        need(len(old)==2506 and set(rows)-set(old)==SEVEN and all(rows[k]==v for k,v in old.items()),'full export differs from exact reviewed 2506 rows')
        conflicts={};data={}
        def add(path,b,mode,evidence):
            need(path in p['conflicts'] and path not in conflicts and evidence,'unreviewed/duplicate resolution '+path)
            h=sha(b) if b is not None else None
            if b is not None:data[h]=b
            conflicts[path]={'decision':'resolved','evidence':evidence,'merged_sha256':h,'merged_mode':mode}
        for name,h in [('stability-resolutions.json',STABILITY_SHA),('native-resolutions.json',NATIVE_SHA)]:
            f=inputs/name;need(file_sha(f)==h,'review manifest digest mismatch '+name);a=json.loads(f.read_bytes());need(a['plan_sha256']==PARTIAL_PLAN and a['review_sha256']==PARTIAL_ZIP,'review provenance mismatch')
            for v in a['files']:
                path=v['path'];row=rows[path];b,e=replay(v,row,z);add(path,b,row['merged_mode'],e)
        java=inputs/'java';need(file_sha(java/'resolve_java.py')==JAVA_SCRIPT and file_sha(java/'port_undo.py')==UNDO_SCRIPT,'wrong exact Java review program')
        # The reviewed scripts consume only the immutable earlier plan and owned stock file.
        need(not (java/'resolved').exists(),'Java replay requires empty owned folder')
        (java/'merge-plan.json').write_bytes(raw);os.link(partial_zip,java/'merge-review.zip')
        subprocess.run([sys.executable,str(java/'resolve_java.py')],check=True,timeout=60)
        subprocess.run([sys.executable,str(java/'port_undo.py')],check=True,timeout=60)
        f=java/'java-resolution-receipt.json';need(file_sha(f)==JAVA_RECEIPT,'wrong exact reviewed Java replay receipt');jr=json.loads(f.read_bytes());need(len(jr)==30,'wrong Java review count')
        for v in jr:
            path=v['path']
            if path==UNDO_PATH:continue
            row=rows[path];need(all(v[k]==row[k] for k in ('old_sha256','feature_sha256','upstream_sha256')) and v.get('conflict_markup_sha256')==row['review_blobs']['conflict_markup'],'Java review vs exact source mismatch '+path)
            b=(java/'resolved'/path).read_bytes() if v['resolved_sha256'] is not None else None;need((sha(b) if b is not None else None)==v['resolved_sha256'],'Java reviewed postimage mismatch')
            add(path,b,v['merged_mode'],'Exact Java source replay, receipt SHA '+JAVA_RECEIPT+('; old owner deleted and feature relocated' if path==UNDO_OLD else ''))
        # Independently reviewed seven added paths: match actual restored M159 source,
        # three-way planner and exact reviewed pre/post hashes. No automatic fallback.
        x=inputs/'added-seven-resolutions.json';need(file_sha(x)==SEVEN_REVIEW_SHA,'wrong seven-path review manifest')
        seven=json.loads(x.read_bytes());need(seven['reviewed_manifest_sha256']=='80dbe313a97367533e838cb5eb7e80550da01f7fa391b1116cc380875617ab7e' and seven['schema']=='sandium-m159-added-seven-resolution-v1' and seven['overlay_sha256']==p['overlay_sha256'] and seven['target']==p['target'] and not seven['compile_attempted'] and not seven['runtime_verified'],'wrong seven-path review provenance')
        sevenrows={v['path']:v for v in seven['files']};need(len(sevenrows)==len(seven['files']) and set(sevenrows)==SEVEN,'seven-path coverage error')
        for path,v in sevenrows.items():
            row=rows[path];need(v['old_sha256']==row['old_sha256'] and v['new_sha256']==row['feature_sha256'] and v['upstream_sha256']==row['upstream_sha256'],'seven-path review bytes changed '+path)
            oldfile=src/path;need(oldfile.is_file() and not oldfile.is_symlink() and file_sha(oldfile)==v['upstream_sha256'],'wrong actual seven-path upstream file '+path)
            gitrow=subprocess.check_output(['git','-C',str(src),'ls-tree','HEAD','--',path],text=True,timeout=60).strip()
            need(gitrow.split('\t',1)[0]=='100644 blob '+v['upstream_git_blob'],'wrong actual seven-path upstream Git blob '+path)
            if v['status']=='clean':
                need(row['classification']!='conflict' and row['merged_sha256']==v['resolved_sha256'] and row['merged_sha256']==v['merge_markup_sha256'],'seven-path clean result changed '+path)
            elif v['status']=='resolved':
                need(row['classification']=='conflict' and row['review_blobs']['conflict_markup']==v['merge_markup_sha256'],'seven-path conflict markup mismatch '+path)
                text=(full_dir/'conflict-blobs'/v['merge_markup_sha256']).read_text()
                repl=v['replacements']
                for t in repl:
                    need(text.count(t['before'])==1,'seven-path nonunique exact conflict resolution '+path)
                    text=text.replace(t['before'],t['after'],1)
                b=text.encode();need(sha(b)==v['resolved_sha256'] and all(m not in text for m in ('<<<<<<< M159 upstream','||||||| M158 preimage','>>>>>>> Sandium M158 feature')),'seven-path reviewed result mismatch '+path)
                add(path,b,row['merged_mode'],v['rationale'])
            else:raise ValueError('unresolved seven-path review '+path)
        need(set(conflicts)==set(p['conflicts']),'unresolved additional conflicts: '+str(sorted(set(p['conflicts'])-set(conflicts))))
        # Port-only owner replaces a file removed upstream. Verify actual stock source and
        # exact Git blob/mode, preserve materialized mode, account separately from export.
        oldfile=src/UNDO_PATH;need(oldfile.is_file() and not oldfile.is_symlink() and file_sha(oldfile)==UNDO_UP,'moved UndoBar stock mismatch')
        actual_git=subprocess.check_output(['git','-C',str(src),'ls-tree','HEAD','--',UNDO_PATH],text=True,timeout=60).strip();need(actual_git.split('\t',1)[0]=='100644 blob '+UNDO_GIT,'moved UndoBar stock Git mode/blob mismatch')
        b=(java/'resolved'/UNDO_PATH).read_bytes();need(sha(b)==UNDO_POST and UNDO_PATH not in rows,'moved UndoBar final source mismatch');mode=stat.S_IMODE(oldfile.stat().st_mode);need(mode in (0o644,0o664),'unexpected moved owner materialized mode');data[UNDO_POST]=b
        extra={'path':UNDO_PATH,'classification':'port_only_compatibility','old_sha256':None,'feature_sha256':None,'upstream_sha256':UNDO_UP,'upstream_mode':mode,'merged_mode':mode,'merged_sha256':UNDO_POST,'supersedes_export_path':UNDO_OLD,'evidence':'reviewed M159 tab_ui owner relocation, exact stock Git blob '+UNDO_GIT+'; no GN cycle; source queue preference fixture PASS'}
        port_reviews={UNDO_PATH:{'supersedes':UNDO_OLD,'upstream_git_blob':UNDO_GIT,'upstream_sha256':UNDO_UP,'merged_sha256':UNDO_POST,'decision':'reviewed_owner_relocation'}}
        p['files'].append(extra)
        # M159 removed the legacy frame-interval client seam and refactored precise
        # browser-control scrolling. Only reviewed companion owner changes are allowed.
        companions={v['path']:v for v in seven['additional_owner_files']};need(len(companions)==len(seven['additional_owner_files']) and set(companions)==COMPANIONS,'wrong companion path coverage')
        for path,v in companions.items():
            need(path not in rows and v['supports_export_path']==COMPANION_OWNER and v['rationale'],'unreviewed companion owner '+path)
            oldfile=src/path;need(oldfile.is_file() and not oldfile.is_symlink(),'missing companion owner '+path)
            old=oldfile.read_bytes();mode=stat.S_IMODE(oldfile.stat().st_mode)
            need(mode in (0o644,0o664) and sha(old)==v['upstream_sha256'],'wrong companion stock source '+path)
            gitrow=subprocess.check_output(['git','-C',str(src),'ls-tree','HEAD','--',path],text=True,timeout=60).strip();need(gitrow.split('\t',1)[0]=='100644 blob '+v['upstream_git_blob'],'wrong companion source Git blob '+path)
            text=old.decode()
            for t in v['replacements']:
                need(text.count(t['before'])==1,'nonunique reviewed companion change '+path);text=text.replace(t['before'],t['after'],1)
            b=text.encode();h=sha(b);need(h==v['resolved_sha256'],'wrong companion postimage '+path)
            data[h]=b;p['files'].append({'path':path,'classification':'port_only_compatibility','old_sha256':None,'feature_sha256':None,'upstream_sha256':v['upstream_sha256'],'upstream_mode':mode,'merged_mode':mode,'merged_sha256':h,'supports_export_path':COMPANION_OWNER,'evidence':v['rationale']})
            port_reviews[path]={'supports_export_path':COMPANION_OWNER,'upstream_git_blob':v['upstream_git_blob'],'upstream_sha256':v['upstream_sha256'],'merged_sha256':h,'decision':'reviewed_api_companion'}
        p['files'].sort(key=lambda r:r['path']);p['counts']['port_only_compatibility']=len(port_reviews);p['port_only_paths']=sorted(port_reviews);p['original_export_file_count']=2513;p['original_complete_merge_plan_sha256']=sha(full_path.read_bytes())
        plan_bytes=(json.dumps(p,sort_keys=True,indent=2)+'\n').encode();r={'schema':'sandium-m159-reviewed-resolutions-v1','merge_plan_sha256':sha(plan_bytes),'feature_export_sha256':p['overlay_sha256'],'conflicts':conflicts,'base_reviews':{},'port_only_reviews':port_reviews};res_bytes=(json.dumps(r,sort_keys=True,indent=2)+'\n').encode()
        for row in p['files']:
            h=conflicts[row['path']]['merged_sha256'] if row['classification']=='conflict' else row['merged_sha256']
            if h is None or h in data:continue
            f=full_dir/'merged-blobs'/h;need(f.is_file() and file_sha(f)==h,'missing clean merged source blob');data[h]=f.read_bytes()
        output.parent.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as out:
            out.writestr('merge-plan.json',plan_bytes);out.writestr('resolutions.json',res_bytes)
            for h,b in sorted(data.items()):out.writestr('blobs/'+h,b)
        receipt={'schema':'sandium-m159-reviewed-overlay-package-v1','feature_export_sha256':p['overlay_sha256'],'merge_plan_sha256':sha(plan_bytes),'resolution_sha256':sha(res_bytes),'original_complete_merge_plan_sha256':p['original_complete_merge_plan_sha256'],'overlay_sha256':file_sha(output),'overlay_bytes':output.stat().st_size,'source_paths':len(p['files']),'original_source_paths':2513,'conflicts_resolved':len(conflicts),'base_path_count':2032,'port_only_paths':sorted(port_reviews),'compile_attempted':False,'apk_produced':False}
        (output.parent/'reviewed-overlay-receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');print('M159_REVIEWED_OVERLAY_PACKAGED '+json.dumps(receipt,sort_keys=True),flush=True)
        return receipt
