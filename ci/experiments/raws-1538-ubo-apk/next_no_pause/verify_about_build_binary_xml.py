"""Verify the signed APK's exact About preference XML despite optimized resource filenames."""
import argparse, pathlib, struct, zipfile, re
U16=lambda b,p:struct.unpack_from("<H",b,p)[0]
U32=lambda b,p:struct.unpack_from("<I",b,p)[0]
NO=0xffffffff
ANDROID="http://schemas.android.com/apk/res/android"
def need(x,m):
    if not x: raise ValueError(m)
def chunk(b,o):
    need(o+8<=len(b),"truncated AXML chunk")
    t,h,n=struct.unpack_from("<HHI",b,o)
    need(8<=h<=n and o+n<=len(b),"invalid AXML chunk")
    return t,h,n
def string_pool(b,o,h,n):
    need(h>=28,"short string pool")
    count,styles,flags,strings,style=struct.unpack_from("<IIIII",b,o+8)
    need(count<3000 and h+4*(count+styles)<=strings<n,"invalid string pool")
    utf8=bool(flags&0x100)
    def length8(p):
        a=b[p];return (((a&127)<<8)|b[p+1],p+2) if a&128 else (a,p+1)
    def length16(p):
        a=U16(b,p);return (((a&32767)<<16)|U16(b,p+2),p+4) if a&32768 else (a,p+2)
    result=[]
    for i in range(count):
        p=o+strings+U32(b,o+h+4*i)
        need(o+strings<=p<o+n,"string outside pool")
        if utf8:
            _,p=length8(p);size,p=length8(p);end=p+size
            need(end<o+n and b[end]==0,"bad utf8 terminator");result.append(b[p:end].decode("utf-8"))
        else:
            size,p=length16(p);end=p+size*2
            need(end+2<=o+n and b[end:end+2]==b"\0\0","bad utf16 terminator");result.append(b[p:end].decode("utf-16le"))
    return result
def parse(b):
    t,h,n=chunk(b,0);need(t==3 and h==8 and n==len(b),"not complete AXML")
    o=h;strings=None;stack=[];rows=[]
    def get(i):
        if i==NO:return None
        need(strings is not None and i<len(strings),"bad string index")
        return strings[i]
    while o<n:
        t,h,size=chunk(b,o)
        if t==1:
            need(strings is None,"duplicate string pool");strings=string_pool(b,o,h,size)
        elif t==0x0102:
            need(h==16 and size>=36 and strings is not None,"unexpected start element format")
            e=o+h;name=get(U32(b,e+4));start,asz,cnt=struct.unpack_from("<HHH",b,e+8)
            need(asz==20 and cnt<100 and e+start+asz*cnt<=o+size,"attribute bounds")
            attrs={}
            for i in range(cnt):
                p=e+start+i*asz;ns,key,raw=struct.unpack_from("<III",b,p);typ=b[p+15];data=U32(b,p+16)
                k=(get(ns),get(key));need(k not in attrs,"duplicate attribute")
                attrs[k]=dict(raw=get(raw),type=typ,value=get(data) if typ==3 else data)
            if not stack: need(name=="PreferenceScreen","not About preference root")
            elif len(stack)==1:rows.append((name,attrs))
            stack.append(name)
        elif t==0x0103:
            need(h==16 and size>=24 and stack and stack.pop()==get(U32(b,o+h+4)),"element stack mismatch")
        o+=size
    need(not stack and strings is not None and o==n,"incomplete AXML")
    return rows
def attr(attrs,key):
    hits=[v for (ns,k),v in attrs.items() if k==key and ns in (None,ANDROID)]
    need(len(hits)==1,"missing/ambiguous Android attribute "+key)
    return hits[0]
def text(attrs,key):
    v=attr(attrs,key);need(v is not None and v["type"]==3,"expected typed string attribute "+key)
    return v["value"]
def locate(apk,number=None):
    hits=[]
    with zipfile.ZipFile(apk) as z:
        for i in z.infolist():
            if not (i.filename.startswith("res/") and i.filename.endswith(".xml") and 8<=i.file_size<=200000):continue
            b=z.read(i)
            if b[:4]==b"\x03\x00\x08\x00" and all(x.encode() in b or x.encode("utf-16le") in b for x in ("application_version","os_version","legal_information")):hits.append((i.filename,b))
    need(len(hits)==1,"About XML absent or ambiguous")
    name,b=hits[0];rows=parse(b);keys=[text(a,"key") for _,a in rows]
    if number is None:need(keys==["application_version","os_version","legal_information"],"baseline About entries changed")
    else:
        need(re.fullmatch("[1-9][0-9]{0,9}",number)!=None,"invalid pipeline id")
        need(keys==["application_version","sandium_build_number","os_version","legal_information"],"exact About row roster changed")
        tag,a=rows[1];need(tag=="Preference" and text(a,"title")=="Build number" and text(a,"summary")=="Build #"+number,"wrong compiled About build label")
        v=attr(a,"selectable");need(v and v["type"]==0x12 and v["value"]==0,"row must be non-selectable")
    return name,keys
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--apk",required=True,type=pathlib.Path);p.add_argument("--pipeline-number");p.add_argument("--baseline",action="store_true");a=p.parse_args();need(a.baseline != bool(a.pipeline_number),"choose exactly baseline or candidate validation")
    print("ABOUT_APK_XML_VERIFIED",locate(a.apk,a.pipeline_number))

