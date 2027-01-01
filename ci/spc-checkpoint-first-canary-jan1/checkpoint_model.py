"""Local deterministic dummy checkpoint-first fault injection; no CI, Chromium, APK or signing."""
import hashlib,json,pathlib,shutil,tempfile,unittest
P=pathlib.Path
CHECKOUT='dummy-current-checkout-v1'; PRODUCER='dummy-native-java-producer-v1'
NATIVE=('native/libchrome.so','native/libchrome.unstripped.so')
JAVA=('java/chrome_public_apk.r8dex.jar','java/ChromePublic.apk.mapping','java/final_dex.keepradius.html','java/chrome_public_apk.shrunk.proto.ap_','java/chrome_public_apk.shrunk.proto.ap_.log','java/final_dex.tracerefs.json')
ROSTER=NATIVE+JAVA

def raw(obj):return (json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(p.read_bytes())
def put(p,obj):
    if p.exists() or p.is_symlink():raise ValueError('stale output')
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw(obj))
def get(p):return json.loads(p.read_bytes())
def require(cond,msg):
    if not cond:raise ValueError(msg)

def compile_and_capture(workspace,ledger,checkout=CHECKOUT,producer=PRODUCER):
    # Only the producer can increment compile count. Its outputs are tiny dummy bytes.
    workspace.mkdir();ledger.append('compile')
    for name in ROSTER:
        p=workspace/name;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(('dummy-compiler-v1:'+checkout+':'+name+'\n').encode())
    manifest={'schema':'dummy-checkpoint-v1','checkout':checkout,'producer':producer,'files':{n:{'sha256':sha(workspace/n),'size':(workspace/n).stat().st_size} for n in ROSTER}}
    put(workspace/'manifest.json',manifest)
    return sha(workspace/'manifest.json')

def attach(immutable,target):
    # Models fresh execution state. No shared live files or prior state.
    require(not target.exists(),'fresh attachment required');shutil.copytree(immutable,target)
    return target

def verify_checkpoint(ws,manifest_sha,checkout=CHECKOUT,producer=PRODUCER):
    mf=ws/'manifest.json';require(mf.is_file() and not mf.is_symlink() and sha(mf)==manifest_sha,'manifest identity')
    m=get(mf);require(m['schema']=='dummy-checkpoint-v1' and m['checkout']==checkout and m['producer']==producer,'checkout/producer identity')
    require(set(m['files'])==set(ROSTER),'incomplete/extra output manifest')
    actual={p.relative_to(ws).as_posix() for p in ws.rglob('*') if p.is_file() or p.is_symlink()}
    require(actual==set(ROSTER)|{'manifest.json'},'checkpoint file roster')
    for n in ROSTER:
        p=ws/n;require(p.is_file() and not p.is_symlink() and p.stat().st_size==m['files'][n]['size'] and sha(p)==m['files'][n]['sha256'],'altered output '+n)
    return m

def java_identity(m):return digest(raw({n:m['files'][n] for n in JAVA}))
def validate(ws,manifest_sha,expected_java,receipt,checkout=CHECKOUT,producer=PRODUCER):
    m=verify_checkpoint(ws,manifest_sha,checkout,producer)
    actual=java_identity(m)
    require(actual==expected_java,'expected Java identity mismatch')
    result={'schema':'dummy-validation-v1','verified':True,'checkout':checkout,'producer':producer,'manifest_sha256':manifest_sha,'expected_java_sha256':expected_java,'actual_java_sha256':actual,'files':m['files']}
    put(receipt,result)
    return sha(receipt)

def package(ws,manifest_sha,expected_java,receipt,receipt_sha,output,checkout=CHECKOUT,producer=PRODUCER):
    # A filtered/absent validator never authorizes packaging based on job graph alone.
    m=verify_checkpoint(ws,manifest_sha,checkout,producer)
    require(receipt is not None and receipt.is_file() and not receipt.is_symlink() and isinstance(receipt_sha,str) and sha(receipt)==receipt_sha,'missing/stale validation receipt')
    v=get(receipt)
    require(v=={'schema':'dummy-validation-v1','verified':True,'checkout':checkout,'producer':producer,'manifest_sha256':manifest_sha,'expected_java_sha256':expected_java,'actual_java_sha256':java_identity(m),'files':m['files']} and java_identity(m)==expected_java,'validation receipt identity')
    put(output,{'schema':'dummy-package-v1','manifest_sha256':manifest_sha,'validation_sha256':receipt_sha,'files':m['files']})

