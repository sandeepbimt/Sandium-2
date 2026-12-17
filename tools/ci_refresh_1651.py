"""Copy the exact #1651 full archive, without extraction or compilation."""
import copy
import hashlib
import json
import os
import sys
import time

import ci_final_archive as final

ROOT = final.ROOT
BRANCH = 'recovery/raws-refresh-1651-copy-logged'
RECEIPT = b'{"id":"60413053dee4ae884c7d7cac9f4997fa1dc1b021b4e239163e2bc12d7f05d5b4","payload":{"apk_sha256":"7feb138bacb61dd9f77fca29c579330a2209f1ccd754c5e443962e76a76a977b","apk_verified":true,"compatibility":"raws-full-v1-b35abf73bb0a0a5998baeee4261715cbe73c8d55512c3a948cd6940590689843","kind":"legacy-bridge-v1","pipeline":1651,"plan":{"base":{"archive_bytes":31346555955,"expires_at":1797492534,"id":"e5afd51287b8e07a684675124b6d17441a20b14d9d2eeeaf22df5bf2a8307038","key":"raws-full-v1-b35abf73bb0a0a5998baeee4261715cbe73c8d55512c3a948cd6940590689843-final-base-0933d986-4f21-4289-b978-10181171a974-5280-e5afd51287b8e07a684675124b6d17441a20b14d9d2eeeaf22df5bf2a8307038","manifest_sha256":"30455bc8892d9744df4d8ee0e4de96772ff63c642d5e3220525078b62d36a06b"},"head":"e5afd51287b8e07a684675124b6d17441a20b14d9d2eeeaf22df5bf2a8307038","layers":[]},"previous_receipt":"f7e8a7ee1011cfed9961a9f8b6c2a74d9643482853026723dafdc029722c2c16","provenance":"completed follow-up workspace; not exact prior-job filesystem","scope":"raws-full-v1-b35abf73bb0a0a5998baeee4261715cbe73c8d55512c3a948cd6940590689843","source":"215a53d98ab1d3bbc83890a24930c52d5d094301","stage":1,"workflow":"0933d986-4f21-4289-b978-10181171a974"}}'

def stage():
    d = final.c.D
    final.c.gate()
    if os.environ.get('CIRCLE_BRANCH') != BRANCH:
        raise ValueError('Unexpected refresh branch')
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
        raise ValueError('Restored bytes do not identify the exact complete #1651 archive')
    final.c.f.cli.run_bounded([sys.executable, '-u', str(d.LEGACY), 'verify', '--root', str(ROOT)], 600)
    d.valid(original)
    output = copy.deepcopy(prior)
    output.update(source=os.environ['CIRCLE_SHA1'], workflow=os.environ['CIRCLE_WORKFLOW_ID'],
                  pipeline=int(os.environ['RAWS_PIPELINE_NUMBER']), previous_receipt=original['id'],
                  provenance='verified immutable byte-for-byte copy of full source #1651')
    output['plan']['base'].update(key=d.new_key('final-base-refresh', base['id']),
                                  expires_at=int(time.time())+14*86400)
    final.FINAL.mkdir(exist_ok=False)
    d.c.save(final.FINAL/'candidate.json', dict(id=final.c.bridge.digest(final.c.bridge.encode(output)), payload=output))
    (final.FINAL/'base.key').write_text(output['plan']['base']['key'])
    print('Confirmed complete original archive before native cache save', flush=True)

if __name__ == '__main__':
    stage()
