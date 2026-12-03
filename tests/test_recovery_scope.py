import os
import tempfile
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

    def test_archive_rejects_source_without_real_graph(self):
        from ci_recover_baseline import require_seed_graph
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out/'args.gn').write_text('target_os = "android"')
            with self.assertRaisesRegex(ValueError, 'build.ninja'):
                require_seed_graph(out)
            (out/'build.ninja').write_text('rule compile')
            require_seed_graph(out)
            (out/'build.ninja').unlink()
            (out/'build.ninja').symlink_to(out/'args.gn')
            with self.assertRaisesRegex(ValueError, 'build.ninja'):
                require_seed_graph(out)

    def test_capture_reads_current_recovery_stage_not_stage_one(self):
        import ci_final_archive as archive
        from ci_compile import fingerprint
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root/'handoff/stage2/state.json'
            state.parent.mkdir(parents=True)
            state.write_text('{"status":"slice_expired","fingerprint":"' + fingerprint() + '"}')
            with patch.object(archive,'ROOT',root), patch.object(archive,'recovery',return_value=True), patch.dict(os.environ,RAWS_STAGE='2'):
                self.assertEqual(archive.state()['status'],'slice_expired')
                os.environ['RAWS_STAGE']='1'
                with self.assertRaises(FileNotFoundError):
                    archive.state()
                self.assertFalse((root/'handoff/stage1/state.json').exists())
