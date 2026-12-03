"""Admit only the separately scoped, no-private-signing RawS recovery lane."""
import os
import subprocess
from pathlib import Path

BRANCH = 'recovery/raws-m158-full-baseline-continue'
PARENT = 'a274d3f2e250aad22c8ca4309ba75841f9db65dd'
ROOT = Path(__file__).resolve().parents[1]


def recovery():
    if os.environ.get('CIRCLE_BRANCH') != BRANCH:
        return False
    from ci_sign_raws_test import SIGNING_SECRETS
    if (os.environ.get('RAWS_BASELINE_RECOVERY') != 'true'
            or os.environ.get('CIRCLE_PROJECT_REPONAME') != 'Sandium-2'
            or any(name in os.environ for name in SIGNING_SECRETS)):
        raise ValueError('Wrong isolated RawS recovery scope or signing context')
    head, parent = subprocess.check_output(
        ['git', '-C', str(ROOT), 'rev-parse', 'HEAD', 'HEAD^'], text=True).split()
    if parent != PARENT or head != os.environ.get('CIRCLE_SHA1'):
        raise ValueError('Recovery requires the exact reviewed checkout and baseline parent')
    return True


def allowed():
    return os.environ.get('CIRCLE_BRANCH') == 'raw-sandium/official158' or recovery()
