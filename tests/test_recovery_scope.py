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
                scope.subprocess,'check_output',return_value='head\nwrong\nwrong-base\n'):
            with self.assertRaises(ValueError): scope.allowed()

    def test_signing_context_fails(self):
        from ci_sign_raws_test import SIGNING_SECRETS
        with patch.dict(os.environ,{**self.env,next(iter(SIGNING_SECRETS)):'x'},clear=True):
            with self.assertRaises(ValueError): scope.allowed()

    def test_only_reviewed_isolated_branch(self):
        with patch.dict(os.environ,self.env,clear=True), patch.object(
                scope.subprocess,'check_output',return_value=f'head\n{scope.PARENT}\n{scope.BASE}\n'):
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
            with patch.object(archive,'ROOT',root), patch.object(archive,'recovery',return_value=True), patch.dict(os.environ,RAWS_STAGE='2',RAWS_FINAL_PACK_ONLY='false'):
                self.assertEqual(archive.state()['status'],'slice_expired')
                os.environ['RAWS_STAGE']='1'
                with self.assertRaises(FileNotFoundError):
                    archive.state()
                self.assertFalse((root/'handoff/stage1/state.json').exists())

    def test_exact_partial_producer_is_required(self):
        import copy
        import time
        import ci_recover_baseline as r
        full = r.full
        expires = int(time.time()) + 900
        compat = full.D.c.COMPAT
        payload = dict(
            kind=full.D.KIND, scope=compat, compatibility=compat,
            source=r.PRODUCER_SOURCE, workflow=r.PRODUCER_WORKFLOW,
            pipeline=r.PRODUCER_PIPELINE_NUMBER, stage=r.PRODUCER_STAGE,
            apk_verified=False, apk_sha256=None,
            provenance='isolated one-off compile progress',
            plan={'base': {'id':'base', 'expires_at':expires}, 'head':'delta',
                  'layers':[{'id':'delta', 'parent':'base', 'expires_at':expires,
                            'key':f'{compat}-delta-{r.PRODUCER_WORKFLOW}-{r.PRODUCER_JOB}-delta'}]},
        )

        def signed(value):
            return dict(id=full.bridge.digest(full.bridge.encode(value)), payload=value)

        with patch.dict(os.environ, RAWS_CHECKPOINT_SCOPE=compat, RAWS_PIPELINE_NUMBER='1649'):
            self.assertEqual(r.validate_producer(signed(payload)),signed(payload))
            for key, value in (('source','wrong'), ('workflow','wrong'),
                               ('stage',4), ('pipeline',1647), ('apk_verified',True)):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    r.validate_producer(signed({**payload,key:value}))
            altered=copy.deepcopy(payload)
            altered['plan']['layers'][0]['key']=altered['plan']['layers'][0]['key'].replace('-5259-','-5258-')
            with self.assertRaisesRegex(ValueError,'reviewed recovery job'):
                r.validate_producer(signed(altered))
            altered['plan']['base']['expires_at']=0
            with self.assertRaisesRegex(ValueError,'Expired dependency'):
                r.validate_producer(signed(altered))
            with self.assertRaisesRegex(ValueError,'incompatible'):
                r.validate_producer({**signed(payload),'id':'wrong'})

    def test_pack_only_generator_never_compiles_baseline(self):
        import generate_pack_1649_config as g
        from ci_pack_1649 import PRODUCER_CACHE
        cfg = g.config()
        self.assertEqual(list(cfg['jobs']), ['raws-final-pack', 'raws-final-probe'])
        jobs = cfg['job-groups']['raws-recovery-pack-chain']['jobs']
        self.assertEqual(jobs[1]['raws-final-probe']['requires'], ['raws-final-pack'])
        for job in cfg['jobs'].values():
            self.assertEqual(job['environment']['RAWS_ALLOW_FRESH_SEED'], 'false')
            self.assertFalse(any('ci_compile.py' in s.get('run', {}).get('command', '')
                                 for s in job['steps'] if isinstance(s,dict)))
        steps = cfg['jobs']['raws-final-pack']['steps']
        restores = [s['restore_cache']['keys'] for s in steps if isinstance(s,dict) and 'restore_cache' in s]
        self.assertEqual(restores[0], [PRODUCER_CACHE])
        self.assertIn('verify-publish', str(steps))

    def test_completed_producer_requires_verified_apk_and_exact_tail(self):
        import copy
        import time
        import ci_pack_1649 as r
        full = r.full
        expires = int(time.time())+900
        compat = full.D.c.COMPAT
        payload = dict(kind=full.D.KIND,scope=compat,compatibility=compat,
                       source=r.PRODUCER_SOURCE,workflow=r.PRODUCER_WORKFLOW,
                       pipeline=r.PRODUCER_PIPELINE_NUMBER,stage=r.PRODUCER_STAGE,
                       apk_verified=True,apk_sha256=r.PRODUCER_APK,
                       provenance='isolated one-off compile progress',
                       plan={'base': {'id':'base','expires_at':expires},'head':'delta',
                             'layers':[{'id':'delta','parent':'base','expires_at':expires,
                                 'key':f'{compat}-delta-{r.PRODUCER_WORKFLOW}-{r.PRODUCER_JOB}-delta'}]})
        def seal(p):
            return dict(id=full.bridge.digest(full.bridge.encode(p)),payload=p)
        with patch.dict(os.environ, RAWS_CHECKPOINT_SCOPE=compat, RAWS_PIPELINE_NUMBER='1650'):
            self.assertEqual(r.validate(seal(payload)), seal(payload))
            for key in ('source','workflow','pipeline','stage','apk_verified','apk_sha256'):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    r.validate(seal({**payload,key:False}))
            wrong = copy.deepcopy(payload)
            wrong['plan']['layers'][0]['key'] = 'wrong-producer'
            with self.assertRaisesRegex(ValueError,'5266'):
                r.validate(seal(wrong))
            wrong = copy.deepcopy(payload)
            wrong['plan']['layers'][0]['expires_at'] = 0
            with self.assertRaisesRegex(ValueError,'Expired dependency'):
                r.validate(seal(wrong))
