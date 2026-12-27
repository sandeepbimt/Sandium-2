#!/usr/bin/env python3
"""Held exact signed beta diagnostic only. Run after historical stable stages.
No CRX payload rewriting, no fake signing, no user prefs/cache resets.
This is an additive final-stage migration; integration must retain the old
stable release inputs and verification gates, add final beta APK checks and
separate receipt. Android compile/device verification required.
"""
import argparse, hashlib, io, json, pathlib, re, sys, zipfile, tempfile, urllib.request
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
TAG='1.78.3b2'
VERSION='1.78.3.2'
SOURCE='debd9b36fe25d97b87baf4800177aeea39a3b678'
CRX='85cce5295b64830e34d2cdd212eb19954190f35fa118053d239b1377d8753f56'
MANIFEST='1abc665ef95541915c77a3d1fcd12b0de88bfad56bc56d3c7d04def1e109942b'
STABLE='c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590'
SIZE=4451091
FILENAME='uBlock0_1.78.3b2.chromium.crx'
DOWNLOAD='https://github.com/gorhill/uBlock/releases/download/1.78.3b2/'+FILENAME
GRAPH_SHA='4b159ac6d0c60182939b49ad41994939021d767e026e5c3ed54fe1ae1ec13a98'
GRAPH_BYTES=1823358
FRONTIER_NEW={'js/scriptlet-filtering.js':('c5097231dfc8955f6a3f6a00a0f5913273ae5707edd116d759a055d3c1d8f556',11638),'js/messaging.js':('51ae1900888529d3a9fb256c991d69690dad2704c7b44b7fc42b1dccce784077',62318)}
CHANGE=['assets/thirdparties/easylist/easylist.txt','assets/thirdparties/easylist/easyprivacy.txt','assets/thirdparties/publicsuffix.org/list/effective_tld_names.dat','assets/thirdparties/urlhaus-filter/urlhaus-filter-online.txt','assets/ublock/badware.min.txt','assets/ublock/filters.min.txt','assets/ublock/privacy.min.txt','assets/ublock/quick-fixes.min.txt','js/background.js','js/biditrie.js','js/commands.js','js/hntrie.js','js/messaging.js','js/pagestore.js','js/resources/utils.js','js/static-net-filtering.js','js/tab.js','js/traffic.js','js/ublock.js','js/vapi-contexts.js','manifest.json']
REMOVE={'assets/assets.json','lib/lz4/lz4-block-codec.wasm','lib/lz4/lz4-block-codec.wat','lib/publicsuffixlist/wasm/publicsuffixlist.wasm','lib/publicsuffixlist/wasm/publicsuffixlist.wat'}
ADD={'assets/assets.dev.json'}
PIN='extensions/browser/raws_pinned_ubo.h'
MGR='chrome/browser/resources/extensions/manager.ts'
ITEM='chrome/browser/resources/extensions/item_list.ts'
BRIDGE='chrome/browser/ui/android/extensions/extension_util_bridge.cc'
PRE={PIN:'b3a286d2e47716a0420daeafa051f37b3eb33f42533734552b49cf226ddba5cc',MGR:'75564e7cd8f6ef949783e43622e8c2d234bbbf9b86ce637bdebd2a6f5d604221',ITEM:'dfadde5a18bf3dddd1255f21dd0c2b65fa1723ce041cbbc99adcd0ac6388eaae',BRIDGE:'7532f48b7557a6b8b9ec04a39046c09d8938d1f4d3a4f4d45e54f30101b2bf27'}
POST={'chrome/browser/resources/extensions/item_list.ts': 'c50065b939abb69ea121e9720245c42fb5d1f8ad023ceebaf659097ccf19f291', 'chrome/browser/resources/extensions/manager.ts': 'f42e7956655c79bfcef3ea001111e9ff6f9b3e3629de890ec6bb04506c6ecaca', 'chrome/browser/ui/android/extensions/extension_util_bridge.cc': '0a99d0a1e67255357933f2eb6d22291d2c3ef415936b0b63a610b04ca97107ee', 'extensions/browser/raws_pinned_ubo.h': 'c6dc4c59971c7bdd42204cd1f39a277add7d52070787c51731e297727e42cc2a'}
ASSET='chrome/browser/resources/sandium_ublock/ublock_origin.crx'
NOTICE='chrome/browser/resources/sandium_ublock/NOTICE-uBlock-Origin.txt'
LICENSE='chrome/browser/resources/sandium_ublock/LICENSE-uBlock-Origin.txt'
NOTICE_PRE='0ad7d999b0443d963c783d2df54aa428fdf217336b5d325ad296d17d017fe843'
LICENSE_SHA='e73d33841f942fa73aa5a63d4a6399cc39a29564db1dbca0915485842fcb236d'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,why):
    if not ok:raise ValueError(why)
