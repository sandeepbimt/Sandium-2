"""Copy the exact pinned full archive, without extraction or compilation."""
import copy
import hashlib
import json
import os
import sys
import subprocess
import time

import ci_final_archive as final

ROOT = final.ROOT
BRANCH = 'experiment/raws-1816-font-keyboard'
RECEIPT = b'{"id":"bc400c10a82d893dbcd96093b01cac0f6111348e1e4ae1d3bafcdcadfa46bcc3","payload":{"apk_sha256":"7feb138bacb61dd9f77fca29c579330a2209f1ccd754c5e443962e76a76a977b","apk_verified":true,"compatibility":"raws-full-v1-b35abf73bb0a0a5998baeee4261715cbe73c8d55512c3a948cd6940590689843","kind":"legacy-bridge-v1","pipeline":1980,"plan":{"base":{"archive_bytes":31346555955,"expires_at":1799444150,"id":"e5afd51287b8e07a684675124b6d17441a20b14d9d2eeeaf22df5bf2a8307038","key":"raws-full-v1-b35abf73bb0a0a5998baeee4261715cbe73c8d55512c3a948cd6940590689843-final-base-refresh-857c49c4-3e39-4010-a2c0-4e76d7463f53-6031-e5afd51287b8e07a684675124b6d17441a20b14d9d2eeeaf22df5bf2a8307038","manifest_sha256":"30455bc8892d9744df4d8ee0e4de96772ff63c642d5e3220525078b62d36a06b"},"head":"e5afd51287b8e07a684675124b6d17441a20b14d9d2eeeaf22df5bf2a8307038","layers":[]},"previous_receipt":"2c1ae9e10f674a401663c875e3ecfa3e1f77dbb736d83e9ccd1c6b6f95496b30","provenance":"verified immutable byte-for-byte copy of the previously verified full source","scope":"raws-full-v1-b35abf73bb0a0a5998baeee4261715cbe73c8d55512c3a948cd6940590689843","source":"7def8562ae5ed622c61b48dc0fdbd58e6a2bbade","stage":1,"workflow":"857c49c4-3e39-4010-a2c0-4e76d7463f53"}}'

def check():
    d = final.c.D
    if (os.environ.get('CIRCLE_BRANCH') != BRANCH
            or os.environ.get('CIRCLE_PROJECT_REPONAME') != 'Sandium-2'
            or os.environ.get('RAWS_FINAL_ARCHIVE') != 'true'
            or any(k.startswith('RAWS_') and any(t in k for t in ('KEYSTORE','KEY_PASSWORD','SIGNING')) for k in os.environ)):
        raise ValueError('Wrong isolated no-signing refresh job')
    git = lambda *args: subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()
    # Exact reviewed maintenance-only child; refuse branch/lineage drift.
    head = git('rev-parse','HEAD')
    if (head != os.environ.get('CIRCLE_SHA1')
            or git('rev-list','--parents','-n','1',head).split() != [head, '5507bb185627983dfa81c55d7505cbe149061533']
            or git('rev-parse','HEAD^') != '5507bb185627983dfa81c55d7505cbe149061533'
            or git('rev-parse','HEAD^^{tree}') != '6791dc2e8501182f0d1dc376f2a5c5d13f0682d3'
            or set(git('diff','--no-renames','--name-status','HEAD^',head).splitlines()) != {
                'M\t.circleci/config.yml', 'M\ttools/ci_refresh_1651.py'}):
        raise ValueError('Wrong exact checkpoint-only checkout')
    d.gate()
    return d

def prepare():
    d = check()
    original = json.loads(RECEIPT)
    active = final.FINAL / 'receipt.json'
    if not active.is_file() or active.read_bytes() != RECEIPT:
        raise ValueError('Native restore did not provide the exact pinned receipt')
    prior = d.valid(original)
    (d.STATE/'base.key').write_text(prior['plan']['base']['key'])
    print('Exact full-source receipt validated and selected',flush=True)

def stage():
    d = check()
    original = json.loads(RECEIPT)
    prior = d.valid(original)
    print("Original receipt is valid; checking restored manifest and shard bytes", flush=True)
    base = prior['plan']['base']
    raw = (ROOT / d.MANIFEST).read_bytes()
    manifest = json.loads(raw)
    if (len(manifest['shards']) != 8 or prior['plan']['layers']
            or sum(x['size_bytes'] for x in manifest['shards']) != base['archive_bytes']
            or hashlib.sha256(raw).hexdigest() != base['manifest_sha256']
            or final.c.bridge.base_id(raw) != base['id']):
        raise ValueError('Restored bytes do not identify the exact complete pinned archive')
    final.c.f.cli.run_bounded([sys.executable, '-u', str(d.LEGACY), 'verify', '--root', str(ROOT)], 600)
    d.valid(original)
    output = copy.deepcopy(prior)
    output.update(source=os.environ['CIRCLE_SHA1'], workflow=os.environ['CIRCLE_WORKFLOW_ID'],
                  pipeline=int(os.environ['RAWS_PIPELINE_NUMBER']), previous_receipt=original['id'],
                  provenance='verified immutable byte-for-byte copy of the previously verified full source')
    output['plan']['base'].update(key=d.new_key('final-base-refresh', base['id']),
                                  expires_at=int(time.time())+14*86400)
    old = final.FINAL / "receipt.json"
    if old.read_bytes() != RECEIPT:
        raise ValueError("Old receipt drift")
    old.unlink()
    d.c.save(final.FINAL/'candidate.json', dict(id=final.c.bridge.digest(final.c.bridge.encode(output)), payload=output))
    (final.FINAL/'base.key').write_text(output['plan']['base']['key'])
    print('Confirmed complete original archive before native cache save', flush=True)

if __name__ == '__main__':
    phase = sys.argv[1]
    if phase in ("clear", "verify_publish"):
        d = check()
        remaining = 3300 - (time.time()-d.c.read(d.STATE/"job-start.json")["epoch"])
        d.operation_budget = min(1200, remaining - 120)
        if d.operation_budget < 60:
            raise ValueError("Not enough time for verified native readback")
        getattr(final, phase)()
    else:
        {"prepare":prepare,"stage":stage}[phase]()
