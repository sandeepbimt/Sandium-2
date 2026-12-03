"""Checkpoint cold pinned source; publish only verified immutable recovery outputs."""
import json
import os
import sys
import time

import ci_final_archive as final
import ci_full as full
from ci_recovery_scope import recovery


def capture_source():
    if not full.fresh() or not (full.ROOT/'work/source/source-ready.json').is_file():
        raise ValueError('Expected cold verified RawS source')
    root = full.ROOT/'work/source'
    meta = root/'.sandium'
    meta.mkdir(exist_ok=True)
    (meta/'checkpoint-manifest.txt').write_text(
        'PRODUCT=RawS\nCOMPATIBILITY='+full.D.c.COMPAT+'\n')
    full.f.cli.run_bounded(
        [sys.executable, '-u', str(full.D.LEGACY), 'archive',
         '--root', str(full.ROOT), '--workers', '8'], full.D.operation_budget-10)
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
    if sys.argv[1] == 'mark-pack':
        mark_pack()
        sys.exit(0)
    remaining = 3300 - (time.time() - full.D.c.read(full.D.STATE/'job-start.json')['epoch'])
    full.D.operation_budget = min(1400, remaining-480)
    if full.D.operation_budget < 120:
        raise ValueError('Insufficient time to capture recovery checkpoint')
    with full.D.Watchdog(full.D.operation_budget,stall_seconds=full.D.operation_budget):
        {'capture-source': capture_source, 'capture-build': final.progress_capture}[sys.argv[1]]()
