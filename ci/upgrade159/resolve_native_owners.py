#!/usr/bin/env python3
"""Resolve reviewed source owners to exact default ARM64 CXX edges reachable from production APK."""
import hashlib,json,re,subprocess,tempfile
from pathlib import Path,PurePosixPath
APK_TARGET='chrome_public_apk'
SUPPLEMENTAL_NATIVE_OWNER='cc/trees/layer_tree_host_impl.cc'
PRIOR_GATES='bdd57e4776dbf30bad9f3aea16837ee661246fd99eb1ada2399e6da94dbabd9f'
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def target_name(rel):
    p=PurePosixPath(rel)
    need(p.as_posix()==rel and not p.is_absolute() and all(x not in ('.','..') for x in p.parts) and re.fullmatch(r'obj/[A-Za-z0-9_./+-]+\.o',rel),'unsafe default toolchain object '+repr(rel))
    return rel
def graph_edges(src,out,required):
    expected={str((src/p).resolve()):p for p in required};found={}
    for graph in sorted((out/'obj').rglob('*.ninja')):
        need(not graph.is_symlink() and graph.stat().st_size<=64*1024**2,'unexpected Ninja graph '+str(graph))
        raw=graph.read_bytes();graph_sha=None
        for line in re.sub(rb'\$\r?\n[ \t]*',b'',raw).splitlines():
            if not line.startswith(b'build ') or b'.cc' not in line:continue
            parts=line.split()
            if len(parts)<4 or not parts[1].endswith(b'.o:') or not re.fullmatch(rb'[A-Za-z_0-9]*cxx[A-Za-z_0-9]*',parts[2]):continue
            rel=parts[3].decode('utf-8')
            if not any(rel.endswith('/'+Path(p).name) for p in required):continue
            path=expected.get(str((out/rel).resolve()))
            if not path:continue
            obj=target_name(parts[1][:-1].decode('utf-8'))
            need(obj not in found,'duplicate exact CXX owner object '+obj)
            if graph_sha is None:graph_sha=sha(raw)
            found[obj]={'source':path,'target':obj,'graph':graph.relative_to(out).as_posix(),'graph_sha256':graph_sha,'edge_sha256':sha(line)}
    need(set(r['source'] for r in found.values())==set(required),'missing default production CXX source edges')
    return found
def reachable_owners(lines,edges,required):
    # The pinned depot_tools wrapper explicitly permits read-only -t inputs
    # with Siso state. Ninja traverses transitive explicit, implicit and
    # order-only inputs; only exact default-toolchain object labels select owners.
    selected={}
    exact={name.encode('utf-8'):name for name in edges}
    count=0
    for line in lines:
        count+=len(line)
        need(count<=512*1024**2,'Ninja production inputs exceed bound')
        name=exact.get(line.rstrip(b'\r\n'))
        if name is not None:selected[name]=edges[name]
    missing=set(required)-set(r['source'] for r in selected.values())
    need(not missing,'required native owners are absent from actual production APK reachable graph: '+repr(sorted(missing)))
    return [selected[k] for k in sorted(selected)]
def resolve(src,out,depot,gpath):
    raw=gpath.read_bytes();need(sha(raw)==PRIOR_GATES,'wrong prior native owner contract')
    g=json.loads(raw);required=g['required_owner_sources'];need(len(required)==len(set(required))==13 and SUPPLEMENTAL_NATIVE_OWNER not in required,'wrong original owner count');required=required+[SUPPLEMENTAL_NATIVE_OWNER]
    edges=graph_edges(src,out,required)
    # Stock checkout Ninja wrapper is invoked in inputs-only mode, not a build;
    # remotely compiled targets remain under existing strict Siso command.
    ninja=depot/'ninja';need(ninja.is_file(),'missing exact stock depot_tools ninja inputs command')
    with tempfile.TemporaryFile() as output:
        subprocess.run([str(ninja),'-C',str(out),'-t','inputs',APK_TARGET],cwd=src,stdout=output,check=True,timeout=180)
        need(output.tell()<=512*1024**2,'Ninja production inputs exceed bound');output.seek(0)
        selected=reachable_owners(output,edges,required)
    return {'schema':'sandium-m159-native-owner-graph-v1','root':APK_TARGET,'prior_gates_sha256':PRIOR_GATES,'owners':selected,'targets':[r['target'] for r in selected]}
