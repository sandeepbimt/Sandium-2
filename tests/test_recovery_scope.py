import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import ci_recovery_scope as scope


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.env = dict(CIRCLE_BRANCH=scope.BRANCH, CIRCLE_PROJECT_REPONAME='Sandium-2',
                        RAWS_BASELINE_RECOVERY='true', CIRCLE_SHA1='head')

    def test_wrong_checkout_fails(self):
        with patch.dict(os.environ,self.env,clear=True), patch.object(
                scope.subprocess,'check_output',return_value='head\nwrong\n'):
            with self.assertRaises(ValueError): scope.allowed()

    def test_signing_context_fails(self):
        from ci_sign_raws_test import SIGNING_SECRETS
        with patch.dict(os.environ,{**self.env,next(iter(SIGNING_SECRETS)):'x'},clear=True):
            with self.assertRaises(ValueError): scope.allowed()

    def test_only_reviewed_isolated_branch(self):
        with patch.dict(os.environ,self.env,clear=True), patch.object(
                scope.subprocess,'check_output',return_value=f'head\n{scope.PARENT}\n'):
            self.assertTrue(scope.allowed())
            os.environ['CIRCLE_BRANCH']='unrelated'
            self.assertFalse(scope.allowed())

    def test_official_scope_unmodified(self):
        with patch.dict(os.environ,{'CIRCLE_BRANCH':'raw-sandium/official158'},clear=True):
            self.assertTrue(scope.allowed())
