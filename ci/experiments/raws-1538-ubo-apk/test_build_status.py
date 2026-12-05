import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from build_status import checkpoint
import record_ci_step


class BuildStatusTest(unittest.TestCase):
    def run_step(self, phase, source):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as stream:
            root = Path(folder)
            with patch.object(record_ci_step, 'ROOT', root), patch.object(
                sys, 'argv', [__file__, phase, sys.executable, '-c', source]
            ):
                code = record_ci_step.main()
            name = 'checkpoint.log' if phase == 'save-completed' else 'build.log'
            return code, stream.getvalue(), (root / '.ubo-ci-logs' / name).read_text()

    def test_verified_apk_success(self):
        code, console, log = self.run_step('compile',
            "from build_status import emit; emit('BUILD SUCCEEDED', 'APK verified', 'success')")
        self.assertEqual(code, 0)
        self.assertIn('\x1b[1;32m', console)
        self.assertIn('BUILD SUCCEEDED', log)

    def test_partial_checkpoint_is_not_success(self):
        code, console, _ = self.run_step('compile',
            "from build_status import checkpoint\nwith checkpoint('Will resume. No APK yet.'):\n pass")
        self.assertEqual(code, 0)
        self.assertIn('\x1b[1;33m', console)
        self.assertIn('CHECKPOINT SAVED', console)
        self.assertNotIn('BUILD SUCCEEDED', console)

    def test_failure_preserves_exit_and_plain_diagnostics(self):
        code, console, log = self.run_step('compile', "print('compiler error'); raise SystemExit(17)")
        self.assertEqual(code, 17)
        self.assertIn('\x1b[1;31m', console)
        self.assertLess(log.index('compiler error'), log.index('BUILD FAILED'))
        self.assertNotIn('\x1b', log)

    def test_archive_failure_is_not_apk_failure(self):
        code, console, _ = self.run_step('save-completed', 'raise SystemExit(3)')
        self.assertEqual(code, 3)
        self.assertIn('CHECKPOINT ARCHIVE FAILED', console)
        self.assertNotIn('BUILD FAILED', console)

    def test_checkpoint_failure_does_not_claim_saved(self):
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            with self.assertRaises(ValueError):
                with checkpoint('Archive files'):
                    raise ValueError('archive failed')
        self.assertIn('SAVING CHECKPOINT', stream.getvalue())
        self.assertNotIn('CHECKPOINT SAVED', stream.getvalue())


if __name__ == '__main__':
    unittest.main()
