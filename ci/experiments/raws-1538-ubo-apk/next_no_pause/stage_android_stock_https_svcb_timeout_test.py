#!/usr/bin/env python3
"""Held C81 stock optional HTTPS/SVCB grace A/B only. Remove Android from the one extended testing trial; no feature disable, other platform, security mode, HTTP3 or transport policy changes. Optional late real ECH/H3/upgrade can differ; do not promote without controlled parity."""
import argparse,copy,hashlib,json,os,tempfile
from pathlib import Path
TARGET='testing/variations/fieldtrial_testing_config.json'
PRE='dccb44b9625d613eb5c921005246023533f70a6c9b7a0c47ba45ea4783da74c6'
POST='378efa6b89393f089a4b029c95f4c5726d9ab93e2ecdbe048da546a6c4e94704'
OLD=b'"DnsHttpsSvcbTimeout": [\n        {\n            "platforms": [\n                "android",\n                "chromeos",'
NEW=b'"DnsHttpsSvcbTimeout": [\n        {\n            "platforms": [\n                "chromeos",'
GUARDS={'net/base/features.cc': '215f0c619f1d0f6a0ee7b05c8e20745adac465111052587b5b5a1ceca47e3dce', 'net/dns/host_resolver_dns_task.cc': 'e675c6a7da3e6b256c5552071cf83f5ace308b43aa363a12d11eed479d42f6b2', 'net/dns/dns_task_results_manager.cc': 'e8078016f6f5c2ad7cc2f58a7ae9efa9407c8be5f68e0c84d7663fa2ff986403', 'net/dns/host_resolver_manager_job.cc': '0c1cb9efe71f5874f42f8c7899bb1578c29d387edb274b82b225a5801d832de1', 'net/http/http_network_transaction.cc': 'f0f9bb5013359c22ab7e844ef1c2c10e89d6d92256dfed61621dcd9d89fc33a9', 'net/http/http_stream_pool_attempt_manager.cc': 'fcb2dd2c0b2d8cce350af969129fc7c3aac4f20b5d4ffe103a20c3b4a8d0333b', 'components/variations/field_trial_config/BUILD.gn': 'd773515d272c1200d8de24adceeb6cac22bc247fd03fc8e16a12371390a16974', 'net/base/ech_mode.h': 'd7ff65459c4050622ebe69e4c2d35d6ca8e854e1a90f480dc8323e49447733b0'}

STUDY='DnsHttpsSvcbTimeout'
PARAMS={f'UseDnsHttpsSvcb{secure}ExtraTime{kind}':value for secure in ('Insecure','Secure') for kind,value in [('Max','500ms'),('Min','300ms'),('Percent','50')]}
EXPECTED=[{'platforms':['android','chromeos','ios','linux','mac','windows'],'experiments':[{'name':'Enabled','params':PARAMS,'enable_features':['UseDnsHttpsSvcb']}]}]
STOCK_DEFAULTS={'min_ms':5,'max_ms':50,'extra_percent':20}
EXTENDED_DEFAULTS={'min_ms':300,'max_ms':500,'extra_percent':50}
def sha(x):return hashlib.sha256(x).hexdigest()
def safe(root,rel):
    root=Path(root).resolve(strict=True);p=root/rel
    if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root) or any(x.is_symlink() for x in p.parents if x!=root and x.is_relative_to(root)):
        raise ValueError('unsafe source path '+rel)
    return p
def semantic(before,after):
    a=json.loads(before);z=json.loads(after)
    if a.get(STUDY)!=EXPECTED:raise ValueError('wrong original extended study')
    expected=copy.deepcopy(a);expected[STUDY][0]['platforms'].remove('android')
    if z!=expected:raise ValueError('other study/platform/experiment changed')
    if any('android' in k['platforms'] or 'android_webview' in k['platforms'] for k in z[STUDY]):raise ValueError('Android supplemental trial still included')
    # No second study may set this same feature or its parameters on Android.
    if any('UseDnsHttpsSvcb' in json.dumps(x) for k,v in z.items() if k!=STUDY for x in v):raise ValueError('alternate HTTPS/SVCB feature study found')
def rewrite(raw):
    if sha(raw)!=PRE or raw.count(OLD)!=1 or raw.count(NEW)!=0:raise ValueError('wrong exact C81 variation preimage')
    out=raw.replace(OLD,NEW,1)
    if sha(out)!=POST or out.count(NEW)!=1 or out.replace(NEW,OLD,1)!=raw:raise ValueError('wrong postimage/inverse')
    semantic(raw,out);return out
def undo(raw):
    if sha(raw)!=POST or raw.count(NEW)!=1 or raw.count(OLD)!=0:raise ValueError('wrong exact stock-Android variation postimage')
    old=raw.replace(NEW,OLD,1)
    if sha(old)!=PRE or rewrite(old)!=raw:raise ValueError('prior C81 study reconstruction failed')
    return old
def guards(root):
    for rel,d in GUARDS.items():
        actual=sha(safe(root,rel).read_bytes())
        if actual!=d:raise ValueError('exact transport/feature/generation guard drift '+rel+' expected='+d+' observed='+actual)
    features=safe(root,'net/base/features.cc').read_bytes()
    if features.count(b'BASE_FEATURE(kUseDnsHttpsSvcb, base::FEATURE_ENABLED_BY_DEFAULT);')!=1:raise ValueError('HTTPS/SVCB feature enabled guard failed')
    for mode in ('Insecure','Secure'):
        for field,tail in [('Max',b'base::Milliseconds(50)};'),('Min',b'base::Milliseconds(5)};'),('Percent',b'20};')]:
            k=('"UseDnsHttpsSvcb'+mode+'ExtraTime'+field+'",').encode()
            if features.count(k)!=1 or tail not in features.split(k,1)[1][:60]:raise ValueError('native stock grace guard failed')
def stage(root,check=False,verify=False):
    guards(root); p=safe(root,TARGET);raw=p.read_bytes()
    if verify:undo(raw);print('SANDIUM_STOCK_HTTPS_SVCB_TEST_SOURCE_VERIFIED',PRE,POST,flush=True);return
    out=rewrite(raw)
    if not check:
        with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.stock-https-test-',delete=False) as f:
            tmp=Path(f.name);f.write(out)
        try:
            os.chmod(tmp,p.stat().st_mode & 0o777)
            if p.read_bytes()!=raw:raise ValueError('source changed during staging')
            tmp.replace(p)
            if undo(p.read_bytes())!=raw:raise ValueError('written inverse mismatch')
        finally:tmp.unlink(missing_ok=True)
    print('SANDIUM_STOCK_HTTPS_SVCB_TEST_SOURCE_CHECK' if check else 'SANDIUM_STOCK_HTTPS_SVCB_TEST_STAGED',PRE,POST,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);g=p.add_mutually_exclusive_group();g.add_argument('--check',action='store_true');g.add_argument('--verify',action='store_true');a=p.parse_args();stage(a.root,a.check,a.verify)
