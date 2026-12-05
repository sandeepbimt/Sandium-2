#!/usr/bin/env python3
"""Verify exact upstream Chromium release before it may enter the Sandium APK."""
import argparse, base64, hashlib, io, json, pathlib, struct, subprocess, tempfile, urllib.request, zipfile

ROOT=pathlib.Path(__file__).resolve().parent
EXT_ID='fkgkibajhfbepljeaefdnfnegdcjomkh'
PIN=json.loads((ROOT/'reviewed-release.json').read_text())
UBO_REPO='https://github.com/gorhill/uBlock'
KEY=base64.b64decode(
    'MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAsgdkJHEX8xHAytYy3Rihqn5FoU'
    '/cbPKhoorkCCsgF8HR2y2OSWGM1Ojrmnr0ebgM9WA1pl1hr1CmOH7DjgQVKRhzBjK7/Zb6'
    'RVJNPVGEQvV9CdCUwOTKsu1qQGRbjm9Z/DkYxgu6B2sLo0ZpQ/IBsmBvs+FGR4CqrWra8G'
    'ZPwn7n3FibeoxcArWiAx85N2Oyiaef2Geytoog4hS+I5Fs3ymKkEeTYM3tzeC0U5nZ010L'
    'CnlQe0cQ3UDOro8VzLosuhaxAsrPFErIOfIUfvV3sNhQJrySqgii9Xv6RWT8TI3pHL1yje'
    'vKKTxNb2VbPlTOi5MyzPowWV8hHJEOkwq2dQIDAQAB'
)
def require(test, message):
    if not test:
        raise ValueError(message)

def fields(data):
    i=0
    def varint():
        nonlocal i
        value=0
        for shift in range(0,70,7):
            require(i<len(data),'Truncated CRX protobuf')
            v=data[i]; i+=1; value|=(v&127)<<shift
            if not v&128: return value
        raise ValueError('Malformed CRX protobuf varint')
    while i<len(data):
        tag=varint()
        w=tag&7
        if w==0: value=varint()
        elif w==2:
            size=varint()
            require(i+size<=len(data),'Truncated CRX field')
            value=data[i:i+size]; i+=size
        else: raise ValueError('Unexpected CRX wire type')
        yield tag>>3,value

def one(data,num):
    seen=[v for k,v in fields(data) if k==num]
    require(len(seen)==1 and isinstance(seen[0],bytes),f'Expected one CRX field {num}')
    return seen[0]

def verify_signature(data):
    require(len(data)>12 and data[:4]==b'Cr24','Wrong CRX magic')
    fmt,size=struct.unpack('<II',data[4:12])
    require(fmt==3 and size<=131072 and 12+size<len(data),'Invalid CRX3 header')
    header=data[12:12+size]
    signed=one(header,10000)
    key_hash=hashlib.sha256(KEY).digest()[:16]
    require(one(signed,1)==key_hash,'Wrong CRX extension ID')
    require(key_hash.hex().translate(str.maketrans('0123456789abcdef','abcdefghijklmnop'))==EXT_ID,
            'Publisher key and extension ID disagree')
    signatures=[one(proof,2) for n,proof in fields(header)
                if n==2 and one(proof,1)==KEY]
    require(len(signatures)==1,'Publisher RSA proof missing or duplicated')
    archive=data[12+size:]
    payload=b'CRX3 SignedData\0'+struct.pack('<I',len(signed))+signed+archive
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)
        (p/'key.der').write_bytes(KEY)
        (p/'sig').write_bytes(signatures[0])
        subprocess.run(['openssl','dgst','-sha256','-verify',str(p/'key.der'),
                        '-keyform','DER','-signature',str(p/'sig')],input=payload,check=True,
                        stdout=subprocess.DEVNULL)
    return archive

def require_latest(fetch):
    release=fetch()
    require(not release['prerelease'] and not release['draft'], 'Not a stable published release')
    version=release['tag_name']
    require(version==PIN['version'],f'uBlock stable {version} needs a new review; reviewed version is {PIN["version"]}')
    assets=[a for a in release['assets'] if a['name']==PIN['filename']]
    require(len(assets)==1,'Expected one official signed Chromium asset')
    asset=assets[0]
    expected=f'{UBO_REPO}/releases/download/{version}/{PIN["filename"]}'
    require(asset['browser_download_url']==expected and asset['size']==PIN['size'],
            'Release asset location or size differs from reviewed pin')
    require(asset.get('digest') in (None,'sha256:'+PIN['sha256']),'Publisher digest changed')

def latest():
    url='https://api.github.com/repos/gorhill/uBlock/releases/latest'
    req=urllib.request.Request(url,headers={'Accept':'application/vnd.github+json',
        'User-Agent':'Sandium-build-release-check'})
    with urllib.request.urlopen(req,timeout=25) as response:
        return json.load(response)

def verify(file):
    data=file.read_bytes()
    require(len(data)==PIN['size'] and hashlib.sha256(data).hexdigest()==PIN['sha256'],
            'Asset differs from reviewed official release')
    archive=verify_signature(data)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        m=json.loads(z.read('manifest.json'))
        require(m['name']=='uBlock Origin' and m['version']==PIN['version']
            and m['manifest_version']==2,'Unexpected extension manifest')
        require(hashlib.sha256(z.read('manifest.json')).hexdigest()==PIN['manifest_sha256'],
                'Manifest differs from permission-reviewed file')
        require(len(z.read('LICENSE.txt'))>1000,'License text missing')
    return m

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('crx',type=pathlib.Path,nargs='?',default=ROOT/'payload'/PIN['filename'])
    a.add_argument('--offline',action='store_true',help='Local verification only; not valid for a release build.')
    args=a.parse_args()
    if not args.offline: require_latest(latest)
    m=verify(args.crx)
    print('Publisher-signed uBlock Origin '+m['version']+' verified')
