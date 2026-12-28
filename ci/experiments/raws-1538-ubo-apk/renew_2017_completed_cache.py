"""Renew the exact #2017 cache without compilation or signing; audit only."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
KIT = ROOT/'ci/experiments/raws-1538-ubo-apk'
PRODUCER = '5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
AUDIT = 'd515d01ba01f8022448f413f6306d25904bc0e1a'
AUDIT_TREE = 'ba0a3c32b55da3fcd96d67a4cf71dbb9ae493952'
AUDIT_PARENT = '02c9f08afc96d85bb4bd194ca52dd76c5fbe6eea'
AUDIT_CONFIG = '9281022ec3d8806c1e7d7ce40ec582291c1cb8b4'
AUDITOR = 'ci/experiments/raws-1538-ubo-apk/verify_2017_completed_cache.py'
AUDITOR_BLOB = '708fdf426aaec91f91a1178cbd011280d946952a'
AUDITOR_SHA = '077b8daeb0b0f61791a1e1580fe2ff07e062523db5fb1b331bbfb39d84460c20'
SOURCE_PROOF = 'ci/experiments/raws-1538-ubo-apk/cache_2017_initial_readback_proof.json'
SOURCE_PROOF_SHA = '2c7bdfc618a2c1d6bc46981bc34aa9361d771e30f2642c284336280d14eff85c'
SCRIPT = 'ci/experiments/raws-1538-ubo-apk/renew_2017_completed_cache.py'
CONFIG = 'f6798e680058c3726ee412dc4c2cbb51b7eb98b3'
BRANCH = 'experiment/sandium-2017-compiled-cache-renewal-dec28'
COPY_JOB = 'copy-verified-2017-cache'
READ_JOB = 'readback-verified-2017-cache'
SOURCE_KEY = 'raws-ubo-completed-v1-'+PRODUCER
GEN_PREFIX = 'raws-ubo-completed-gen-v1-'+PRODUCER+'-'
COPY_PROOF = ROOT/'.cache-renewal-copy-proof.json'
READ_PROOF = ROOT/'.cache-renewal-readback-proof.json'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()


def generation_key(pipeline):
    if not re.fullmatch(r'[1-9][0-9]{0,9}',pipeline) or int(pipeline)<=2020:
        raise ValueError('Invalid new cache generation pipeline number')
    return GEN_PREFIX+pipeline


def lineage():
    role=os.environ.get('CIRCLE_JOB')
    if (os.environ.get('CIRCLE_BRANCH')!=BRANCH or role not in (COPY_JOB,READ_JOB)
            or os.environ.get('CIRCLE_PROJECT_REPONAME')!='Sandium-2'):
        raise ValueError('Wrong exact renewal-only project/branch/job')
    checkout=git('rev-parse','HEAD')
    if (checkout!=os.environ.get('CIRCLE_SHA1')
            or git('rev-list','--parents','-n','1',checkout).split()!=[checkout,AUDIT]
            or git('rev-parse',AUDIT+'^{tree}')!=AUDIT_TREE
            or git('rev-list','--parents','-n','1',AUDIT).split()!=[AUDIT,AUDIT_PARENT]
            or git('rev-parse',AUDIT+':.circleci/config.yml')!=AUDIT_CONFIG
            or git('rev-parse',AUDIT+':'+AUDITOR)!=AUDITOR_BLOB
            or git('rev-parse',checkout+':'+AUDITOR)!=AUDITOR_BLOB
            or git('rev-parse',checkout+':.circleci/config.yml')!=CONFIG
            or set(git('diff','--no-renames','--name-status',AUDIT,checkout).splitlines())!={'M\t.circleci/config.yml','A\t'+SCRIPT,'A\t'+SOURCE_PROOF}):
        raise ValueError('Wrong exact audit-derived renewal-only child or unexpected source change')
    key=generation_key(os.environ['CACHE_GENERATION_PIPELINE'])
    print('CACHE_RENEWAL_LINEAGE_VERIFIED '+checkout+' '+role+' '+key,flush=True)
    return checkout,role,key


def trusted_source_proof(audit,proof_path):
    if proof_path.is_symlink() or not proof_path.is_file() or sha(proof_path)!=SOURCE_PROOF_SHA:
        raise ValueError('Exact prior independent readback proof bytes missing or changed')
    p=json.loads(proof_path.read_bytes())
    expected={'schema':'sandium-completed-cache-readback-v1','producer_checkout':PRODUCER,
              'audit_checkout':AUDIT,'audit_job':'verify-sandium-2017-completed-cache',
              'audit_workflow':'c5e01d46-0a89-482f-86f8-28dfd4d329e6',
              'cache_key':SOURCE_KEY,'fresh_worker_restore_verified':True,'no_build':True,
              'no_cache_write':True,'no_signing':True,'receipt_sha256':audit['RECEIPT_SHA'],
              'archive_sha256':audit['ARCHIVE_SHA'],'archive_bytes':audit['ARCHIVE_BYTES'],
              'apk_sha256':audit['APK_SHA'],'args_sha256':audit['ARGS_SHA']}
    if any(p.get(k)!=v for k,v in expected.items()):
        raise ValueError('Wrong prior independent readback provenance')
    if p.get('tar')!={'embedded':{
            audit['OUTPUT']+'/args.gn':{'sha256':audit['ARGS_SHA'],'bytes':842},
            audit['OUTPUT']+'/apks/ChromePublic.apk':{'sha256':audit['APK_SHA'],'bytes':338412016}},
            'members':349306,'no_extraction':True,'posix_literal_backslash_counts':{'member':1001}}:
        raise ValueError('Wrong prior exact complete archive audit')
    return p


def load_verifier():
    path=ROOT/AUDITOR
    if path.is_symlink() or not path.is_file() or sha(path)!=AUDITOR_SHA:
        raise ValueError('Exact independently validated #2020 auditor missing or changed')
    audit=runpy.run_path(str(path))
    proof=trusted_source_proof(audit,ROOT/SOURCE_PROOF)
    return audit,proof


def verify_generation(audit,prior,folder):
    archive=audit['verify_cache_files'](folder)
    actual=audit['inspect_tar'](archive)
    if actual!=prior['tar']:
        raise ValueError('Renewed archive structure/content differs from #2020 readback')
    return actual


def main():
    checkout,role,key=lineage()
    audit,prior=load_verifier()
    folder=ROOT/'.ubo-completed'
    if sys.argv[1:]==['preflight']:
        if any(path.exists() or path.is_symlink() for path in (folder,COPY_PROOF,READ_PROOF)):
            raise ValueError('Fresh renewal worker already has cache/proof before restore')
        print('CACHE_RENEWAL_FRESH_PRE_RESTORE_ABSENT '+role,flush=True)
        return
    if sys.argv[1:]!=['verify']:
        raise ValueError('Renewal verification mode only')
    start=time.monotonic()
    tar=verify_generation(audit,prior,folder)
    copy=role==COPY_JOB
    proof={'schema':'sandium-completed-cache-generation-v1',
           'producer_checkout':PRODUCER,'source_cache_key':SOURCE_KEY,
           'source_readback_proof_sha256':SOURCE_PROOF_SHA,
           'generation_key':key,'restored_key':SOURCE_KEY if copy else key,
           'renewal_checkout':checkout,'renewal_workflow':os.environ['CIRCLE_WORKFLOW_ID'],
           'pipeline_number':int(os.environ['CACHE_GENERATION_PIPELINE']),
           'job':role,'role':'copy' if copy else 'independent_readback',
           'receipt_sha256':audit['RECEIPT_SHA'],'archive_sha256':audit['ARCHIVE_SHA'],
           'archive_bytes':audit['ARCHIVE_BYTES'],'apk_sha256':audit['APK_SHA'],'args_sha256':audit['ARGS_SHA'],
           'fresh_worker_restore_verified':True,'no_build':True,'no_signing':True,
           'cache_write_permitted_in_this_job':copy,'cache_write_observed_by_script':False,
           'independent_generation_readback_verified':not copy,
           'tar':tar,'elapsed_seconds':round(time.monotonic()-start,3)}
    path=COPY_PROOF if copy else READ_PROOF
    with path.open('x') as stream:
        json.dump(proof,stream,indent=2,sort_keys=True)
        stream.write('\n')
    print('CACHE_RENEWAL_'+('SOURCE_COPY_READY' if copy else 'INDEPENDENT_READBACK_PASS')+
          ' '+key+' proof_sha256='+sha(path),flush=True)


if __name__=='__main__':
    main()
