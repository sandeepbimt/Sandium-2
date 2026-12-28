"""Verify only exact restored #2017 completed cache bytes, not compile/sign."""
import hashlib
import json
import os
import posixpath
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import time

PARENT = '5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
PARENT_TREE = '4edc77b42f8e1768ab7993f40a3e1cd06d8b354b'
AUDIT_PARENT = '02c9f08afc96d85bb4bd194ca52dd76c5fbe6eea'
AUDIT_PARENT_TREE = 'b5fbd40707dbb08021625c05f214794f349cd43f'
AUDIT_PARENT_SCRIPT = '95683a0906c5da9b2bfe9aaf71e775b58a9919b7'
PARENT_BUILD = 'fab12051fb9b05388323c2f0fd3593b863d25609'
PARENT_CONFIG = '1d5c8eb4df298265f7bc85a16d7b476773135c71'
CONFIG = '9281022ec3d8806c1e7d7ce40ec582291c1cb8b4'
BRANCH = 'experiment/sandium-2017-cache-restore-audit-dec28'
JOB = 'verify-sandium-2017-completed-cache'
SCRIPT = 'ci/experiments/raws-1538-ubo-apk/verify_2017_completed_cache.py'
KEY = 'raws-ubo-completed-v1-'+PARENT
RECEIPT_SHA = 'cf3414451e5ddf6523a68abc52bbd52f758f41bf802e58762576d5181640fa09'
ARCHIVE_SHA = '170d96b46aedfc91d77083088523905383a5d1bf30e81ed06f333d6686cd90ec'
ARCHIVE_BYTES = 6454810029
APK_SHA = 'dee67b07490187f7943a35f32f0d5d212f302675466de042b486bb2d32681b23'
ARGS_SHA = 'a65c61d31f74261227820155f090998d36b2364ffb2a9822547281ed4038a31d'
OUTPUT = 'RawSAfterbirdM158'
ROOT = Path(__file__).resolve().parents[3]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()


def lineage():
    if (os.environ.get('CIRCLE_BRANCH'),os.environ.get('CIRCLE_JOB'),os.environ.get('CIRCLE_PROJECT_REPONAME'))!=(BRANCH,JOB,'Sandium-2'):
        raise ValueError('Wrong exact audit-only project/branch/job')
    checkout=git('rev-parse','HEAD')
    if (checkout!=os.environ.get('CIRCLE_SHA1')
            or git('rev-list','--parents','-n','1',checkout).split()!=[checkout,AUDIT_PARENT]
            or git('rev-parse',AUDIT_PARENT+'^{tree}')!=AUDIT_PARENT_TREE
            or git('rev-parse',AUDIT_PARENT+':'+SCRIPT)!=AUDIT_PARENT_SCRIPT
            or git('rev-parse',AUDIT_PARENT+':.circleci/config.yml')!=CONFIG
            or git('rev-list','--parents','-n','1',AUDIT_PARENT).split()!=[AUDIT_PARENT,PARENT]
            or set(git('diff','--no-renames','--name-status',AUDIT_PARENT,checkout).splitlines())!={'M\t'+SCRIPT}
            or git('rev-parse',PARENT+'^{tree}')!=PARENT_TREE
            or git('rev-parse',PARENT+':ci/experiments/raws-1538-ubo-apk/build.py')!=PARENT_BUILD
            or git('rev-parse',PARENT+':.circleci/config.yml')!=PARENT_CONFIG
            or git('rev-parse',checkout+':.circleci/config.yml')!=CONFIG
            or set(git('diff','--no-renames','--name-status',PARENT,AUDIT_PARENT).splitlines())!={'M\t.circleci/config.yml','A\t'+SCRIPT}):
        raise ValueError('Wrong exact #2017 audit-only child or unexpected source change')
    print('AUDIT_LINEAGE_VERIFIED '+checkout,flush=True)
    return checkout


