"""Host checks, including a byte-for-byte test against exact pinned snapshots."""
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'next_no_pause'))
import stage_android_gpu_invitation_ab as trial

SNAPSHOTS = {
    trial.FLAGS: '07b74584b2265b5f382cbda45c694645c7acee016070268e0baaa04228c269fd',
    trial.METADATA: 'c5379405e2b351d12d926d006ce06ef91eb71c2f2394a7d90c38aa1049df5021',
    trial.FEATURE: '4e8ef3cb8de0fe66f02526428416ea4f05db39cd1173b088936f103c6091745f',
}


class InvitationFlagStage(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = {
            trial.FLAGS: trial.FLAGS_INCLUDE + '\n' + trial.FLAGS_ANCHOR,
            trial.METADATA: trial.METADATA_ANCHOR,
            trial.FEATURE: trial.STOCK_DEFAULT,
        }
        for rel, contents in self.source.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(contents.encode())

    def read(self, rel):
        return (self.root / rel).read_bytes()

    def test_only_stock_android_flag_and_short_lived_metadata(self):
        trial.stage(self.root)
        flags = self.read(trial.FLAGS).decode()
        metadata = self.read(trial.METADATA).decode()
        self.assertIn(trial.FLAGS_ANCHOR + trial.FLAGS_BLOCK, flags)
        self.assertIn(trial.METADATA_BLOCK + trial.METADATA_ANCHOR, metadata)
        self.assertEqual(flags.replace(trial.FLAGS_BLOCK, ''), self.source[trial.FLAGS])
        self.assertEqual(metadata.replace(trial.METADATA_BLOCK, ''), self.source[trial.METADATA])
        self.assertEqual(self.read(trial.FEATURE), self.source[trial.FEATURE].encode())
        self.assertTrue(trial.FLAGS_BLOCK.startswith('#if BUILDFLAG(IS_ANDROID)\n'))
        self.assertIn('kOsAndroid, FEATURE_VALUE_TYPE(features::kSendGPUChannelEarly)', trial.FLAGS_BLOCK)
        self.assertIn('"expiry_milestone": 160', trial.METADATA_BLOCK)

    def test_incompatible_metadata_fails_before_writing_flags(self):
        (self.root / trial.METADATA).write_bytes(b'unrecognized metadata')
        with self.assertRaises(ValueError):
            trial.stage(self.root)
        self.assertEqual(self.read(trial.FLAGS), self.source[trial.FLAGS].encode())

    def test_turned_on_feature_fails_before_writing(self):
        (self.root / trial.FEATURE).write_bytes(b'BASE_FEATURE(kSendGPUChannelEarly, base::FEATURE_ENABLED_BY_DEFAULT);')
        with self.assertRaises(ValueError):
            trial.stage(self.root)
        self.assertEqual(self.read(trial.FLAGS), self.source[trial.FLAGS].encode())
        self.assertEqual(self.read(trial.METADATA), self.source[trial.METADATA].encode())

    def test_duplicate_or_drift_is_rejected(self):
        trial.stage(self.root)
        snapshot = self.read(trial.FLAGS), self.read(trial.METADATA)
        with self.assertRaises(ValueError):
            trial.stage(self.root)
        self.assertEqual(snapshot, (self.read(trial.FLAGS), self.read(trial.METADATA)))

    @unittest.skipUnless(os.environ.get('GPU_INVITATION_PINNED_SNAPSHOTS'),
                         'pinned Chromium fixture directory not supplied')
    def test_exact_upstream_snapshots(self):
        fixtures = Path(os.environ['GPU_INVITATION_PINNED_SNAPSHOTS'])
        before = {}
        for rel, sha in SNAPSHOTS.items():
            fixture = fixtures / rel.name
            before[rel] = fixture.read_bytes()
            self.assertEqual(hashlib.sha256(before[rel]).hexdigest(), sha)
            shutil.copyfile(fixture, self.root / rel)
        trial.stage(self.root)
        self.assertEqual(self.read(trial.FLAGS).replace(trial.FLAGS_BLOCK.encode(), b''), before[trial.FLAGS])
        self.assertEqual(self.read(trial.METADATA).replace(trial.METADATA_BLOCK.encode(), b''), before[trial.METADATA])
        self.assertEqual(self.read(trial.FEATURE), before[trial.FEATURE])


if __name__ == '__main__':
    unittest.main()
