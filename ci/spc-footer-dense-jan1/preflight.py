import argparse,hashlib,json,os,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parent.parent
p=argparse.ArgumentParser();p.add_argument('--mask',type=int,required=True);a=p.parse_args()
idx=int(os.environ.get('CIRCLE_NODE_INDEX','-1'));n=int(os.environ.get('CIRCLE_NODE_TOTAL','-1'))
out=R/'spc-dense-footer-report'/f'mask-{a.mask}-shard-{idx}';out.mkdir(parents=True,exist_ok=True)
receipt={'schema':'spc-dense-independent-preflight-v1','mask':a.mask,'shard':idx,'shards':n,'pass':False,'native_or_apk_build':False,'signing':False,'public_site_test':False}
def git(*a):return subprocess.check_output(['git','-C',str(R),*a],text=True,timeout=20).strip()
try:
 parent='946276f085243d7359ab00d788a741b70522bd3e';tree='7dac86b73e799bc322384f73807ffc15c51c09e2';branch='experiment/sandium-spc-independent-generic-src-jan1';head=git('rev-parse','HEAD')
 receipt.update(head=head,parent=parent,parent_tree=tree,branch=branch)
 assert git('rev-parse',parent+'^{tree}')==tree
 assert head==os.environ['CIRCLE_SHA1'] and git('rev-list','--parents','-n','1',head).split()==[head,parent] and os.environ['CIRCLE_BRANCH']==branch
 assert a.mask in (0,510) and n==4 and 0<=idx<n
 m=json.loads((D/'inputs.json').read_text());assert m=={'candidate.js': '5c802db6b373a3a684c92ea10063179d9a45d6ccacbf658a9d1fcf0ce6c2e65e', 'source-freeze.json': 'c09fbe86b1069d669d52b6f1d3f62bad7624a93ea05b9801a46e3ae926f0773a', 'base.js': '830a2411c00a41ee308e79688cbecc3dffe77ee01b74d12881d845adf2c6d2a2', 'master_engine.css': '812e1e208b653e98b4c7232213db98c3545dbc18556b7a1671f29f190dda2291', 'requirements.txt': '91db9ab49c8e30fc20558385e3b019eadd8ece1170892abd4414b1a13b5c747f', 'footer-cases-v3.json': 'a6bcb36ce64351780b6f68420696b0db9c2ec0bbed43d700ca08eb22e87e97be', 'run_dense_footer.py': '92f8d3a25b20a9bdb8041f64d2aa11cda54f4cd1d493ece4a6f8a2ce0a524ab5'}
 for name,h in m.items():assert hashlib.sha256((D/name).read_bytes()).hexdigest()==h,name
 assert set(m)=={f.name for f in D.iterdir() if f.is_file()}-{'inputs.json','preflight.py'}
 f=json.loads((D/'footer-cases-v3.json').read_text());assert len(f['cases'])==8 and f['viewports']==[[390,800],[900,900]]
 assert all(hashlib.sha256(c['html'].encode()).hexdigest()==c['html_sha256'] for c in f['cases'])
 assert f['cases'][0]['expected_shape']=={'total_descendant_nodes':336,'whitespace_only':178,'meaningful_nodes':158,'real_links':36,'whitespace_codepoints':4450}
 assert git('rev-parse','HEAD:.circleci/config.yml')=='785d24d5071c8efdcd13f2e08d15c09c267b5d98'
 need={'M\t.circleci/config.yml'}|{'A\tci/spc-footer-dense-jan1/'+k for k in list(m)+['inputs.json','preflight.py']}
 actual=set(git('diff','--name-status',parent,head).splitlines());assert actual==need,(actual-need,need-actual)
 receipt.update(inputs=m,delta=sorted(actual),expected_pages=4)
 receipt['pass']=True
except Exception as e:receipt['error']=repr(e);raise
finally:(out/'preflight.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
