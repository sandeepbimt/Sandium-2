"""Hosted tiny nonsecret canary, never Chromium/native/R8/APK or signer."""
import os,re,sys,subprocess
from pathlib import Path
import checkpoint_model as m

ROOT=Path.cwd(); WORK=ROOT/'canary-workspace'; REPORT=ROOT/'canary-report'; DATA=WORK/'producer'/'outputs'; PROD=WORK/'producer'/'producer-receipt.json'; VALID=WORK/'validator'/'validation.json'; VREC=WORK/'validator'/'validator-receipt.json'
BRANCH='experiment/sandium-spc-checkpoint-first-canary-jan1'
PARENT='8cbf35ffd97fff3db56761aefa25a8e34594efb8'
MODES={'producer':'checkpoint-producer','negative':'expected-java-rejection','readback':'readback-after-failure','validate':'checkpoint-validator','package':'mock-package-validated','missing':'mock-package-filtered-validator','blocked':'mock-package-must-not-run','filtered':'filtered-validator-must-not-run'}

def env_id(name,pattern):
    value=os.environ[name];m.require(re.fullmatch(pattern,value) is not None,'invalid '+name);return value

def context(mode):
    checkout=env_id('CIRCLE_SHA1',r'[0-9a-f]{40}');workflow=env_id('CIRCLE_WORKFLOW_ID',r'[0-9a-f-]{36}');job=env_id('CIRCLE_WORKFLOW_JOB_ID',r'[0-9a-f-]{36}');number=env_id('CIRCLE_BUILD_NUM',r'[0-9]+')
    m.require(os.environ['CIRCLE_BRANCH']==BRANCH and os.environ['CIRCLE_JOB']==MODES[mode],'wrong canary branch/job')
    actual=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip();parent=subprocess.check_output(['git','rev-parse','HEAD^'],text=True).strip()
    m.require(actual==checkout and parent==PARENT,'wrong exact held canary lineage')
    return {'checkout':checkout,'workflow':workflow,'job_uuid':job,'job_number':int(number),'job_name':MODES[mode]}

def produce(c):
    m.require(not WORK.exists(),'stale workspace before compilation');DATA.parent.mkdir(parents=True)
    ledger=[];identity=c['workflow']+'/'+c['job_uuid'];pin=m.compile_and_capture(DATA,ledger,c['checkout'],identity)
    m.require(ledger==['compile'],'dummy producer exact single compilation')
    receipt={'schema':'dummy-hosted-producer-v1',**c,'manifest_sha256':pin,'compile_invocations':1,'compiled_only_dummy_outputs':True}
    m.put(PROD,receipt);m.put(REPORT/'producer-receipt.json',receipt);m.put(REPORT/'manifest.json',m.get(DATA/'manifest.json'))
    # Actual nonsecret dummy files as registered artifacts as well as workspace.
    import shutil
    shutil.copytree(DATA,REPORT/'actual-dummy-outputs')

def verified(c):
    m.require(PROD.is_file() and not PROD.is_symlink(),'producer receipt missing')
    p=m.get(PROD);m.require(p['schema']=='dummy-hosted-producer-v1' and p['checkout']==c['checkout'] and p['workflow']==c['workflow'] and re.fullmatch(r'[0-9a-f-]{36}',p['job_uuid']) and p['job_uuid']!=c['job_uuid'] and p['job_number']!=c['job_number'] and p['job_name']=='checkpoint-producer' and p['compile_invocations']==1 and p['compiled_only_dummy_outputs'] is True,'actual producer identity')
    identity=p['workflow']+'/'+p['job_uuid'];pin=p['manifest_sha256'];manifest=m.verify_checkpoint(DATA,pin,c['checkout'],identity)
    # Independent deterministic expected byte oracle, not trusting self-hashed payload alone.
    expected={n:('dummy-compiler-v1:'+c['checkout']+':'+n+'\n').encode() for n in m.ROSTER}
    m.require(manifest['files']=={n:{'sha256':m.digest(b),'size':len(b)} for n,b in expected.items()},'actual dummy outputs differ from independent deterministic oracle')
    return p,identity,pin,manifest,m.java_identity(manifest)

