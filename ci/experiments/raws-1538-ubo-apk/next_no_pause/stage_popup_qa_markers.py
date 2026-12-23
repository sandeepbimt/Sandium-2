"""Supplemental DEX-only marker proof for exact reviewed popup postimages.
No behavior or state changes. Android Trace sections contain no profile or URL data.
"""
import argparse,hashlib
from pathlib import Path
from difflib import unified_diff
ROOT='chrome/android/java/src/org/chromium/chrome/browser/'
T={
 ROOT+'settings/RawsGlobalShieldSheet.java':(
    'b808b665144c13b18cfb867110262d990e0915a41e50db3b6676b60e2f331bf1',
    '        TextView row = mContent.findViewById(R.id.sandium_lens_popup_blocker);\n',
    '        TextView row = mContent.findViewById(R.id.sandium_lens_popup_blocker);\n'
    '        android.os.Trace.beginSection("SandiumPopupControls.LensBind");\n'
    '        android.os.Trace.endSection();\n'),
 ROOT+'settings/RawsProtectionSettings.java':(
    'fc1ce11b5ea221408ad3eac7dac0629516c1adf253a28debf492aaeecee4dad5',
    '        ChromeSwitchPreference row = findPreference("sandium_popup_blocker");\n        if (row == null) return;\n',
    '        ChromeSwitchPreference row = findPreference("sandium_popup_blocker");\n        if (row == null) return;\n'
    '        android.os.Trace.beginSection("SandiumPopupControls.GlobalBind");\n'
    '        android.os.Trace.endSection();\n'),
 ROOT+'tabmodel/TabModelJniBridge.java':(
    '5ded4ec80906c5b8fb912d9d2de9ccef97d083e43ebe882094ac466b73c34560',
    '        return createdTab == null || createdTab.isClosing() || createdTab.isDestroyed()\n'
    '                ? null : createdTab;',
    '        if (createdTab == null || createdTab.isClosing() || createdTab.isDestroyed()) {\n'
    '            return null;\n'
    '        }\n'
    '        android.os.Trace.beginSection("SandiumPopupTargetEvent.CreatedTabReturn");\n'
    '        android.os.Trace.endSection();\n'
    '        return createdTab;'),
}
def sha(b):return hashlib.sha256(b).hexdigest()
def transform(p,b):
    h,old,new=T[p]
    if sha(b)!=h:raise ValueError('Unexpected popup postimage '+p)
    t=b.decode()
    if t.count(old)!=1:raise ValueError('Ambiguous marker insertion '+p)
    return t.replace(old,new,1).encode()
def main():
    p=argparse.ArgumentParser()
    p.add_argument('src',nargs='?',type=Path);p.add_argument('--self-test',action='store_true');p.add_argument('--emit-diff',type=Path)
    a=p.parse_args()
    changes={}
    if a.self_test:
        from stage_popup_site_controls import transform as controls
        from stage_popup_event_restoration_candidate import transform as bridge
        base=Path(__file__).resolve().parent
        for i,n in enumerate(T):
            original=(base/'source-fixture'/n).read_bytes() if i<2 else (base/'popup-bridge-exact'/Path(n).name).read_bytes()
            inp=controls(n,original) if i<2 else bridge(n,original)
            changes[n]=(inp,transform(n,inp))
    else:
        if not a.src:raise ValueError('Explicit Chromium src root required')
        for n in T:
            f=a.src/n
            if not f.is_file() or f.is_symlink():raise ValueError('Unsafe '+n)
            b=f.read_bytes();changes[n]=(b,transform(n,b))
    for n,(b,out) in changes.items():print(n,sha(b),sha(out))
    if a.emit_diff:a.emit_diff.write_bytes(''.join(''.join(unified_diff(b.decode().splitlines(True),o.decode().splitlines(True),'a/'+n,'b/'+n)) for n,(b,o) in changes.items()).encode())
    if not a.self_test:
        for n,(_,out) in changes.items():(a.src/n).write_bytes(out)
    print("PASS exact 3 marker postimages; no compile or runtime yet")
if __name__=='__main__':main()
