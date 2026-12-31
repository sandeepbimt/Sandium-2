#!/usr/bin/env python3
"""Held adapter: export from an already authenticated and patched M159 worker.
Not standalone CI admission. Requires reviewed wrapper gating exact checkout,
UI compile proof/patch/restore and source re-verification around this call.
No signing, no APK action, no mutation of baseline APK.
"""
import json, hashlib, os, re, subprocess, zipfile
from pathlib import Path

def need(v,m):
    if not v:raise ValueError(m)

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def put(path,obj):
    with path.open('x') as f:json.dump(obj,f,sort_keys=True,indent=2);f.write('\n')

def export(src,out,dep,report,env,exporter,profgen_helper,baseline_sha,
           verified_source,checkout,source_inventory_sha,ui_receipt_sha):
    """exporter: exact existing export_m159_dex module (preflight hash pin).
    verified_source(): revalidates exact original inventory+UI extension modes.
    report: fresh existing artifact dir. Must be called by authenticated lane.
    """
    need(not any(k.startswith('RAWS_') and any(x in k for x in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ),'signing context forbidden')
    env={k:v for k,v in env.items() if k=='BUILDBUDDY_API_KEY' or not any(x in k.upper() for x in ('TOKEN','PASSWORD','SECRET','API_KEY','CREDENTIAL','AUTH','KEYSTORE','SIGNING'))}
    need(bool(env.get('BUILDBUDDY_API_KEY')),'missing admitted remote execution credential')
    apk=out/'apks/ChromePublic.apk'
    idsig=out/'apks/ChromePublic.apk.idsig'
    old_idsig=sha(idsig) if idsig.exists() else None
    def unchanged():
        need(sha(apk)==baseline_sha,'restored APK changed')
        need((sha(idsig) if idsig.exists() else None)==old_idsig,'restored signature sidecar changed')
    unchanged();verified_source()
    args=sha(out/'args.gn')
    graph=exporter.resolve_graph(src,out,dep)
    put(report/'dex-graph.json',graph)
    target=graph['compile_target']
    need(target.endswith('.r8dex.jar') and target in graph['jar_paths'],'not exact final R8 jar target')
    from ci_remote import configure,remote_command,run_logged,audit
    env,remote=configure(src,dep,env)
    need(remote['strict_remote'] is True and remote['address']=='remote.buildbuddy.io:443' and remote['instance']=='default' and remote['limits']=='local=8,remote=80','wrong pinned remote execution policy')
    put(report/'remote-configuration.json',remote)
    unchanged();verified_source()
    need(exporter.resolve_graph(src,out,dep)==graph,'remote setup changed exact DEX graph')
    audits=[]
    for i in (1,2):
        metrics=report/('dex-metrics-slice-'+str(i)+'.jsonl')
        log=report/('dex-compile-slice-'+str(i)+'.log')
        build=run_logged(remote_command(out,str(metrics),target,2400,m159_extended=True),log,phase='m159-ui-final-dex-slice-'+str(i),cwd=src,env=env)
        if build.returncode==124:
            summaries=re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining',log.read_text())
            need(i==1 and summaries and summaries[-1][0]=='0' and int(summaries[-1][1])>0,'cannot prove clean bounded remote interruption')
            audits.append(audit(metrics,require_fresh=False))
            unchanged();verified_source()
            need(exporter.resolve_graph(src,out,dep)==graph,'DEX graph changed during bounded interruption')
            continue
        build.check_returncode()
        audits.append(audit(metrics,require_fresh=False))
        break
    need(build.returncode==0,'bounded strict remote DEX build incomplete')
    put(report/'dex-remote-audits.json',audits)
    # Profgen tooling requires no build credential; omit it outside remote runner.
    env={k:v for k,v in env.items() if k not in ('BUILDBUDDY_API_KEY','SISO_CREDENTIAL_HELPER')}
    unchanged();verified_source()
    need(sha(out/'args.gn')==args and exporter.resolve_graph(src,out,dep)==graph,'DEX action graph or args changed')
    records={}
    jars=[exporter.safe(out,n) for n in graph['jar_paths']]
    mapping=exporter.safe(out,graph['mapping_path'])
    need(mapping.is_file() and mapping.stat().st_size<=256*1024**2,'mapping missing or too large')
    mapping_raw=mapping.read_bytes()
    need(re.search(rb'(?m)^\S+ -> \S+:$',mapping_raw),'invalid release R8 mapping')
    dest=report/'dex-code.zip'
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_STORED) as z:
        for n,raw,proof in exporter.merge_dex(jars):
            info=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED;info.external_attr=0o100644<<16
            z.writestr(info,raw);records[n]=proof
    mapdst=report/'r8-mapping.txt'
    with mapdst.open('xb') as f:f.write(mapping_raw)
    cp=src/'third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar'
    refs=json.loads(subprocess.check_output(['python3',str(profgen_helper),'list-jars','--classpath',str(cp),'--source-root',str(src)],text=True,timeout=60,env=env))
    need(refs and len(refs)==len(set(refs)) and all(n.startswith('//') for n in refs),'wrong Profgen classpath')
    receipt={'schema':'sandium-m159-ui-dex-export-v1','checkout':checkout,'chromium':exporter.CHROMIUM,
        'depot':exporter.DEPOT,'product_parent':exporter.PRODUCT,'target_kind':'unsigned_dex_only',
        'apk_produced':False,'signing_attempted':False,'original_apk_sha256':baseline_sha,'original_apk_unchanged':True,
        'ui_compile_receipt_sha256':ui_receipt_sha,'actual_source_postimages_sha256':source_inventory_sha,
        'args_sha256':args,'gn_action_graph_sha256':graph['action_graph_sha256'],'dex_target':graph['target'],
        'dex_dependency_graph_sha256':graph['dependency_graph_sha256'],'dex_graph_receipt_sha256':sha(report/'dex-graph.json'),'remote_audits_sha256':sha(report/'dex-remote-audits.json'),'remote_configuration_sha256':sha(report/'remote-configuration.json'),
        'jar_inputs':{n:sha(exporter.safe(out,n)) for n in graph['jar_paths']},'dex_archive_sha256':sha(dest),
        'dex_sha256':{n:v['sha256'] for n,v in records.items()},'dex_records':records,
        'r8_mapping_sha256':sha(mapdst),'profgen_jars_sha256':{n:sha(exporter.safe(src,n[2:])) for n in refs},
        'jdk_release_sha256':sha(src/'third_party/jdk/current/release'),
        'clang_revision':(src/'third_party/llvm-build/Release+Asserts/cr_build_revision').read_text().strip()}
    unchanged();verified_source()
    put(report/'ui-dex-export-receipt.json',receipt)
    return receipt
