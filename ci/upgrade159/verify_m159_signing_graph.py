#!/usr/bin/env python3
"""Admit only unchanged stock Chromium test-signing action; never print key args."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
KEY_BLOB='67eb0aa34c5af88603ee1e2dedf4bfee3e33be2c'
KEY='build/android/chromium-debug.keystore'
LABEL='//chrome/android:chrome_public_apk__create'
SOURCE_LABEL='//build/android/gyp/apkbuilder.py'
PACKAGE='io.github.sandeepbimt.raws'
VERSION='159.0.8154.113'
VERSION_CODE='815411302'

def need(v,m):
    if not v:raise ValueError(m)
def graph(payload,src,out):
    need(set(payload)=={LABEL},'unexpected exact signed APK action label')
    row=payload[LABEL]
    need(row.get('script')==SOURCE_LABEL,'wrong stock APK signing script')
    args=row.get('args');need(isinstance(args,list) and all(isinstance(x,str) for x in args),'wrong stock APK signing arguments')
    def one(flag):
        hits=[i for i,v in enumerate(args) if v==flag]
        need(len(hits)==1 and hits[0]+1<len(args) and args[hits[0]+1] and not args[hits[0]+1].startswith('--'),'missing/ambiguous stock APK signing input: '+flag)
        return args[hits[0]+1]
    path=one('--key-path');need((out/path).resolve()==(src/KEY).resolve(),'non-stock APK signing path')
    need(one('--key-name')=='chromiumdebugkey','non-stock APK signing alias')
    one('--key-passwd')  # Never record, echo, or copy the secret argument.
    output='//out/'+out.name+'/apks/ChromePublic.apk'
    need({output,output+'.idsig'}<=set(row.get('outputs',[])),'signed APK action output missing')
    inputs=row.get('inputs',[]);need('//'+KEY in inputs,'stock signing artifact not declared in action inputs')
    return {'create_label':LABEL,'stock_signing_input_blob':KEY_BLOB,'stock_apk_signing_action':True,'apk_output':output,'idsig_output':output+'.idsig','key_arguments_redacted':True}
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--gn',required=True,type=Path);p.add_argument('--report',required=True,type=Path);a=p.parse_args()
    src=a.source.resolve();out=a.out.resolve();key=src/KEY
    need(key.is_file() and key.resolve()==key,'stock signing input missing or symlink')
    # Git hash only, never read or print the private-key material itself.
    gitblob=subprocess.check_output(['git','-C',str(src),'hash-object','--',KEY],text=True,timeout=60).strip()
    need(gitblob==KEY_BLOB,'stock signing artifact identity changed')
    payload=json.loads(subprocess.check_output([str(a.gn),'desc',str(out),LABEL,'--format=json'],cwd=src,timeout=120,text=True))
    proof=graph(payload,src,out)
    setting=subprocess.check_output([str(a.gn),'args',str(out),'--list=android_keystore_path','--short'],cwd=src,text=True,timeout=120)
    need(re.search(r'(?m)^android_keystore_path\s*=\s*"//build/android/chromium-debug\.keystore"\s*$',setting),'wrong resolved stock GN signing path')
    proof.update(package=PACKAGE,expected_version=VERSION,expected_version_code=VERSION_CODE)
    a.report.write_text(json.dumps(proof,sort_keys=True,indent=2)+'\n');print('M159_STOCK_SIGNED_APK_GRAPH_VERIFIED',flush=True)
if __name__=='__main__':main()