def one(s,a,b):
    need(s.count(a)==1,'exact anchor '+repr(a[:100]));return s.replace(a,b,1)
def load(file):
    s=spec_from_file_location(file.stem,file);m=module_from_spec(s);s.loader.exec_module(m);return m
def verify_packages(kit,stable,beta):
    sys.path.insert(0,str(kit/'sandium_bundle'))
    from check_bundle import verify, verify_signature
    verify(stable)  # unchanged current publisher pin plus publisher RSA proof
    frontier=load(kit/'next_no_pause'/'stage_ubo_critical_two_parent.py')
    stable_bytes=stable.read_bytes();frontier.verify_crx_bytes(stable_bytes)
    need(sha(stable_bytes)==STABLE,'wrong stable historical CRX')
    data=beta.read_bytes()
    need(beta.is_file() and not beta.is_symlink() and len(data)==SIZE and sha(data)==CRX,'wrong beta package')
    beta_zip=verify_signature(data)  # same exact existing publisher key, not a new verifier/allowlist
    with zipfile.ZipFile(stable) as a,zipfile.ZipFile(io.BytesIO(beta_zip)) as b:
        an,bn=set(a.namelist()),set(b.namelist())
        need(len(b.namelist())==len(bn)==787,'beta archive shape')
        need(an-bn==REMOVE and bn-an==ADD,'wrong member delta')
        need(sorted(n for n in an&bn if a.read(n)!=b.read(n))==CHANGE,'unexpected archive member diff')
        ma,mb=a.read('manifest.json'),b.read('manifest.json');mo=json.loads(ma);mn=json.loads(mb)
        need(sha(mb)==MANIFEST and mn['version']==VERSION and mn['version_name']==TAG,'beta manifest')
        # Exact differences only; permissions, MV2, background, host grants,
        # injected scripts, minimum browser, CSP and incognito mode unchanged.
        expected=dict(mo)
        expected['browser_action']=dict(mo['browser_action'],default_title='uBlock Origin dev build')
        expected.update(name='uBlock Origin development build',short_name='uBlock₀ dev build',
                        version=VERSION,version_name=TAG,
                        update_url='https://cdn.jsdelivr.net/gh/gorhill/uBlock@master/dist/chromium/update-dev.xml')
        need(expected==mn,'beta manifest scope changed')
        need(sha(b.read('LICENSE.txt'))==LICENSE_SHA,'beta licence drift')
        need(json.loads(a.read('assets/assets.json'))==json.loads(b.read('assets/assets.dev.json').replace(b'assets.dev.json',b'assets.json')),'unexpected registry semantic delta')
        for p in ('background.html','js/start.js','js/scriptlet-begin.template.js','js/scriptlet.template.js','js/scriptlet-end.template.js','lib/publicsuffixlist/publicsuffixlist.js'):
            need(a.read(p)==b.read(p),'preload entry drift '+p)
        rows=[];total=0
        for p in frontier.GRAPH:
            raw=b.read(p);rows.append(f'{p}\t{sha(raw)}\t{len(raw)}\n');total+=len(raw)
        need(total==GRAPH_BYTES and sha(''.join(rows).encode())==GRAPH_SHA,'beta graph file pin')
        for p,(digest,n) in FRONTIER_NEW.items():
            raw=b.read(p);need(sha(raw)==digest and len(raw)==n,'beta frontier pin '+p)
        need(b'compiledMagic: 73,' in b.read('js/background.js') and b'compiledMagic: 72,' in a.read('js/background.js'),'unexpected compiled-cache lineage')
        return ma.decode(),mb.decode()
