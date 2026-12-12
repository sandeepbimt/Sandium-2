from pathlib import Path
import json, subprocess, tempfile, runpy
from xml.etree import ElementTree as ET

def git(*args): return subprocess.check_output(['git',*args])
kit=Path("ci/experiments/raws-1538-ubo-apk")
stage=runpy.run_path(str(kit/'next_no_pause/stage_sandium_auto_typography.py'))
recipe=json.loads(git('show','HEAD:raws-adblock/production-restore-recipe.json'))['files']
with tempfile.TemporaryDirectory(prefix='sandium-typography-') as tmp:
    root=Path(tmp)
    for key in ('PREF','DIALOG','STRINGS','CLIENT','PAGE','SETTINGS','DOCUMENT'):
        name=stage[key]
        path=root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        content=git('show','HEAD:raws-adblock/production-postimages/'+recipe[name]['after_sha256'])
        if key=='CLIENT':
            content=content.replace(b'RegisterIntegerPref(kRawSPageTextPolicy, 100);',b'RegisterIntegerPref(kRawSPageTextPolicy, 90 | (1 << 8));')
        path.write_bytes(content)
    stage['stage'](root)
    get=lambda key:(root/stage[key]).read_text(encoding='utf-8')
    assert 'RegisterBooleanPref(kSandiumAutoTypography, true)' in get('CLIENT')
    assert '100 | (1 << 9)' in get('CLIENT')
    assert get('CLIENT').index('if (prefs->GetBoolean(kSandiumAutoTypography))') < get('CLIENT').index('return prefs->GetInteger(kRawSPageTextPolicy);')
    assert 'settings->SandiumAutoTypography() && GetFrame()->IsMainFrame()' in get('DOCUMENT')
    rule=stage['RULE']
    assert all(s in rule for s in ('article',' p:not(','.paywall','[contenteditable]','font-size:16px','nav,header,footer','form,button'))
    headline=stage['HEADLINE_RULE']
    assert headline in get('DOCUMENT') and 'font-size:20px !important' in headline
    assert 'text-align' not in headline and 'line-height:1.25' in headline
    assert "itemprop~=headline" in headline and "content='article'" in headline
    assert 'article_consum_wrapper.article_page:nth-child(1 of .article_consum_wrapper.article_page)' in headline
    assert '.related-posts-container' in headline and '[itemprop~=author]' in headline
    assert get('DOCUMENT').index(headline)<get('DOCUMENT').index('InjectSheet(AtomicString("raws-page-text-v1")')
    assert 'text-align' not in rule
    assert 'text-size-adjust' not in rule
    assert get('DOCUMENT').index(rule)<get('DOCUMENT').index('InjectSheet(AtomicString("raws-page-text-v1")')
    for key in ('PAGE','SETTINGS'):
        assert '(policy == (100 | (1 << 9)) ||' in get(key)
        assert '(policy & ~511)' in get(key)
    assert 'autoTypography.setChecked(RawSPageText.auto(profile))' in get('DIALOG')
    assert 'scale.setVisibility(auto ? View.GONE : View.VISIBLE)' in get('DIALOG')
    assert 'sample.setTextSize(auto ? 15f :' in get('DIALOG')
    assert 'setBoolean(AUTO_PREF, auto)' in get('PREF')
    assert ET.fromstring(get('STRINGS')).find("./string[@name='sandium_auto_typography_title']").text=='Sandium Auto Typography'
    snapshot=get('DOCUMENT')
    try: stage['stage'](root)
    except ValueError: pass
    else: raise AssertionError("expected duplicate stage to be rejected")
    assert get('DOCUMENT')==snapshot
print('PASS: pinned baseline replay, default-on and manual fallback, scoped 16 px, XML and pre-layout path')
