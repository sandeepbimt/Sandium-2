"""Add semantic Lens-style Settings icons without changing any preference behavior."""
import argparse, json, re
from pathlib import Path
import xml.etree.ElementTree as ET
import runtime

ANDROID='{http://schemas.android.com/apk/res/android}'
APP='chrome/android/java/res/'
RES_GNI='chrome/android/chrome_java_resources.gni'
SEARCH_MODULE='chrome/browser/search_engines/android/'
SEARCH_LAYOUT=SEARCH_MODULE+'java/res/layout/search_engine_site_search_link.xml'
SEARCH_GN=SEARCH_MODULE+'BUILD.gn'
SEARCH_DRAWABLE='java/res/drawable/sandium_site_search_link_icon.xml'
# Original 24-unit outline glyphs. Consistent stroke, caps, join, and visual box.
ART={
    'lens':'M12 2.7 L20 6.3 V11.6 C20 16.4 16.9 19.4 12 21.3 C7.1 19.4 4 16.4 4 11.6 V6.3 Z M9 12 L11 14 L15 9.7',
    'lock':'M6 10 H18 A2 2 0 0 1 20 12 V19 A2 2 0 0 1 18 21 H6 A2 2 0 0 1 4 19 V12 A2 2 0 0 1 6 10 Z M8 10 V7 A4 4 0 0 1 16 7 V10 M12 14 V17',
    'search':'M15.8 15.8 L21 21 M17.5 10.5 A7 7 0 1 1 3.5 10.5 A7 7 0 1 1 17.5 10.5 Z',
    'bell':'M6 9 A6 6 0 0 1 18 9 V14 L20 17 H4 L6 14 Z M10 20 Q12 22 14 20',
    'site':'M4 4 H20 V18 H4 Z M4 8 H20 M14 12 H17 M8 11 V15 M6 13 H11 M10 21 H14',
    'download':'M12 3 V15 M7 10 L12 15 L17 10 M4 15 V20 H20 V15',
    'browser':'M4 4 H20 V20 H4 Z M4 8 H20 M8 14 L11 17 L16 12',
    'external':'M11 4 H5 A1 1 0 0 0 4 5 V19 A1 1 0 0 0 5 20 H19 A1 1 0 0 0 20 19 V13 M14 4 H20 V10 M20 4 L10 14',
    'autofill':'M4 5 H20 V19 H4 Z M7 9 H12 M7 13 H10 M7 16 H10 M12.5 14.2 L15 16.5 L18.5 12',
    'widget':'M4 4 H10 V10 H4 Z M14 4 H20 V10 H14 Z M4 14 H10 V20 H4 Z M14 14 H20 V20 H14 Z',
    'tabs':'M8 3 H20 V15 M4 7 H16 V21 H4 Z M8 11 H12',
    'play':'M4 5 H20 V19 H4 Z M10 9 L15 12 L10 15 Z',
    'appearance':'M12 3 C7 3 3 7 3 12 C3 17 7 21 12 21 C14 21 14 18.7 12.7 17.5 C11.8 16.6 12.4 15 14 15 H16.5 C19 15 21 13.1 21 10.5 C21 6.3 17.2 3 12 3 Z M7 12 H7.2 M8.8 7.9 H9 M14 7.2 H14.2 M17 10.6 H17.2',
    'home':'M3 11 L12 3 L21 11 M5.5 9.5 V21 H18.5 V9.5 M10 21 V15 H14 V21',
    'accessibility':'M12 3.5 H12.1 M12 7 V13 M5 8 L12 10 L19 8 M8 21 L12 13 L16 21',
    'language':'M4 5 H15 M9.5 3 V5 M13 5 C12.3 10.4 8.1 14.4 4 16 M6 8 C7.6 10.8 10 13 13 14.4 M12.6 21 L17 11 L21.4 21 M14 18 H20',
    'address':'M4 8 H20 A2 2 0 0 1 22 10 V14 A2 2 0 0 1 20 16 H4 A2 2 0 0 1 2 14 V10 A2 2 0 0 1 4 8 Z M7 12 H7.1 M11 12 H18',
    'startup':'M12 2.8 V9.8 M7.2 5.8 A8 8 0 1 0 16.8 5.8',
    'info':'M21 12 A9 9 0 1 1 3 12 A9 9 0 1 1 21 12 Z M12 11 V16.5 M12 7.5 H12.1',
    'star':'M12 3 L14.8 8.7 L21.2 9.7 L16.6 14.1 L17.7 20.5 L12 17.4 L6.3 20.5 L7.4 14.1 L2.8 9.7 L9.2 8.7 Z',
    'code':'M8 5 L3 12 L8 19 M16 5 L21 12 L16 19 M14 4 L10 20',
    'moon':'M19.5 16.8 A8.5 8.5 0 0 1 8 4.4 A8.5 8.5 0 1 0 19.5 16.8 Z',
    'layers':'M3 8 L12 3 L21 8 L12 13 Z M3 12 L12 17 L21 12 M3 16 L12 21 L21 16',
    'color_corrections':'M20.5 12 A8.5 8.5 0 1 1 3.5 12 A8.5 8.5 0 1 1 20.5 12 Z M12 3.5 V20.5 M16 9 V15 M13.5 12 H18.5',
    'bookmark':'M6 3.5 H18 V21 L12 17 L6 21 Z',
    'group':'M4 4 H13 V13 H4 Z M14 15 H21 M17.5 11.5 V18.5',
    'undo':'M8 5 L3 10 L8 15 M3 10 H15 A5 5 0 1 1 15 20 H10',
    'sliders':'M4 6 H20 M4 12 H20 M4 18 H20 M8 3.5 V8.5 M16 9.5 V14.5 M10 15.5 V20.5',
    'lower_bar':'M4 4 H20 V20 H4 Z M4 15.5 H20 M8 18 H8.2 M12 18 H12.2 M16 18 H16.2',
    'filters':'M3 4 H21 L15 11 V18 L9 21 V11 Z',
    'list_edit':'M4 5 H17 M4 10 H14 M4 15 H10 M4 20 H8 M13 19 L14 15 L19 10 L22 13 L17 18 Z',
    'archive':'M4 4 H20 V8 H4 Z M5 8 V20 H19 V8 M9 13 H15',
    'amp':'M12 3 L5.5 13 H11 L10 21 L18.5 10 H13 L14 3 Z',
    'network':'M4 8 Q12 1 20 8 M7 12 Q12 7.5 17 12 M10 16 Q12 14 14 16 M12 20 H12.1',
    'cookie':'M20.8 12.3 A8.8 8.8 0 1 1 11.7 3.2 Q11.4 8 16 8 L16 8.7 Q16.1 12.6 20.8 12.3 Z M7.7 9 H7.8 M8 15 H8.1 M13 16.5 H13.1',
    'trace':'M3 13 H7 L10 5 L13 19 L16 10 L18 13 H21',
    'sparkle':'M12 3 L14 9 L20 12 L14 15 L12 21 L10 15 L4 12 L10 9 Z',
    'history_off':'M17 15 A6 6 0 1 0 6 8 M12 8 V12 L15 13.5 M4 4 L20 20 M4 10 V6 H8',
    'delete':'M4 6 H20 M9 6 V3 H15 V6 M6 6 L7 21 H17 L18 6 M10 10 V17 M14 10 V17',
    'folder':'M3 6 H10 L12 9 H21 V19 H3 Z',
}
MAP={
'main_preferences': {
    'raws_ui_protection_settings':'lens','raws_main_privacy_security':'lock',
    'search_engine':'search','notifications':'bell','content_settings':'site',
    'downloads':'download','default_browser':'browser','sandium_open_links_in_apps':'external',
    'autofill_and_passwords':'autofill','raws_parity_home_widget':'widget',
    'tabs':'tabs','raws_parity_media':'play','appearance':'appearance','homepage':'home',
    'accessibility':'accessibility','languages':'language','address_bar':'address',
    'on_startup':'startup','glic':'sparkle','about_chrome':'info','raws_parity_rate':'star',
    'developer':'code',
},
'appearance_preferences': {
    'ui_theme':'appearance','address_bar':'address','raws_parity_night_mode':'moon',
    'raws_parity_transition_blur':'layers','raws_saved_color_rules':'color_corrections',
    'bookmark_bar':'bookmark','bookmark_bar_switch':'bookmark','raws_parity_open_group':'group','raws_parity_undo_tabs':'undo',
    'raws_parity_native_options':'sliders','bottom_bar_switch':'lower_bar',
    'homepage':'home','tab_position':'tabs',
},
'raws_protection_preferences': {
    'raws_global_ad_filtering':'lens','raws_content_filters':'filters','raws_my_filters':'list_edit',
    'raws_custom_ad_rule_backups':'archive','raws_google_de_amp':'amp',
    'raws_protection_secure_dns':'network','raws_protection_third_party_cookies':'cookie',
},
'developer_preferences': {'tracing':'trace'},
}
RUNTIME_LENS = APP.replace('res/', 'src/') + 'org/chromium/chrome/browser/settings/RawsProtectionSettings.java'
def decorate_lens_runtime(source):
    pairs = [
        ('noHistory.setTitle(R.string.raws_no_history_title);',
         'noHistory.setTitle(R.string.raws_no_history_title);\n        noHistory.setIcon(R.drawable.sandium_setting_history_off);'),
        ('screen.addPreference(RawSClearOnExit.createPreference(requireContext(), getProfile()));',
         'var clearOnExit = RawSClearOnExit.createPreference(requireContext(), getProfile());\n'
         '                clearOnExit.setIcon(R.drawable.sandium_setting_delete);\n'
         '                screen.addPreference(clearOnExit);'),
    ]
    for old,new in pairs:
        if source.count(old)!=1: raise ValueError('Unexpected dynamic Lens preference: '+old)
        source=source.replace(old,new)
    return source