def verify_cache_files(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('Exact cache directory absent or symlink')
    if set(p.name for p in folder.iterdir())!={'receipt.json','output.tar.zst'}:
        raise ValueError('Unexpected or missing cache members')
    receipt=folder/'receipt.json'
    archive=folder/'output.tar.zst'
    if any(p.is_symlink() or not p.is_file() for p in (receipt,archive)):
        raise ValueError('Wrong cache receipt/archive file type')
    if sha(receipt)!=RECEIPT_SHA:
        raise ValueError('Exact cache receipt SHA mismatch')
    data=json.loads(receipt.read_bytes())
    expected={'schema':1,'status':'compiled_apk','checkout':PARENT,
              'output':OUTPUT,'target':'chrome_public_apk','bytes':ARCHIVE_BYTES,
              'sha256':ARCHIVE_SHA,'apk_sha256':APK_SHA,'args_sha256':ARGS_SHA,'checkout_links':[]}
    if any(data.get(k)!=v for k,v in expected.items()):
        raise ValueError('Wrong exact completed receipt identity')
    if archive.stat().st_size!=ARCHIVE_BYTES or sha(archive)!=ARCHIVE_SHA:
        raise ValueError('Exact completed cache archive bytes/SHA mismatch')
    print('CACHE_EXACT_ARCHIVE_SHA_VERIFIED '+ARCHIVE_SHA,flush=True)
    return archive


def path_diagnostic(name,kind,ordinal,reason):
    # Names are producer-generated build paths but still do not emit them.
    # Surrogateescape round-trip preserves original POSIX filesystem bytes.
    digest=hashlib.sha256(name.encode('utf-8','surrogateescape')).hexdigest()
    return ('kind='+kind+' ordinal='+str(ordinal)+' reason='+reason+
            ' path_sha256='+digest+' path_length='+str(len(name))+
            ' literal_backslashes='+str(name.count('\\')))


def safe_member_path(name,kind='member',ordinal=0,backslash_counts=None):
    if not name or name.startswith('/') or '\x00' in name:
        raise ValueError('Unsafe archive member path: '+path_diagnostic(name,kind,ordinal,'empty_absolute_or_nul'))
    if os.name!='posix' or os.sep!='/':
        raise ValueError('Archive path verification requires POSIX filesystem semantics')
    path=PurePosixPath(name)
    if '..' in path.parts or not path.parts or path.parts[0]!=OUTPUT:
        raise ValueError('Archive member outside exact output tree: '+path_diagnostic(name,kind,ordinal,'traversal_or_wrong_root'))
    # GNU tar producer and exact restore both run on Linux: backslash is a
    # literal filename byte, not a path separator. Do not rewrite it.
    if '\\' in name and backslash_counts is not None:
        backslash_counts[kind]=backslash_counts.get(kind,0)+1
        if backslash_counts[kind]==1:
            print('CACHE_POSIX_LITERAL_BACKSLASH '+path_diagnostic(name,kind,ordinal,'literal_posix_filename'),flush=True)
    return path.as_posix()


def inspect_tar(archive):
    # Never extract any member. Validate traversal, metadata, multiplicity,
    # and stream the two exact receipt-bound content files in the same pass.
    wanted={OUTPUT+'/args.gn':ARGS_SHA, OUTPUT+'/apks/ChromePublic.apk':APK_SHA}
    seen=set();found={};count=0;backslash_counts={}
    with subprocess.Popen(['zstd','-dc','--',str(archive)],stdout=subprocess.PIPE) as z:
        try:
            with tarfile.open(fileobj=z.stdout,mode='r|') as tf:
                for member in tf:
                    name=safe_member_path(member.name,'member',count+1,backslash_counts)
                    if name in seen:
                        raise ValueError('Duplicate archive member')
                    seen.add(name);count+=1
                    if count>2000000:
                        raise ValueError('Unexpected archive member count')
                    if name==OUTPUT and not member.isdir():
                        raise ValueError('Output root is not a directory')
                    if not (member.isfile() or member.isdir() or member.issym() or member.islnk()):
                        raise ValueError('Unsupported archive member type')
                    if member.issym():
                        target=member.linkname
                        if not target or target.startswith('/') or '\x00' in target:
                            raise ValueError('Unsafe symlink target: '+path_diagnostic(target,'symlink',count,'empty_absolute_or_nul'))
                        # POSIX lexical normalization is only for validating
                        # relative target confinement; never extract this tar.
                        safe_member_path(posixpath.normpath(posixpath.join(posixpath.dirname(name),target)),
                                         'symlink',count,backslash_counts)
                    if member.islnk():
                        safe_member_path(member.linkname,'hardlink',count,backslash_counts)
                    if name in wanted:
                        if not member.isfile() or member.size<=0:
                            raise ValueError('Missing regular required archive member '+name)
                        stream=tf.extractfile(member)
                        if stream is None:
                            raise ValueError('Required archive member unreadable')
                        with stream:
                            digest=hashlib.file_digest(stream,'sha256').hexdigest()
                        if digest!=wanted[name]:
                            raise ValueError('Embedded cache content SHA mismatch '+name)
                        found[name]={'sha256':digest,'bytes':member.size}
                    if count%50000==0:
                        print('CACHE_TAR_MEMBERS_SCANNED '+str(count),flush=True)
            while z.stdout.read(1024*1024):
                pass
        except BaseException:
            z.kill();z.wait();raise
        if z.wait()!=0:
            raise ValueError('Cache archive decompression failed')
    if OUTPUT not in seen or set(found)!=set(wanted):
        raise ValueError('Required archive root/content missing')
    return {'members':count,'embedded':found,'no_extraction':True,'posix_literal_backslash_counts':backslash_counts}


def main():
    checkout=lineage()
    if sys.argv[1:] == ['lineage']:
        for path in (ROOT/'.ubo-completed',ROOT/'.cache-audit-2017-proof.json'):
            if path.exists() or path.is_symlink():
                raise ValueError('Fresh worker unexpectedly has cache/proof before restore')
        print('AUDIT_FRESH_WORKER_PRE_RESTORE_ABSENT',flush=True)
        return
    if sys.argv[1:] != ['verify']:
        raise ValueError('Audit mode only')
    start=time.monotonic()
    folder=ROOT/'.ubo-completed'
    archive=verify_cache_files(folder)
    tar=inspect_tar(archive)
    proof={'schema':'sandium-completed-cache-readback-v1','producer_checkout':PARENT,
           'audit_checkout':checkout,'audit_workflow':os.environ['CIRCLE_WORKFLOW_ID'],
           'audit_job':JOB,'cache_key':KEY,'receipt_sha256':RECEIPT_SHA,
           'archive_sha256':ARCHIVE_SHA,'archive_bytes':ARCHIVE_BYTES,
           'apk_sha256':APK_SHA,'args_sha256':ARGS_SHA,
           'fresh_worker_restore_verified':True,'no_build':True,'no_signing':True,
           'no_cache_write':True,'tar':tar,'elapsed_seconds':round(time.monotonic()-start,3)}
    path=ROOT/'.cache-audit-2017-proof.json'
    with path.open('x') as f:
        json.dump(proof,f,indent=2,sort_keys=True)
        f.write('\n')
    print('SANDIUM_2017_COMPLETED_CACHE_READBACK_PASS '+sha(path),flush=True)


if __name__=='__main__':
    main()
