#!/usr/bin/env python3
"""Retarget only exact #2017 About row in identical M159 upstream XML."""
import argparse, hashlib, json, re, xml.etree.ElementTree as ET
from pathlib import Path
REL='chrome/android/java/res/xml/about_chrome_preferences.xml'
STOCK='10823ce999835f561b22d5519b6cf8cae14b782d9cb5115073aab24f036e103d'
MERGED_2017='289a66df57ac176671b3e597524970d0644c81ceda377f972427cb3185815963'
ANCHOR=b'    <org.chromium.chrome.browser.about_settings.AboutChromePreferenceOSVersion'
ANDROID='{http://schemas.android.com/apk/res/android}'
KEY='sandium_build_number'
PRODUCT='5b15a87df6afb4fdbbe5482f4f9fdc461911e91c'
TARGET='d5259508ce2741a8a95a777bc5322901f84ffbf2'

def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def entry(number):
    need(isinstance(number,str) and re.fullmatch(r'[1-9][0-9]{0,9}',number),'invalid actual pipeline number')
    return (b'    <Preference\n'
            b'        android:key="sandium_build_number"\n'
            b'        android:title="Build number"\n'
            b'        android:summary="Build #'+number.encode('ascii')+b'"\n'
            b'        android:selectable="false" />\n')
def verify(raw,number):
    row=entry(number);need(raw.count(row)==1,'wrong exact About build row')
    stock=raw.replace(row,b'',1)
    need(sha(stock)==STOCK and stock.count(ANCHOR)==1 and stock.replace(ANCHOR,row+ANCHOR,1)==raw,'exact M159 About inverse/reapply failed')
    t=ET.fromstring(raw);need(t.tag=='PreferenceScreen' and [v.get(ANDROID+'key') for v in t]==['application_version',KEY,'os_version','legal_information'],'wrong exact About roster')
    need(t[1].get(ANDROID+'summary')=='Build #'+number and t[1].get(ANDROID+'selectable')=='false','wrong About summary/action')
    return stock
def transform(raw,number):
    need(sha(raw)==MERGED_2017,'wrong exact merged #2017 About preimage')
    stock=verify(raw,'2017');post=stock.replace(ANCHOR,entry(number)+ANCHOR,1)
    need(verify(post,number)==stock,'wrong regenerated About row')
    return post
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--admission',type=Path,required=True);p.add_argument('--pipeline-number',required=True);p.add_argument('--verify',action='store_true');a=p.parse_args()
    admit=json.loads(a.admission.read_bytes());need(admit['approved'] is True and admit['product_parent']==PRODUCT and admit['chromium']==TARGET and admit['about_stage']['merged_pre_sha256']==MERGED_2017,'wrong About admission')
    root=a.source.resolve(strict=True);target=root/REL
    need(target.is_file() and target.resolve()==target,'unsafe About source path')
    raw=target.read_bytes()
    if a.verify:verify(raw,a.pipeline_number);post=raw
    else:post=transform(raw,a.pipeline_number);target.write_bytes(post)
    print('M159_ABOUT_PIPELINE_VERIFIED '+a.pipeline_number+' '+sha(post),flush=True)
if __name__=='__main__':main()
