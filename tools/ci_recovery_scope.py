"""Admit only the separately scoped, no-private-signing RawS recovery lane."""
import os
import subprocess
from pathlib import Path

BRANCH = 'recovery/raws-m158-full-baseline-pack-1649-fix'
PARENT = '62c74e57be368823c92fbcca3b6a01b654e9e61a'
BASE = 'a274d3f2e250aad22c8ca4309ba75841f9db65dd'
ROOT = Path(__file__).resolve().parents[1]


def recovery():
    refresh_branch = os.environ.get('CIRCLE_BRANCH') == 'recovery/raws-refresh-1651-copy-logged'
    if not refresh_branch and os.environ.get('CIRCLE_BRANCH') != BRANCH:
        return False
    from ci_sign_raws_test import SIGNING_SECRETS
    if (os.environ.get('RAWS_BASELINE_RECOVERY') != 'true'
            or os.environ.get('CIRCLE_PROJECT_REPONAME') != 'Sandium-2'
            or any(name in os.environ for name in SIGNING_SECRETS)):
        raise ValueError('Wrong isolated RawS recovery scope or signing context')
    head, parent, base = subprocess.check_output(
        ['git', '-C', str(ROOT), 'rev-parse', 'HEAD', 'HEAD^', 'HEAD^^'], text=True).split()
    if refresh_branch:
        upstream = subprocess.check_output(
            ['git', '-C', str(ROOT), 'rev-parse', 'HEAD~3'], text=True).strip()
        if parent != '215a53d98ab1d3bbc83890a24930c52d5d094301' or base != PARENT or upstream != BASE or head != os.environ.get('CIRCLE_SHA1'):
            raise ValueError('Wrong exact parent for full-archive refresh')
        return True
    if parent != PARENT or base != BASE or head != os.environ.get('CIRCLE_SHA1'):
        raise ValueError('Recovery requires the exact reviewed checkout and baseline parent')
    return True


def allowed():
    return os.environ.get('CIRCLE_BRANCH') == 'raw-sandium/official158' or recovery()
