"""Generate the one-off recovery branch, with no product signing context."""
import copy
import subprocess
import yaml
from ci_recovery_scope import BRANCH, PARENT
import generate_full_config as gen

ROOT = gen.ROOT


def config():
    reference = subprocess.check_output(
        ['git','-C',str(ROOT),'show',PARENT+':.circleci/config.yml'],text=True)
    stock = gen.generate(restore_only=False,source_config=reference)
    jobs = {}
    exact_prefix = 'raws-final-completed-v1-<< pipeline.id >>'
    final_exact = exact_prefix+'-{{ checksum ".checkpoint-state/pack.key" }}'

    def isolated(steps):
        for step in steps:
            if isinstance(step, dict) and 'run' in step:
                command = step['run']['command']
                step['run']['command'] = command.replace('raw-sandium/official158', BRANCH).replace(
                    '/usr/bin/python3 -m unittest discover -s tests -v',
                    '/usr/bin/python3 -m unittest discover -s tests -p test_recovery_scope.py -v')
            if isinstance(step, dict):
                for key in ('save_cache', 'restore_cache'):
                    cache = step.get(key)
                    if cache:
                        field = 'key' if key == 'save_cache' else 'keys'
                        reform = lambda s: s.replace('raws-full-head-v1-',
                              'raws-recovery-head-v1-<< pipeline.id >>-')
                        cache[field] = (reform(cache[field]) if isinstance(cache[field],str)
                                        else list(map(reform,cache[field])))
        return steps

    def set_job(name, job):
        job['environment'].update(RAWS_BASELINE_RECOVERY='true')
        job['steps'] = isolated(job['steps'])
        jobs[name] = job

    source = gen.common(1)
    source['steps'] = gen.gate()[:-1] + [gen.phase('prepare'),gen.run(
        'Fetch pinned Chromium and verify source', 'python3 -u tools/ci_source.py'),
        gen.restore('raws-apt-v1-ubuntu2404-{{ checksum "upstream.lock.json" }}-',
                    'Restore independent RawS apt downloads'),
        gen.run('Configure independent RawS apt cache','bash tools/prepare_apt_cache.sh'),
        gen.run('Prepare and verify pinned Android build graph',
                'python3 -u tools/ci_recover_baseline.py prepare-source-graph')]
    checkpoint = gen.checkpoint()
    checkpoint[0] = gen.run('Archive fresh pinned source', 'python3 -u tools/ci_recover_baseline.py capture-source')
    source['steps'] += checkpoint + [{'store_artifacts':{'path':'artifacts','destination':'raws-recovery-source'}}]
    set_job('raws-recovery-source',source)
    for n in range(2,6):
        job=copy.deepcopy(stock['jobs'][f'raws-full-stage-{n}'])
        steps=job['steps']
        cut=next(i for i,s in enumerate(steps) if isinstance(s,dict) and s.get('run',{}).get('name')=='RawS Full completion')
        job['environment'].update(RAWS_FINAL_ARCHIVE='true',RAWS_ALLOW_FRESH_SEED='false')
        # Save completion after preserving the build tree, not before it.
        job['steps']=steps[:cut]+[
            gen.run('Capture strictly verified build progress','python3 -u tools/ci_recover_baseline.py capture-build'),
            gen.save(gen.cache('raws-full-delta-v1-','.checkpoint-state/outgoing.key'),['.checkpoint-incoming'],'Save recovery build increment'),
            gen.run('Clear local verification input','python3 -u tools/ci_final_archive.py progress-clear'),
            gen.restore(gen.cache('raws-full-delta-v1-','.checkpoint-state/readback-delta.key'),'Read back recovery increment'),
            gen.run('Verify saved increment','python3 -u tools/ci_final_archive.py progress-publish'),
            gen.phase('publish'),
            gen.save(gen.HEAD+'{{ checksum ".checkpoint-head/receipt.json" }}',['.checkpoint-head'],'Save verified recovery head'),
            gen.phase('completion'),
            gen.save(f'raws-full-apk-v1-<< pipeline.id >>-{n}',['.raws-completion'],'Save verified completion marker'),
            gen.run('Bind pack cache to completion',
                'python3 -u tools/ci_recover_baseline.py mark-pack'),
            gen.save(final_exact,['.raws-final-progress/receipt.json'],'Save exact recovery progress handoff'),
            gen.phase('final')]
        set_job(f'raws-recovery-build-{n}',job)
    for name in ('raws-final-pack','raws-final-probe'):
        job=copy.deepcopy(stock['jobs'][name])
        if name == 'raws-final-pack':
            for i, step in enumerate(job['steps']):
                if isinstance(step,dict) and step.get('restore_cache',{}).get('keys')==[exact_prefix]:
                    step['restore_cache']['keys']=[final_exact]
                    job['steps'].insert(i,gen.run('Select completed recovery handoff',
                        "printf 'complete' > .checkpoint-state/pack.key"))
                    break
            else:
                raise ValueError('Expected stock pack continuation key')
        set_job(name,job)
    order=list(jobs)
    lane=[]
    for i,name in enumerate(order):
        value={'filters':{'branches':{'only':BRANCH}}}
        if i:value['requires']=[order[i-1]]
        lane.append({name:value})
    return {'version':2.1,'jobs':jobs,'job-groups':{'raws-recovery-chain':{'jobs':lane}},
            'workflows':{'RawS M158 baseline recovery':{'jobs':[
                {'raws-recovery-chain':{'serial-group':'<< pipeline.project.slug >>/raws-full'}}]}}}


if __name__ == '__main__':
    (ROOT/'.circleci/config.yml').write_text(
        '# Generated by tools/generate_recovery_config.py; isolated recovery only.\n'
        + yaml.safe_dump(config(),sort_keys=False,width=150))