def result(c,mode,pin,extra):
    m.put(REPORT/(mode+'-receipt.json'),{'schema':'dummy-hosted-checkpoint-canary-v1',**c,'mode':mode,'manifest_sha256':pin,'compiled_in_this_job':False,**extra})

def reject_missing(c,mode):
    p,identity,pin,manifest,correct=verified(c)
    m.require(not VALID.exists() and not VREC.exists(),'unexpected validator receipt in non-admitted path')
    output=REPORT/'mock-package.json'
    try:m.package(DATA,pin,correct,VALID,None,output,c['checkout'],identity)
    except ValueError as e:m.require(str(e)=='missing/stale validation receipt','unexpected rejection '+str(e))
    else:raise ValueError('missing receipt authorized mock package')
    m.require(not output.exists(),'invalid mock package materialized')
    result(c,mode,pin,{'producer_uuid':p['job_uuid'],'all_eight_output_bytes_verified':True,'validator_receipt_absent':True,'mock_package_rejected':True,'mock_package_produced':False})

def main(mode):
    c=context(mode);REPORT.mkdir(exist_ok=False)
    if mode=='producer':produce(c);return
    if mode in ('blocked','filtered'):raise ValueError('job must never run due to dependency/filter')
    if mode in ('missing','readback'):reject_missing(c,mode);return
    p,identity,pin,manifest,correct=verified(c)
    if mode=='negative':
        m.require(not VALID.exists() and not VREC.exists(),'unexpected validator layer')
        try:m.validate(DATA,pin,'0'*64,VALID,c['checkout'],identity)
        except ValueError as e:m.require(str(e)=='expected Java identity mismatch','unexpected failing cause '+str(e))
        else:raise ValueError('deliberately wrong expected identity accepted')
        m.require(not VALID.exists(),'failure emitted validation receipt');result(c,mode,pin,{'producer_uuid':p['job_uuid'],'actual_java_sha256':correct,'expected_java_sha256':'0'*64,'sole_expected_java_identity_rejected':True,'mock_package_produced':False});sys.exit(42)
    if mode=='validate':
        m.require(not VALID.exists() and not VREC.exists(),'stale validator layer')
        vsha=m.validate(DATA,pin,correct,VALID,c['checkout'],identity)
        r={'schema':'dummy-hosted-validator-v1',**c,'producer_uuid':p['job_uuid'],'manifest_sha256':pin,'validation_sha256':vsha,'all_eight_output_bytes_verified':True}
        m.put(VREC,r);m.put(REPORT/'validator-receipt.json',r);m.put(REPORT/'validation.json',m.get(VALID));return
    m.require(mode=='package' and VALID.is_file() and VREC.is_file() and not VALID.is_symlink() and not VREC.is_symlink(),'missing validation layer')
    r=m.get(VREC);m.require(r['schema']=='dummy-hosted-validator-v1' and r['checkout']==c['checkout'] and r['workflow']==c['workflow'] and r['manifest_sha256']==pin and r['producer_uuid']==p['job_uuid'] and r['job_uuid'] not in (c['job_uuid'],p['job_uuid']) and r['job_name']=='checkpoint-validator' and r['all_eight_output_bytes_verified'] is True,'validator provenance')
    output=REPORT/'mock-package.json';m.package(DATA,pin,correct,VALID,r['validation_sha256'],output,c['checkout'],identity)
    result(c,mode,pin,{'producer_uuid':p['job_uuid'],'validator_uuid':r['job_uuid'],'validation_sha256':r['validation_sha256'],'all_eight_output_bytes_verified':True,'mock_package_sha256':m.sha(output),'mock_package_produced':True,'producer_compile_invocations':1})

if __name__=='__main__':
    m.require(len(sys.argv)==2 and sys.argv[1] in MODES,'unknown diagnostic mode');main(sys.argv[1])
