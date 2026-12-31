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
# Reviewed #2128 actual AXML comparison. Reference-only relocation of exactly
# seven android:label values; never permit arbitrary offsets or changed tokens.
MANIFEST_OLD='90749fecf412285cd8a670c89a475b887b7ac2e1d2f6f6a53a0cea28f29b23c7'
MANIFEST_NEW='eff835f13bd5d2cb4fbdab0f57d9882c1d60cf686c3cb863b446ab79968942e7'
LABEL_RELOCS={
81128:(0x7f141687,0x7f141697,'string/title_activity_qr_code_capture'),
81568:(0x7f141409,0x7f141419,'string/settings'),
81728:(0x7f141588,0x7f141598,'string/storage_management_activity_label'),
84028:(0x7f14173a,0x7f14174a,'string/webapp_activity_title'),
84608:(0x7f14173a,0x7f14174a,'string/webapp_activity_title'),
84748:(0x7f14173a,0x7f14174a,'string/webapp_activity_title'),
90128:(0x7f1413cd,0x7f1413dd,'string/search_widget_title')}
def typed_references(raw):
    import struct
    def unpack(fmt,off):
        need(0<=off and off+struct.calcsize(fmt)<=len(raw),'AXML read outside data');return struct.unpack_from(fmt,raw,off)
    typ,hdr,size=unpack('<HHI',0)
    need(typ==0x0003 and hdr==8 and size==len(raw),'not exact binary XML root')
    references={};pos=hdr;resmap=None
    while pos<size:
        typ,hdr,span=unpack('<HHI',pos)
        need(hdr>=8 and span>=hdr and pos+span<=size and span%4==0,'bad binary XML chunk')
        if typ==0x0180:
            need(resmap is None and hdr==8,'bad binary XML resource map')
            resmap=unpack('<'+'I'*((span-hdr)//4),pos+hdr)
        elif typ==0x0102:
            need(hdr==16 and span>=36 and resmap is not None,'bad start-element header')
            ns,name,start,attrsize,count,ididx,classidx,styleidx=unpack('<IIHHHHHH',pos+hdr)
            need(start==20 and attrsize==20 and hdr+start+count*attrsize<=span,'bad XML attribute records')
            for i in range(count):
                q=pos+hdr+start+i*attrsize
                ans,aname,araw,vsize,res0,vtype,value=unpack('<IIIHBBI',q)
                need(vsize==8 and res0==0,'bad typed XML attribute')
                if vtype==0x01:
                    aid=resmap[aname] if aname<len(resmap) else None
                    references[q+16]=(value,aid)
        else:
            need(typ in (0x0001,0x0100,0x0101,0x0103,0x0104),'unknown binary XML chunk')
        pos+=span
    need(pos==size,'binary XML chunk roster incomplete')
    return references
def semantic_reference_equivalence(old,new,old_ids,new_ids,old_rows,new_rows):
    import struct
    need(len(old)==len(new),'manifest byte length changed')
    before=typed_references(old);after=typed_references(new)
    need(set(before)==set(after),'typed XML reference locations changed')
    reconstructed=bytearray(old);proof=[]
    for off,(av,aid) in sorted(before.items()):
        bv,bid=after[off]
        need(aid==bid,'manifest attribute ID changed')
        if av>>24==0x7f or bv>>24==0x7f:
            logical=old_ids.get(f'0x{av:08x}')
            need(isinstance(logical,str) and new_ids.get(f'0x{bv:08x}')==logical,'manifest typed reference logical target changed')
            def rows(table,ids):
                return [FILE.sub('(file) <logical-file>',norm(x,ids)) for x in table[logical]]
            need(rows(old_rows,old_ids)==rows(new_rows,new_ids),'manifest referenced resource value changed')
        if av==bv:continue
        need(aid==0x01010001,'manifest relocation not android:label typed reference')
        name=old_ids.get(f'0x{av:08x}')
        need(isinstance(name,str) and name.startswith('string/') and new_ids.get(f'0x{bv:08x}')==name and old_rows[name]==new_rows[name],'manifest label logical target/value changed')
        struct.pack_into('<I',reconstructed,off,bv)
        proof.append({'offset':off,'attribute':'android:label','old_id':f'0x{av:08x}','new_id':f'0x{bv:08x}','logical_resource':name})
    need(bytes(reconstructed)==new,'non-reference manifest byte changed')
    return {'schema':'sandium-manifest-exact-resource-reference-relocation-v1','old_sha256':digest(old),'new_sha256':digest(new),'typed_reference_relocations':proof,'all_other_bytes_identical':True,'typed_reference_count':len(before),'local_typed_reference_count':sum(v>>24==0x7f for v,aid in before.values())}
def manifest_reference_equivalence(old,new,old_ids,new_ids,old_rows,new_rows):
    need(digest(old)==MANIFEST_OLD and digest(new)==MANIFEST_NEW and len(old)==len(new)==108564,'unexpected settings-only manifest bytes; review required')
    result=semantic_reference_equivalence(old,new,old_ids,new_ids,old_rows,new_rows)
    actual={x['offset']:(int(x['old_id'],16),int(x['new_id'],16),x['logical_resource']) for x in result['typed_reference_relocations']}
    need(actual==LABEL_RELOCS,'settings-only manifest label relocation roster changed')
    return result

def xml_reference_equivalence(old,new,old_ids,new_ids):
    """Exact binary XML re-link proof, no other bytes may change."""
    import struct
    need(len(old)==len(new),'XML binary length changed')
    before=typed_references(old);after=typed_references(new)
    need(set(before)==set(after),'XML reference locations changed')
    reconstruct=bytearray(old);relocs=[]
    for off,(av,aid) in sorted(before.items()):
        bv,bid=after[off]
        need(aid==bid,'XML attribute identity changed')
        if av>>24==0x7f or bv>>24==0x7f:
            name=old_ids.get(f'0x{av:08x}')
            need(isinstance(name,str) and new_ids.get(f'0x{bv:08x}')==name,'XML reference logical target changed')
        if av==bv:continue
        need(av>>24==bv>>24==0x7f,'XML reference outside linked package changed')
        struct.pack_into('<I',reconstruct,off,bv)
        relocs.append({'offset':off,'attribute_id':aid,'old_id':f'0x{av:08x}','new_id':f'0x{bv:08x}','logical_resource':name})
    need(bytes(reconstruct)==new,'XML non-reference bytes changed')
    return {'old_sha256':digest(old),'new_sha256':digest(new),'typed_reference_relocations':relocs,'all_other_bytes_identical':True}
def verify(aapt,baseline,candidate,allowed,about_key='xml/about_chrome_preferences',resource_only=False):
    source,si=parse(subprocess.check_output([str(aapt),'dump','resources',str(baseline)],text=True,timeout=180))
    target,ti=parse(subprocess.check_output([str(aapt),'dump','resources',str(candidate)],text=True,timeout=180))
    allowed=set(allowed)|{about_key}
    need(set(source)^set(target)<=allowed,'unreviewed resource identity added/removed: '+repr(sorted((set(source)^set(target))-allowed)))
    reviewed_files=set(); old_files=set(); new_files=set()
    normalized_changes=[]; raw_changes=[]; xml_proofs=[]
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
                    need(n.endswith('.xml') and m.endswith('.xml'),'unreviewed non-XML resource payload changed '+key)
                    evidence=xml_reference_equivalence(ar,br,si,ti)
                    xml_proofs.append(dict(evidence,logical_resource=key,old_path=n,new_path=m))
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
        manifest_proof=None
        if resource_only:
            need('AndroidManifest.xml' in aa,'named conversion lacks manifest')
            manifest_proof=semantic_reference_equivalence(a.read('AndroidManifest.xml'),b.read('AndroidManifest.xml'),si,ti,source,target)
            need(xmltree(aapt,baseline,'AndroidManifest.xml',si)==xmltree(aapt,candidate,'AndroidManifest.xml',ti),'normalized full manifest XML tree changed')
            permitted.add('AndroidManifest.xml')
        changed=[]
        for n in sorted(aa):
            if a.read(n)!=b.read(n):
                need(n in permitted,'unexpected non-resource payload changed '+n);changed.append(n)
        if not resource_only:need({'classes.dex','classes2.dex'}&set(changed),'candidate DEX unchanged')
    return {'schema':'sandium-settings-resource-identity-delta-v1','baseline_resources':len(source),'candidate_resources':len(target),'allowed_resources':sorted(allowed),'relocated_files':normalized_changes,'unmodified_xml_reencoded':raw_changes,'unmodified_xml_reference_proofs':xml_proofs,'nonresource_changed':changed,'native_and_protected_assets_identical':True,'manifest_reference_proof':manifest_proof}
def parse_emitted_ids(text,package):
    """Actual aapt2 --emit-ids output. Every row uniquely binds Android name/ID."""
    rows={};ids={}
    for line in text.splitlines():
        if not line.strip():continue
        m=re.fullmatch(r'([^:\s]+):([^/\s]+)/([^\s=]+)\s*=\s*(0x[0-9a-fA-F]{8})',line.strip())
        need(m is not None,'invalid actual emitted resource ID row')
        pkg,kind,name,rid=m.groups();rid=rid.lower();key=kind+'/'+name
        need(pkg==package and rid.startswith('0x7f') and key not in rows and rid not in ids,'ambiguous or foreign emitted resource ID')
        rows[key]=rid;ids[rid]=key
    need(rows,'empty actual emitted resource ID map')
    return rows
def parse_java_rtxt(text):
    rows={};ids={}
    for line in text.splitlines():
        if not line.strip():continue
        m=re.fullmatch(r'int (\S+) (\S+) (0x[0-9a-fA-F]{8})',line)
        if not m:
            # Styleable arrays/indices are not actual Android resource IDs.
            if re.fullmatch(r'int(?:\[\])? styleable .+',line):continue
            raise ValueError('unknown R.txt row')
        kind,name,rid=m.groups()
        if kind=='styleable':continue
        key=kind+'/'+name;rid=rid.lower()
        need(rid.startswith('0x7f') and key not in rows and rid not in ids,'ambiguous or foreign R.txt Java resource ID')
        rows[key]=rid;ids[rid]=key
    need(rows,'empty actual Java R.txt map')
    return rows
def linked_symbol_proof(table_text,emitted_text,rtxt_text):
    packages=re.findall(r'(?m)^Package name=([^\s]+) id=7f\s*$',table_text)
    need(len(packages)==1,'ambiguous linked named package')
    _,named=parse(table_text);emitted=parse_emitted_ids(emitted_text,packages[0]);java=parse_java_rtxt(rtxt_text)
    need(all(emitted.get(name)==rid for rid,name in named.items()),'named linked resource absent or mismatched in actual emitted ID map')
    # Java's canonical style-dot replacement plus the two actual Android
    # credential string names with dots witnessed in the authenticated
    # emitted ID table/R.txt. No other dotted strings may be normalized.
    credential_java_names={
        'string/android.credentials.TYPE_PASSWORD_CREDENTIAL',
        'string/androidx.credentials.TYPE_PUBLIC_KEY_CREDENTIAL',
    }
    def java_resource_name(name):
        return name.replace('.','_') if name.startswith('style/') or name in credential_java_names else name
    normalized={}
    for name,rid in emitted.items():
        j=java_resource_name(name)
        need(j not in normalized,'ambiguous emitted name after Java normalization')
        normalized[j]=rid
    need(all(normalized.get(j)==rid for j,rid in java.items()),'Java R.txt ID not uniquely bound to emitted actual resource')
    # AAPT internal drawable names lack Java fields. They are nevertheless
    # required to be individually present in the real emitted ID map above;
    # no blanket bypass. No ordinary named identity may omit Java binding.
    generated=[]
    for rid,name in named.items():
        j=java_resource_name(name)
        if j in java:
            need(java[j]==rid,'named linked resource Java R.txt ID mismatch')
        else:
            need(name.startswith('drawable/$') and rid not in java.values(),'ordinary or ambiguous named resource missing Java R.txt identity')
            generated.append({'name':name,'id':rid})
    return {'package':packages[0],'named_count':len(named),'emitted_count':len(emitted),'java_count':len(java),'generated_named_count':len(generated),'generated_named_ids':generated,'named_table_sha256':digest(table_text.encode()),'emitted_ids_sha256':digest(emitted_text.encode()),'java_rtxt_sha256':digest(rtxt_text.encode())}
