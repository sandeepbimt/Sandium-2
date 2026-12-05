"""Validate that the signed product APK actually contains the reviewed uBlock bundle."""
import argparse, hashlib, json
from pathlib import Path
import zipfile

def require(test, reason):
    if not test:
        raise ValueError(reason)

def verify(apk, pin):
    with zipfile.ZipFile(apk) as z:
        require(z.namelist().count('AndroidManifest.xml')==1, 'Not an unambiguous APK')
        asset='assets/sandium/ublock_origin.crx'
        require(z.namelist().count(asset)==1, 'APK does not contain exactly one bundled uBlock CRX')
        info=z.getinfo(asset)
        require(info.compress_type==zipfile.ZIP_STORED,'Bundled CRX must be a stored APK asset')
        require(info.file_size==pin['size'],'Bundled CRX size does not match the official release')
        require(hashlib.sha256(z.read(info)).hexdigest()==pin['sha256'],
                'Bundled CRX bytes differ from the reviewed official release')
        for basename in ('LICENSE-uBlock-Origin.txt','NOTICE-uBlock-Origin.txt'):
            name='assets/sandium/'+basename
            require(z.namelist().count(name)==1,'Missing or duplicate notice: '+basename)
        notice=z.read('assets/sandium/NOTICE-uBlock-Origin.txt')
        require(pin['version'].encode() in notice and pin['source_commit'].encode() in notice,
                'Source notice does not identify the actual bundled release')
        require(b'GNU GENERAL PUBLIC LICENSE' in z.read('assets/sandium/LICENSE-uBlock-Origin.txt'),
                'Missing upstream license text')
    print('APK_BUNDLED_UBLOCK_VERIFIED='+pin['version'],flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('apk',type=Path)
    a.add_argument('pin',type=Path)
    args=a.parse_args()
    verify(args.apk,json.loads(args.pin.read_text()))