XML_START='<?xml version="1.0" encoding="utf-8"?>\n'
def vector(path):
    return XML_START+f'''<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp"
    android:viewportWidth="24" android:viewportHeight="24"
    android:tint="@color/sandium_settings_icon_tint">
    <path android:fillColor="@android:color/transparent"
        android:strokeColor="@android:color/white" android:strokeWidth="1.7"
        android:strokeLineCap="round" android:strokeLineJoin="round"
        android:pathData="{path}"/>
</vector>
'''
def transform(original,name):
    mapping=MAP[name]
    seen=set()
    def row(match):
        source=match.group(0)
        key=re.search(r'android:key="([^"]+)"',source)
        if key is None or key[1] not in mapping:return source
        k=key[1]
        if k in seen:raise ValueError(f'Duplicate Settings key: {name}:{k}')
        seen.add(k)
        suffix=f'android:icon="@drawable/sandium_setting_{mapping[k]}"'
        # Upstream badges/managed icons keep precedence; only previously unadorned rows are styled.
        if re.search(r'(?:android|app):icon\s*=',source):return source
        return source[:key.end()]+f'\n        {suffix}'+source[key.end():]
    result=re.sub(r'<(?![/?!])[^>]+>',row,original)
    if name=='main_preferences' and not {'search_engine','notifications','content_settings','downloads'}.issubset(seen):
        raise ValueError('Unexpected Settings structure')
    left=ET.fromstring(original)
    right=ET.fromstring(result)
    for entry in right.iter():
        if entry.get(ANDROID+'icon','').startswith('@drawable/sandium_setting_'):
            del entry.attrib[ANDROID+'icon']
    assert ET.tostring(left)==ET.tostring(right),'Non-icon settings attribute changed'
    return result,seen
