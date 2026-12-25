"""Held Sandium build identity resource stage. No APK versionCode or Java/Dex change."""
import argparse
import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path

REL = "chrome/android/java/res/xml/about_chrome_preferences.xml"
UPSTREAM_SHA = "10823ce999835f561b22d5519b6cf8cae14b782d9cb5115073aab24f036e103d"
ANDROID = "{http://schemas.android.com/apk/res/android}"
ANCHOR = b'    <org.chromium.chrome.browser.about_settings.AboutChromePreferenceOSVersion'
KEY = "sandium_build_number"

def valid_number(value):
    if not isinstance(value, str) or re.fullmatch(r"[1-9][0-9]{0,9}", value) is None:
        raise ValueError("Expected exact CircleCI pipeline.number, not job number or arbitrary label")
    return value

def transform(raw, number):
    number = valid_number(number)
    if hashlib.sha256(raw).hexdigest() != UPSTREAM_SHA:
        raise ValueError("Exact upstream About preferences preimage drift; review actual staged XML before applying")
    if raw.count(ANCHOR) != 1:
        raise ValueError("Expected unique About OS version anchor")
    tree = ET.fromstring(raw)
    if tree.tag != "PreferenceScreen" or [x.get(ANDROID+"key") for x in tree] != ["application_version", "os_version", "legal_information"]:
        raise ValueError("Unexpected About entry roster")
    entry = (b'    <Preference\n'
             b'        android:key="sandium_build_number"\n'
             b'        android:title="Build number"\n'
             b'        android:summary="Build #' + number.encode("ascii") + b'"\n'
             b'        android:selectable="false" />\n')
    post = raw.replace(ANCHOR, entry + ANCHOR, 1)
    result = ET.fromstring(post)
    if [x.get(ANDROID+"key") for x in result] != ["application_version", KEY, "os_version", "legal_information"]:
        raise ValueError("About row roster changed")
    assert result[1].get(ANDROID+"summary") == "Build #"+number
    assert post.replace(entry, b"", 1) == raw
    return post

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--src", type=Path, required=True)
    p.add_argument("--pipeline-number", required=True)
    p.add_argument("--mode", choices=("check","apply","verify"), default="check")
    args=p.parse_args()
    root=args.src.resolve(strict=True)
    target=(root/REL).resolve(strict=True)
    if not target.is_relative_to(root) or target != root / REL:
        raise ValueError("Invalid About file ownership")
    raw=target.read_bytes()
    number=valid_number(args.pipeline_number)
    if args.mode=="verify":
        tree=ET.fromstring(raw)
        rows=[x for x in tree if x.get(ANDROID+"key")==KEY]
        if len(rows)!=1 or rows[0].get(ANDROID+"summary")!="Build #"+number:
            raise ValueError("About pipeline number missing or mismatched")
        print("ABOUT_BUILD_NUMBER_VERIFIED="+number)
        return
    out=transform(raw,number)
    if args.mode=="apply":
        target.write_bytes(out)
    print("ABOUT_BUILD_NUMBER_"+args.mode.upper()+"="+number+" POST_SHA256="+hashlib.sha256(out).hexdigest())

if __name__=="__main__":
    main()

