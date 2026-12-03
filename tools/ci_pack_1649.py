"""Admit only the verified completed #1649 stage-2 checkpoint for repacking."""
import os

import ci_final_archive as archive
import ci_full as full

PRODUCER_SOURCE = '62c74e57be368823c92fbcca3b6a01b654e9e61a'
PRODUCER_WORKFLOW = '913cd89d-c990-4a46-9155-8b44424be77e'
PRODUCER_PIPELINE_ID = '2398a254-eff2-44a6-a3f6-f399e3ee0763'
PRODUCER_PIPELINE_NUMBER = 1649
PRODUCER_JOB = 5266
PRODUCER_STAGE = 2
PRODUCER_APK = '7feb138bacb61dd9f77fca29c579330a2209f1ccd754c5e443962e76a76a977b'
PRODUCER_CACHE = (
    f'raws-final-completed-v1-{PRODUCER_PIPELINE_ID}-'
    '{{ checksum ".checkpoint-state/producer-pack.key" }}'
)


def validate(receipt):
    payload = full.D.valid(receipt)
    expected = dict(source=PRODUCER_SOURCE, workflow=PRODUCER_WORKFLOW,
                    pipeline=PRODUCER_PIPELINE_NUMBER, stage=PRODUCER_STAGE,
                    apk_verified=True, apk_sha256=PRODUCER_APK,
                    provenance='isolated one-off compile progress')
    if any(payload.get(k) != v for k, v in expected.items()):
        raise ValueError('Not the exact completed #1649 recovery checkpoint')
    layers = payload['plan']['layers']
    if not layers or not layers[-1]['key'].startswith(
            f"{payload['scope']}-delta-{PRODUCER_WORKFLOW}-{PRODUCER_JOB}-"):
        raise ValueError('Completed checkpoint does not end at #1649 job 5266')
    return receipt


def prepare():
    full.gate()
    if any(os.environ.get(k) != v for k, v in {
        'RAWS_STAGE': '1', 'RAWS_FINAL_ARCHIVE': 'true',
        'RAWS_FINAL_PACK_ONLY': 'true', 'RAWS_ALLOW_FRESH_SEED': 'false',
    }.items()) or full.D.HEAD.exists() or full.fresh():
        raise ValueError('Expected a clean restore-only archive job')
    path = archive.PROGRESS/'receipt.json'
    if not path.is_file() or path.is_symlink():
        raise ValueError('Exact completed checkpoint cache was not restored')
    receipt = validate(full.D.c.read(path))
    full.D.c.save(full.D.HEAD, receipt)
    try:
        full.D.select(precheck=True)
    finally:
        full.D.HEAD.unlink(missing_ok=True)
    full.D.c.save(full.ROOT/'artifacts/accepted-recovery-producer.json',receipt)
    print('RAWS_RECOVERY_COMPLETED_PRODUCER_VERIFIED', receipt['id'], flush=True)


if __name__ == '__main__':
    prepare()
