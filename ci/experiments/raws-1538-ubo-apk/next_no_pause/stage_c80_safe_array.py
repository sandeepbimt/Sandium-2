#!/usr/bin/env python3
"""Held future C80 diagnostics-only safe-array repair; not C81 daily build.
Exact #1982 source before/after/inverse. No behavior, network, or policy edits.
"""
import argparse,hashlib,json
from pathlib import Path
PRE={'net/http/sandium_owned_connection_qa.h': '21710e37c55a125b82afa32baafc78d75fea1a1ce00307789740d9719b89a723', 'content/browser/renderer_host/navigation_request.cc': '3475bbdf665c4829e5aece507b4555732d6d22cdbd995317696f977eec607c5f'}
POST={'net/http/sandium_owned_connection_qa.h': 'd8ac7fdcc9f82a6cacf8a5366fc09987cf2f84156097756e093a050f4fd53f21', 'content/browser/renderer_host/navigation_request.cc': '16545e57bb0d2cc0221b0731d4f193289b379915a61e442fafddf9cf23be6953'}
GUARDS={'net/http/http_network_transaction.cc': '62fc301240b54fa44c3d9cea4e65816963221afc1ce6265ccaffa015f98187f2', 'net/http/http_stream_pool_attempt_manager.cc': 'e2c91c362e3d34c840f0b6661c74f7a82cffd14890cc180464d896b8622e6783', 'net/dns/dns_task_results_manager.cc': '72bd4db2e5bd237188e4b5f022dadcaf7b147c6776fe102e56ae6ceec9512ba8', 'net/dns/host_resolver_dns_task.cc': 'cb919a95b458d4db4c29be14bc446f01815fcc549372fd098dec953bed8ec78b', 'net/dns/host_resolver_manager_job.cc': '57ed1f3dbeda0a66de2820d3bb7252f78deb41484bb117a90166314589e9ed9b'}
EDITS={'net/http/sandium_owned_connection_qa.h': [('#include <android/trace.h>\n#include <cstdint>', '#include <android/trace.h>\n#include <array>\n#include <cstdint>', 1), ('  State states[4];', '  std::array<State, 4> states{};', 1), ('  auto& s = r.states[slot - 1];', '  auto& s = r.states.at(slot - 1);', 2)], 'content/browser/renderer_host/navigation_request.cc': [('#include <algorithm>\n#include <memory>', '#include <algorithm>\n#include <array>\n#include <memory>', 1), ('  if (!slot || nav_id <= 0 || navigation_start.is_null() || sample.is_null())\n    return;', '  if (!slot || slot > 4 || nav_id <= 0 || navigation_start.is_null() ||\n      sample.is_null())\n    return;', 1), ('  static NavState states[4];\n  auto& state = states[slot - 1];', '  static std::array<NavState, 4> states{};\n  auto& state = states.at(slot - 1);', 1)]}

def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
 if not ok:raise ValueError(msg)
def path(root,p):
 q=root/p
 need(q.resolve(strict=True)==q and q.is_file() and not q.is_symlink() and q.is_relative_to(root),'Unsafe exact source path '+p)
 return q
def transform(p,b,reverse=False):
 need(sha(b)==(POST[p] if reverse else PRE[p]),'Exact C80 safe-array input drift '+p)
 edits=EDITS[p] if not reverse else [(c,a,n) for a,c,n in reversed(EDITS[p])]
 for a,c,n in edits:
  a=a.encode();c=c.encode()
  need(b.count(a)==n,'Unsafe-array stage anchor drift '+p)
  b=b.replace(a,c)
 need(sha(b)==(PRE[p] if reverse else POST[p]),'Exact C80 safe-array output drift '+p)
 return b
def run(root,mode):
 root=root.resolve(strict=True)
 for p,h in GUARDS.items():need(sha(path(root,p).read_bytes())==h,'C80 inherited source guard drift '+p)
 result={}
 for p in PRE:
  b=path(root,p).read_bytes()
  if mode=='verify':
   old=transform(p,b,True);need(transform(p,old)==b,'C80 safe-array forward inverse drift '+p);result[p]=b
  else:
   result[p]=transform(p,b);need(transform(p,result[p],True)==b,'C80 safe-array inverse drift '+p)
 if mode=='apply':
  for p,b in result.items():
   q=path(root,p);need(sha(q.read_bytes())==PRE[p],'Concurrent exact source drift '+p);q.write_bytes(b)
 print('SANDIUM_C80_SAFE_ARRAY_REVIEW_'+mode.upper()+'='+json.dumps({'source_pre_sha256':PRE,'source_post_sha256':POST,'unchanged_guards':GUARDS,'source_inverse_exact':True,'policy_unchanged':True,'runtime_verified':False},sort_keys=True),flush=True)
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('src',type=Path);g=parser.add_mutually_exclusive_group();g.add_argument('--check',action='store_true');g.add_argument('--verify',action='store_true');a=parser.parse_args();run(a.src,'verify' if a.verify else 'check' if a.check else 'apply')