class Canary(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=P(self.tmp.name)
        self.ledger=[];self.saved=self.root/'persisted';self.pin=compile_and_capture(self.saved,self.ledger)
        self.manifest=get(self.saved/'manifest.json');self.correct=java_identity(self.manifest);self.bad='0'*64
        self.output=self.root/'package.json';self.receipt=self.root/'validation.json'
        self.assertNotEqual(self.correct,self.bad)
    def fresh(self,n):return attach(self.saved,self.root/n)
    def assert_reject(self,fn,regex):
        with self.assertRaisesRegex(ValueError,regex):fn()
        self.assertFalse(self.output.exists());self.assertEqual(self.ledger,['compile'])
    def good_receipt(self,ws):return validate(ws,self.pin,self.correct,self.receipt)
    def test_failed_validation_then_fresh_readback_and_successful_retry_no_compile(self):
        first=self.fresh('validator-failed')
        self.assert_reject(lambda:validate(first,self.pin,self.bad,self.receipt),'expected Java identity mismatch')
        self.assertFalse(self.receipt.exists())
        downstream=self.fresh('independent-readback');self.assertEqual(verify_checkpoint(downstream,self.pin),self.manifest)
        self.assert_reject(lambda:package(downstream,self.pin,self.correct,self.receipt,None,self.output),'missing/stale validation receipt')
        fresh_validator=self.fresh('validator-retry');rsha=self.good_receipt(fresh_validator)
        fresh_packager=self.fresh('packager-retry');package(fresh_packager,self.pin,self.correct,self.receipt,rsha,self.output)
        self.assertEqual(get(self.output)['files'],self.manifest['files']);self.assertEqual(self.ledger,['compile'])
        self.assertEqual(verify_checkpoint(self.saved,self.pin),self.manifest)
    def test_filtered_dependency_missing_validator(self):
        ws=self.fresh('filtered');self.assert_reject(lambda:package(ws,self.pin,self.correct,None,None,self.output),'missing/stale validation receipt')
    def test_altered_output_after_validation(self):
        rsha=self.good_receipt(self.fresh('v'));ws=self.fresh('p');(ws/JAVA[0]).write_bytes(b'changed')
        self.assert_reject(lambda:package(ws,self.pin,self.correct,self.receipt,rsha,self.output),'altered output')
    def test_wrong_checkout_and_producer(self):
        rsha=self.good_receipt(self.fresh('v'));ws=self.fresh('p')
        for kwargs in ({'checkout':'other-checkout'},{'producer':'other-producer'}):
            self.assert_reject(lambda:package(ws,self.pin,self.correct,self.receipt,rsha,self.output,**kwargs),'checkout/producer identity')
    def test_stale_manifest_and_stale_validation_receipt(self):
        rsha=self.good_receipt(self.fresh('v'));ws=self.fresh('p');m=get(ws/'manifest.json');m['producer']='old';(ws/'manifest.json').write_bytes(raw(m))
        self.assert_reject(lambda:package(ws,self.pin,self.correct,self.receipt,rsha,self.output),'manifest identity')
        ws=self.fresh('p2');v=get(self.receipt);v['manifest_sha256']='f'*64;self.receipt.write_bytes(raw(v))
        self.assert_reject(lambda:package(ws,self.pin,self.correct,self.receipt,rsha,self.output),'missing/stale validation receipt')
        # Even a rehashed stale receipt is not accepted as the current semantic receipt.
        self.assert_reject(lambda:package(ws,self.pin,self.correct,self.receipt,sha(self.receipt),self.output),'validation receipt identity')
    def test_wrong_expected_identity_even_with_valid_receipt(self):
        rsha=self.good_receipt(self.fresh('v'));ws=self.fresh('p')
        self.assert_reject(lambda:package(ws,self.pin,self.bad,self.receipt,rsha,self.output),'validation receipt identity')
    def test_missing_or_extra_payload(self):
        rsha=self.good_receipt(self.fresh('v'));ws=self.fresh('p');(ws/NATIVE[0]).unlink()
        self.assert_reject(lambda:package(ws,self.pin,self.correct,self.receipt,rsha,self.output),'checkpoint file roster')
        ws=self.fresh('p2');(ws/'unapproved').write_bytes(b'x')
        self.assert_reject(lambda:package(ws,self.pin,self.correct,self.receipt,rsha,self.output),'checkpoint file roster')

if __name__=='__main__':unittest.main(verbosity=2)
