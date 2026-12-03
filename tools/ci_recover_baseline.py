"""Checkpoint cold pinned source; publish only verified immutable recovery outputs."""
import json
import os
import sys
import time

import ci_compile as build
import ci_final_archive as final
import ci_full as full
from ci_recovery_scope import recovery
from raw import verify


PRODUCER_SOURCE = '896e613bf922946b15396e13ea238572a54e63ee'
PRODUCER_WORKFLOW = 'e98c2721-c745-41e8-8ab1-e9bba9f2d959'
PRODUCER_PIPELINE_ID = '32d217eb-d425-4b89-8864-143509ed2ea7'
PRODUCER_PIPELINE_NUMBER = 1648
PRODUCER_STAGE = 5
PRODUCER_JOB = 5259
PRODUCER_CACHE = (
    f'raws-final-completed-v1-{PRODUCER_PIPELINE_ID}-'
    '{{ checksum ".checkpoint-state/producer-pack.key" }}'
)


def validate_producer(receipt):
    payload = full.D.valid(receipt)
    expected = dict(source=PRODUCER_SOURCE, workflow=PRODUCER_WORKFLOW,
                    pipeline=PRODUCER_PIPELINE_NUMBER, stage=PRODUCER_STAGE,
                    apk_verified=False, apk_sha256=None,
                    provenance='isolated one-off compile progress')
    if any(payload.get(k) != v for k, v in expected.items()):
        raise ValueError('Wrong recovery producer or non-partial checkpoint')
    plan = payload['plan']
    if not plan['layers'] or not plan['layers'][-1]['key'].startswith(
            f"{payload['scope']}-delta-{PRODUCER_WORKFLOW}-{PRODUCER_JOB}-"):
        raise ValueError('Checkpoint does not end at the reviewed recovery job')
    return receipt


def admit_producer():
    if (os.environ.get('RAWS_STAGE') != '1'
            or os.environ.get('RAWS_ALLOW_FRESH_SEED') != 'false'
            or full.D.HEAD.exists() or full.fresh()):
        raise ValueError('Exact continuation must start in a clean restore-only job')
    receipt = validate_producer(full.D.c.read(final.PROGRESS/'receipt.json'))
    full.D.c.save(full.D.HEAD, receipt)
    evidence = full.ROOT/'artifacts'
    full.D.c.save(evidence/'accepted-recovery-producer.json', receipt)
    print('RAWS_RECOVERY_VERIFIED_PRODUCER', receipt['id'], flush=True)


def prepare_source_graph():
    if not full.fresh():
        raise ValueError('Only the cold recovery source job prepares the seed graph')
    data, env = build.verified_source_env(verify)
    root, artifacts = build.W, full.ROOT/'artifacts'
    build.install_host_and_hooks(1, env, artifacts)
    env = build.bootstrap_depot(root/'depot_tools', data['depot_tools']['revision'],
                                env, artifacts, 1)
    src = root/'src'
    out = src/'out/RawSandium'
    out.mkdir(parents=True, exist_ok=True)
    env, _ = build.configure(src, root/'depot_tools', env)
    (out/'args.gn').write_bytes((full.ROOT/'ci/args.gn').read_bytes())
    build.run_logged(['timeout','--kill-after=30s','5m',str(root/'depot_tools/gn'),
                      'gen','out/RawSandium','--fail-on-unused-args'],
                     artifacts/'gn-1.log',phase='recovery-seed-gn',cwd=src,env=env,check=True)
    build.verify_official(src, root/'depot_tools', out, env, artifacts, 1)
    build.verify_graph_outputs(src, root/'depot_tools', out, env, artifacts, 1)
    require_seed_graph(out)


def require_seed_graph(out):
    for name in ('args.gn','build.ninja'):
        path = out/name
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError('Recovery seed graph missing: '+name)


def capture_source():
    if not full.fresh() or not (full.ROOT/'work/source/source-ready.json').is_file():
        raise ValueError('Expected cold verified RawS source')
    root = full.ROOT/'work/source'
    require_seed_graph(root/'src/out/RawSandium')
    meta = root/'.sandium'
    meta.mkdir(exist_ok=True)
    (meta/'checkpoint-manifest.txt').write_text(
        'PRODUCT=RawS\nCOMPATIBILITY='+full.D.c.COMPAT+'\n')
    build.run_logged(
        ['timeout','--kill-after=30s',str(int(full.D.operation_budget)-10)+'s',
         sys.executable, '-u', str(full.D.LEGACY), 'archive',
         '--root', str(full.ROOT), '--workers', '8'],
        full.ROOT/'artifacts/source-archive.log',phase='recovery-seed-archive',check=True)
    full.D.seed_capture()
    full.D.INCOMING.mkdir(exist_ok=True)


def mark_pack():
    status = json.loads((full.ROOT/'.raws-completion/receipt.json').read_text())
    key = 'complete' if status['done'] else 'partial-'+os.environ['RAWS_STAGE']
    (full.D.STATE/'pack.key').write_text(key)


if __name__ == '__main__':
    if not recovery():
        raise ValueError('Recovery-only command')
    full.gate()
    if sys.argv[1] == 'admit-producer':
        admit_producer()
        sys.exit(0)
    if sys.argv[1] == 'prepare-source-graph':
        prepare_source_graph()
        sys.exit(0)
    if sys.argv[1] == 'mark-pack':
        mark_pack()
        sys.exit(0)
    remaining = 3300 - (time.time() - full.D.c.read(full.D.STATE/'job-start.json')['epoch'])
    full.D.operation_budget = min(1400, remaining-480)
    if full.D.operation_budget < 120:
        raise ValueError('Insufficient time to capture recovery checkpoint')
    with full.D.Watchdog(full.D.operation_budget,stall_seconds=full.D.operation_budget):
        {'capture-source': capture_source, 'capture-build': final.progress_capture}[sys.argv[1]]()
