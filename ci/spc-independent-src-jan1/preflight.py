import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parent.parent
p=argparse.ArgumentParser();p.add_argument('--mask',type=int,required=True);a=p.parse_args()
index=int(os.environ.get('CIRCLE_NODE_INDEX','-1'));total=int(os.environ.get('CIRCLE_NODE_TOTAL','-1'))
out=R/'spc-independent-src-report'/f'mask-{a.mask}-shard-{index}';out.mkdir(parents=True,exist_ok=True)
receipt={'schema':'spc-independent-owned-src-preflight-v1','mask':a.mask,'shard':index,'shards':total,'native_or_apk_build':False,'signing':False,'public_site_test':False,'pass':False}
def git(*a):return subprocess.check_output(['git','-C',str(R),*a],text=True,timeout=20).strip()
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
try:
    parent='ea0a7e9bb85ab5ce8f54ce86d0fdc394a2c2cd81';tree='08c8f76788788d055dd949183b7d42ad7bbcf0a0';branch='experiment/sandium-spc-independent-generic-src-jan1'
    head=git('rev-parse','HEAD');receipt.update(head=head,parent=parent,parent_tree=tree,branch=branch)
    assert git('rev-parse',parent+'^{tree}')==tree
    assert head==os.environ['CIRCLE_SHA1'] and git('rev-list','--parents','-n','1',head).split()==[head,parent] and os.environ['CIRCLE_BRANCH']==branch
    assert a.mask in (0,510) and total==4 and 0<=index<total
    m=json.loads((D/'inputs.json').read_bytes());assert set(m)=={x.name for x in D.iterdir() if x.is_file()}-{'inputs.json','preflight.py'}
    for n,h in m.items():assert sha(D/n)==h,n
    pins={'frozen-cases.json':'56f8f4335e0f2f79025c0c923bc40c82665c2b3674469cc8dd9fafbd83af29a1','old.js':'30023210957a6d2d77dbae7c37072d6221e75e0bef455ca21d03578381cde365','candidate.js':'3f0b5ab943fd60a05440951b6aa72ebc9d15a58319b4d0c61b18c533c52767f4','master_engine.css':'812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291'}
    assert all(m[k]==v for k,v in pins.items())
    f=json.loads((D/'frozen-cases.json').read_bytes());assert f['viewports']==[[390,800],[900,900]] and len(f['cases'])==34
    assert all(hashlib.sha256(c['html'].encode()).hexdigest()==c['html_sha256'] for c in f['cases'])
    totals={}
    for c in f['cases']:totals[c['expected']+'/'+c['gate']]=totals.get(c['expected']+'/'+c['gate'],0)+1
    assert totals=={'hide/required':8,'keep/required':17,'hide/extension':7,'defloat/extension':2}
    assert git('rev-parse','HEAD:.circleci/config.yml')=='ac934f053378eef1c578a4198b360625f8b53bc8'
    expected={'M\t.circleci/config.yml'}|{'A\tci/spc-independent-src-jan1/'+x for x in set(m)|{'inputs.json','preflight.py'}}
    actual=set(git('diff','--name-status',parent,head).splitlines());assert actual==expected,(actual-expected,expected-actual)
    receipt.update(inputs=m,delta=sorted(actual),fixture_counts=totals,expected_pages=17);receipt['pass']=True
except Exception as e:
    receipt['error']=repr(e);raise
finally:
    (out/'preflight.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