def fetch_beta(kit,stable,beta):
    need(beta.name==FILENAME and beta.parent.is_dir() and not beta.parent.is_symlink()
         and not beta.is_symlink(), 'unexpected beta staging path')
    req=urllib.request.Request('https://api.github.com/repos/gorhill/uBlock/releases/tags/'+TAG,
                               headers={'Accept':'application/vnd.github+json','User-Agent':'Sandium-reviewed-beta-build'})
    with urllib.request.urlopen(req,timeout=30) as response:
        release=json.load(response)
    need(release.get('tag_name')==TAG and release.get('prerelease') is True and release.get('draft') is False,
         'not the exact reviewed published prerelease')
    assets=[a for a in release['assets'] if a.get('name')==FILENAME]
    need(len(assets)==1 and assets[0]['browser_download_url']==DOWNLOAD and assets[0]['size']==SIZE
         and assets[0].get('digest')=='sha256:'+CRX,'publisher beta release metadata drift')
    if not beta.exists():
        name=None
        try:
            req=urllib.request.Request(DOWNLOAD,headers={'User-Agent':'Sandium-reviewed-beta-build'})
            with urllib.request.urlopen(req,timeout=60) as response:
                with tempfile.NamedTemporaryFile(dir=beta.parent,delete=False) as tmp:
                    name=Path(tmp.name);remaining=SIZE
                    while remaining:
                        chunk=response.read(min(remaining,65536))
                        need(bool(chunk),'incomplete exact beta transfer')
                        tmp.write(chunk);remaining-=len(chunk)
                    need(not response.read(1),'beta exceeds reviewed size')
            verify_packages(kit,stable,name)
            name.rename(beta)
        finally:
            if name is not None:name.unlink(missing_ok=True)
    verify_packages(kit,stable,beta)
    return beta.resolve()

def verify_apk(kit,apk):
    sys.path.insert(0,str(kit/'sandium_bundle'))
    from check_bundle import verify_signature
    with zipfile.ZipFile(apk) as z:
        need(z.namelist().count('AndroidManifest.xml')==1,'Not an unambiguous APK')
        name='assets/sandium/ublock_origin.crx'
        need(z.namelist().count(name)==1,'APK beta asset not unique')
        info=z.getinfo(name);raw=z.read(info)
        need(info.compress_type==zipfile.ZIP_STORED and len(raw)==SIZE and sha(raw)==CRX,
             'APK beta bytes differ from reviewed publisher package')
        archive=verify_signature(raw)
        with zipfile.ZipFile(io.BytesIO(archive)) as ext:
            need(sha(ext.read('manifest.json'))==MANIFEST,'APK embedded beta manifest differs')
        licence='assets/sandium/LICENSE-uBlock-Origin.txt'
        notice_name='assets/sandium/NOTICE-uBlock-Origin.txt'
        need(z.namelist().count(licence)==z.namelist().count(notice_name)==1,
             'APK notice entries not unique')
        need(sha(z.read(licence))==LICENSE_SHA and z.read(notice_name)==notice(
            (kit/'sandium_bundle/payload/NOTICE-uBlock-Origin.txt').read_bytes()),'APK exact beta notice or licence differs')
    return True

def edits(ma,mb):
    return {
      PIN:[('kVersion[] = "1.78.2";','kVersion[] = "1.78.3.2";'),
           ('kCrxSize = 4450487;','kCrxSize = 4451091;'),(STABLE,CRX),
           ('releases/download/1.78.2/', 'releases/download/1.78.3b2/'),
           ('uBlock0_1.78.2.chromium.crx','uBlock0_1.78.3b2.chromium.crx'),
           ('version == "1.78.0") &&','version == "1.78.0" || version == "1.78.2") &&'),
           ('return version == "1.78.0" &&','return (version == "1.78.0" || version == "1.78.2") &&')],
      MGR:[("item => item.id === id && item.version === '1.78.2');","item => item.id === id && item.version === '1.78.3.2');"),
           ("['1.75.0', '1.77.2', '1.77.4', '1.78.0'].includes(","['1.75.0', '1.77.2', '1.77.4', '1.78.0', '1.78.2'].includes(")],
      ITEM:[("const RAWS_PREVIOUS_UBLOCK_VERSIONS = ['1.75.0', '1.78.0'];","const RAWS_PREVIOUS_UBLOCK_VERSIONS = ['1.75.0', '1.78.0', '1.78.2'];")],
      BRIDGE:[('R"rawsubo(\n'+ma+'\n)rawsubo"','R"rawsubo(\n'+mb+'\n)rawsubo"')],
    }
