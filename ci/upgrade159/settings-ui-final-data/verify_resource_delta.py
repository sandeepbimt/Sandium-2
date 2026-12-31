#!/usr/bin/env python3
"""Conservative compiled Android resource identity comparison; unknown changes reject."""
import hashlib,re,subprocess,zipfile
def need(ok,msg):
    if not ok: raise ValueError(msg)
def digest(raw):return hashlib.sha256(raw).hexdigest()
HEADER=re.compile(r'^\s*resource (0x[0-9a-fA-F]{8}) (\S+)(.*)$')
FILE=re.compile(r'\(file\)\s+(res/\S+)')
ID=re.compile(r'(?<=[@?])0x[0-9a-fA-F]{8}|(?<=\()0x[0-9a-fA-F]{8}(?=\))')
def parse(text):
    rows={}; ids={}; current=None
    for line in text.splitlines():
        m=HEADER.match(line)
        if m:
            ident,key,tail=m.groups();key=key.split(':')[-1]
            need('/' in key and '0_resource_name_obfuscated' not in key and key not in rows and ident.lower() not in ids,'duplicate/unknown or collapsed resource identity')
            ids[ident.lower()]=key;rows[key]=[tail.strip()];current=key
        elif current is not None:
            # Structural aapt2 package/type header isn't value payload.
            if re.match(r'^\s*(?:type |Package |Binary APK)',line):current=None
            elif line.strip():rows[current].append(line.strip())
    need(rows,'empty resource dump')
    return rows,ids
def norm(text,ids):
    return ID.sub(lambda m:ids.get(m.group().lower(),m.group()),text)
def xmltree(aapt,apk,n,ids):
    raw=subprocess.check_output([str(aapt),'dump','xmltree','--file',n,str(apk)],text=True,timeout=60)
    return norm(raw,ids)
def verify(aapt,baseline,candidate,allowed,about_key='xml/about_chrome_preferences',resource_only=False):
    source,si=parse(subprocess.check_output([str(aapt),'dump','resources',str(baseline)],text=True,timeout=180))
    target,ti=parse(subprocess.check_output([str(aapt),'dump','resources',str(candidate)],text=True,timeout=180))
    allowed=set(allowed)|{about_key}
    need(set(source)^set(target)<=allowed,'unreviewed resource identity added/removed: '+repr(sorted((set(source)^set(target))-allowed)))
    reviewed_files=set(); old_files=set(); new_files=set()
    normalized_changes=[]; raw_changes=[]
    with zipfile.ZipFile(baseline) as a,zipfile.ZipFile(candidate) as b:
        need(len(a.namelist())==len(set(a.namelist())) and len(b.namelist())==len(set(b.namelist())),'duplicate APK entry')
        def normalize(rows,ids):
            return [FILE.sub('(file) <logical-file>',norm(x,ids)) for x in rows]
        for key in sorted(set(source)|set(target)):
            x=source.get(key,[]);y=target.get(key,[])
            xf=[m.group(1) for l in x if (m:=FILE.search(l))]
            yf=[m.group(1) for l in y if (m:=FILE.search(l))]
            old_files.update(xf);new_files.update(yf)
            if key in allowed:
                reviewed_files.update(xf+yf);continue
            need(normalize(x,si)==normalize(y,ti),'unreviewed resource value changed '+key)
            need(len(xf)==len(yf),'unreviewed resource config file roster changed '+key)
            for n,m in zip(xf,yf):
                ar,br=a.read(n),b.read(m)
                if ar!=br:
                    need(n.endswith('.xml') and m.endswith('.xml') and xmltree(aapt,baseline,n,si)==xmltree(aapt,candidate,m,ti),'unreviewed resource payload changed '+key)
                    raw_changes.append(key)
                if n!=m:normalized_changes.append(key)
        ares={n for n in a.namelist() if n.startswith('res/') and not n.endswith('/')}
        bres={n for n in b.namelist() if n.startswith('res/') and not n.endswith('/')}
        need(ares<=old_files and bres<=new_files,'unbound compiled resource file(s) in APK')
        # Non-resource entry deltas restricted independently; native bytes and
        # manifest/protected assets exact. Android signing artifacts may vary.
        aa={n for n in a.namelist() if not n.startswith(('res/','META-INF/')) and n!='resources.arsc'}
        bb={n for n in b.namelist() if not n.startswith(('res/','META-INF/')) and n!='resources.arsc'}
        need(aa==bb,'unexpected non-resource entry inventory change')
        permitted={'classes.dex','classes2.dex','assets/art-profile/baseline.prof'}
        changed=[]
        for n in sorted(aa):
            if a.read(n)!=b.read(n):
                need(n in permitted,'unexpected non-resource payload changed '+n);changed.append(n)
        if not resource_only:need({'classes.dex','classes2.dex'}&set(changed),'candidate DEX unchanged')
    return {'schema':'sandium-settings-resource-identity-delta-v1','baseline_resources':len(source),'candidate_resources':len(target),'allowed_resources':sorted(allowed),'relocated_files':normalized_changes,'unmodified_xml_reencoded':raw_changes,'nonresource_changed':changed,'native_and_protected_assets_identical':True}