def stage(root):
    result={}; notes={}
    for name in MAP:
        p=root/APP/f'xml/{name}.xml'
        if p.is_symlink() or not p.is_file():raise ValueError(f'Missing Settings XML: {name}')
        result[p],keys=transform(p.read_text(),name)
        notes[name]=sorted(keys)
    dyn=root/RUNTIME_LENS
    if not dyn.is_file() or dyn.is_symlink(): raise ValueError('Missing reviewed Lens preference owner')
    result[dyn]=decorate_lens_runtime(dyn.read_text())
    for rel, decoration in ((runtime.ACTIVITY, runtime.decorate_activity),
                            (runtime.AUTOFILL, runtime.decorate_autofill)):
        p = root / rel
        if not p.is_file() or p.is_symlink():
            raise ValueError(f'Missing reviewed runtime Settings owner: {rel}')
        result[p] = decoration(p.read_text())
    used={'history_off','delete'}.union(*(set(MAP[name].values()) for name in MAP))
    used.update(runtime.required_glyphs())
    artwork = ART | runtime.ART
    notes['runtime_owner_keys']={page:sorted(keys) for page,keys in runtime.PAGES.items()}
    new={}
    for icon in used:
        new[f'drawable/sandium_setting_{icon}.xml']=vector(artwork[icon])
    for qualifier,color in [('values','#315D9E'),('values-night','#A8C7FA')]:
        new[f'{qualifier}/sandium_settings_icon_palette.xml']=XML_START+f'<resources><color name="sandium_settings_icon_tint">{color}</color></resources>\n'
    for name,data in sorted(new.items()):
        ET.fromstring(data)
        path=root/APP/name
        if path.exists():raise ValueError(f'Unexpected existing resource: {name}')
        result[path]=data
    # This Search Engine action is a ListFragment row, not an AndroidX Preference.
    # Supply its icon through the owning module to preserve resource layering.
    search=root/SEARCH_LAYOUT
    search_layout=search.read_text()
    label='        <TextView\n            android:id="@+id/name"'
    if search_layout.count(label)!=1 or 'manage_search_engines_and_site_search' not in search_layout:
        raise ValueError('Unexpected site search action layout')
    search_icon='''        <ImageView
            android:layout_width="24dp"
            android:layout_height="24dp"
            android:layout_marginStart="10dp"
            android:src="@drawable/sandium_site_search_link_icon"
            android:importantForAccessibility="no" />

'''
    result[search]=search_layout.replace(label,search_icon+label,1)
    ET.fromstring(result[search])
    icon=root/SEARCH_MODULE/SEARCH_DRAWABLE
    if icon.exists():
        raise ValueError('Unexpected existing site search action icon')
    result[icon]=vector(ART['site']).replace('@color/sandium_settings_icon_tint','?attr/colorPrimary')
    gn=root/SEARCH_GN
    gn_text=gn.read_text()
    gn_anchor='    "java/res/drawable/search_sogou.xml",'
    if gn_text.count(gn_anchor)!=1:
        raise ValueError('Unexpected Search Engine resource owner')
    result[gn]=gn_text.replace(gn_anchor,gn_anchor+'\n    "'+SEARCH_DRAWABLE+'",',1)
    p=root/RES_GNI
    old=p.read_text()
    anchor='  "java/res/values/raws_main_settings_palette.xml",'
    if old.count(anchor)!=1:raise ValueError('Unexpected chrome resources list')
    result[p]=old.replace(anchor,anchor+'\n'+'\n'.join(f'  "java/res/{r}",' for r in sorted(new)),1)
    for path,data in result.items():
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(data)
    return notes
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('src',type=Path)
    a=parser.parse_args()
    print(json.dumps(stage(a.src),indent=2))