def transform(rel,raw,ma,mb):
    need(sha(raw)==PRE[rel],'wrong exact prior native generated source '+rel)
    s=raw.decode();out=s
    for a,b in edits(ma,mb)[rel]:out=one(out,a,b)
    reverse=out
    for a,b in reversed(edits(ma,mb)[rel]):reverse=one(reverse,b,a)
    need(reverse==s,'non-reversible beta source '+rel)
    return out.encode()
def undo(rel,raw,ma,mb):
    previous=raw.decode()
    for a,b in reversed(edits(ma,mb)[rel]):previous=one(previous,b,a)
    need(sha(previous.encode())==PRE[rel] and transform(rel,previous.encode(),ma,mb)==raw,'bad final beta source '+rel)
    return previous.encode()
def notice(raw):
    need(sha(raw)==NOTICE_PRE,'wrong exact licence notice')
    return raw.decode().replace('1.78.2','1.78.3b2').replace('6e0acf8de00de87d8982f14ae58a4fdcab258b19',SOURCE).replace(STABLE,CRX).encode()
def owned(root,rel):
    p=root/rel
    need(p.is_file() and not p.is_symlink() and p.resolve().relative_to(root)==Path(rel),'unsafe source path '+rel)
    return p
def stage(kit,root,stable,beta,action):
    ma,mb=verify_packages(kit,stable,beta)
    root=root.resolve(strict=True)
    records={};updates={}
    for rel,h in PRE.items():
        p=owned(root,rel);raw=p.read_bytes()
        if action=='verify':before=undo(rel,raw,ma,mb);after=raw
        else:before=raw;after=transform(rel,raw,ma,mb)
        records[rel]={'pre':sha(before),'post':sha(after)}
        updates[p]=after
        need(sha(after)==POST[rel], 'exact beta source output drift '+rel)
    asset=owned(root,ASSET);notep=owned(root,NOTICE);license=owned(root,LICENSE)
    need(sha(license.read_bytes())==LICENSE_SHA,'license drift after generation')
    new_notice=notice((kit/'sandium_bundle/payload/NOTICE-uBlock-Origin.txt').read_bytes())
    if action=='verify':
        need(sha(asset.read_bytes())==CRX and notep.read_bytes()==new_notice,'final signed beta asset or notice mismatch')
    else:
        need(sha(asset.read_bytes())==STABLE and sha(notep.read_bytes())==NOTICE_PRE,'wrong original generated stable asset')
        updates[asset]=beta.read_bytes();updates[notep]=new_notice
        if action=='apply':
            # All inputs checked before writes; fail closed on all verification.
            for path,data in updates.items():path.write_bytes(data)
            return stage(kit,root,stable,beta,'verify')
    return {'experimental_signed_beta_only':True,'runtime_verified':False,'publisher_version':VERSION,'version_name':TAG,
            'crx_sha256':CRX,'source_commit':SOURCE,'manifest_sha256':MANIFEST,'graph_bytes':GRAPH_BYTES,
            'graph_sha256':GRAPH_SHA,'frontier_bytes':73956,'native_sources':records,'notice_sha256':sha(new_notice),
            'previous_package_preserved_until_explicit_approved_update':True,'development_update_channel_present':True}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--kit',type=Path,required=True);p.add_argument('--stable-crx',type=Path,required=True);p.add_argument('--beta-crx',type=Path,required=True)
    p.add_argument('--src',type=Path);p.add_argument('--action',choices=['check','apply','verify'],default='check')
    p.add_argument('--fetch-beta',action='store_true')
    p.add_argument('--verify-apk',type=Path)
    a=p.parse_args()
    if a.fetch_beta:
        need(a.src is None and a.verify_apk is None,'fetch only')
        print(fetch_beta(a.kit,a.stable_crx,a.beta_crx))
    elif a.verify_apk:
        need(a.src is None,'APK verification only')
        verify_packages(a.kit,a.stable_crx,a.beta_crx)
        verify_apk(a.kit,a.verify_apk);print('SANDIUM_APK_EXACT_SIGNED_UBO_BETA_VERIFIED='+TAG)
    elif a.src is None:
        verify_packages(a.kit,a.stable_crx,a.beta_crx);print('PASS unchanged publisher CRX3 signature, exact manifest/permissions, asset delta and beta module graph')
    else:print(json.dumps(stage(a.kit,a.src,a.stable_crx,a.beta_crx,a.action),sort_keys=True))
