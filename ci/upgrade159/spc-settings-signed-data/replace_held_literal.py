"""Exact raw JS-only transformation; outside JS literal (including all CSS) must remain byte identical."""
import hashlib,re
OLD_JS='d78aecfbfa8afac17916dbcef7994a0d21523ca8dfe68e5a6405086fbf0db0a1'
OLD_CSS='812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'
OLD_FULL='76df0009b07ea2dac3dc4abf93160f59eec58f761a559fa4f041f9587fcb420d'
def sha(b):return hashlib.sha256(b).hexdigest()
def transform(raw,new):
    pat=rb'R"SANDIUMCLEANJS\((.*?)\)SANDIUMCLEANJS"';js=list(re.finditer(pat,raw,re.S));assert len(js)==1 and sha(js[0][1])==OLD_JS
    css=list(re.finditer(rb'  static constexpr char kCleanupCss([0-9]+)\[\] = R"SANDIUMCLEANCSS\((.*?)\)SANDIUMCLEANCSS";\n',raw,re.S));assert [int(m[1]) for m in css]==list(range(11)) and sha(b'0123456789abcdef0123456789abcdef'.join(m[2] for m in css))==OLD_CSS
    assert b')SANDIUMCLEANJS"' not in new and b'R"SANDIUMCLEANJS(' not in new and new!=js[0][1]
    a,z=js[0].span(1);post=raw[:a]+new+raw[z:];after=list(re.finditer(pat,post,re.S));assert len(after)==1 and after[0][1]==new
    aa,zz=after[0].span(1);assert post[:aa]+js[0][1]+post[zz:]==raw
    return post
