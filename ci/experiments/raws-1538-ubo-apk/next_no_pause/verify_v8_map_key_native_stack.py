#!/usr/bin/env python3
"""Held native machine-frame gate for exact #1968 V8 successor.

Run only after the actual production Android graph has compiled, before
verification/publication of the APK. Recompile the exact translation unit
twice with generated target commands, preserving actual flags/PGO except
isolated output/dependency redirection and stack-size metadata. If the
production object is LTO bitcode, use a transparently labeled no-LTO machine
probe; it is NOT a proof of actual final linked frame equality.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import tempfile

import stage_v8_upstream_onebyte_map_key as source

PARENT = "73c42215a3f59c4b68a610770d6484191aac35b5"
FAILED_C69_PARENT = "feb468bf555ec96b6000bab043d83cfdb04e07ef"
FAILED_C70_PREFLIGHT_LOG_SHA256 = "409c8efc3c4e62ca6945157d0258357cf544393acbf20aa339dcb2f0e94e2d89"
FAILED_C70_HOST_COMMAND_LOG_SHA256 = "7a8fe6f80792b0540fc99d0d1fee8dd77a75335a622335f0f41e9e0b1c29bb6e"
FAILED_C70_PREFLIGHT_RECEIPT_SHA256 = "fe4d000dc847de48283007c6ed90a572d07737327ecdd88665200a39eedc3616"
FAILED_C70_FULL_BUILD_LOG_SHA256 = "7c9bca022779896fd00e917ffb6e89b39cb4f56b2449eb52515ce30cdba7c5d6"
SAFE_SOURCE_PARENT = "8c873ca12bba57cf88d1f6bb7661863f8ca579aa"
FAILED_C69_PREFLIGHT_LOG_SHA256 = "6ac2b123a9e12562f6eb095ce86f65077e1cb85de2d50d26fcf59bfdbc22e90c"
FAILED_C69_COMMAND_LOG_SHA256 = "328da5f8b21d0a01d1fed9d275e82022fabbdc455263800accf967b2e446714e"
FAILED_C69_PREFLIGHT_RECEIPT_SHA256 = "01f07a7b52145b57d5962315c1362943e6aa933fbdb9745564dfff96b48df941"
FAILED_C69_NATIVE_NINJA_SHA = "09f0e5a8a2cf762b24b4d3ed464ffb2529e650d2efc36bab31da36aa93791efc"
FAILED_C69_LLVM_TOOLS = {
    "clang++":"39b2e8892e0dccc9618a2d5fc21d912a86917111078fb30cd024098896f670d8",
    "llvm-nm":"f57d7e2071b0b9eb3b4725a49a82e0692fc266839c4ded01d6421151126be75c",
    "llvm-objdump":"64902d08cd9babd692aee5c1033895089fd79aef71032a346010d37f200e336d",
    "llvm-readobj":"7c79feda58da4c4e17f2659c920db38f193591c13d289bcf692dfde1797c8424",
}
MODULE_DUMMY_CACHE = "/not_exist_dummy_dir"
MODULE_NAME = "//build/modules:system"
PRIVATE_MODULE_NAMES = {
    "runtime_arm64": "//v8:v8_base_without_compiler_Private",
    "snapshot_x64": "//v8:v8_base_without_compiler(//build/toolchain/linux:clang_x64_v8_arm64)_Private",
}
MODULE_POLICY_SCOPE = "exact_explicit_unified_system_pcm_no_implicit_modules_no_cache_writes"
STAGE_SHA = "a31242424a9909153db056c797085cf1690e1a716c142ffec9ca1de63fe763fe"
DEPOT_REV = "fed8b43f48c4f4c2ac0c34aafbf0ec07a4e600cb"
DEPOT_NINJA_SH_SHA = "a94fb711f465c2bea82eaaa0b17167e2cd4e3ee1bd3465f623286df7eeca9de0"
DEPOT_NINJA_PY_SHA = "e089b199796a05f97295eb9728de2d60bbf743064956ad8a66ae294ea5532180"
NATIVE_NINJA_CIPD_VERSION = "version:3@1.12.1.chromium.4"
SOURCE = "v8/src/objects/value-serializer.cc"
TARGETS = {
    "runtime_arm64": ("obj/v8/v8_base_without_compiler/value-serializer.o",183),
    "snapshot_x64": ("clang_x64_v8_arm64/obj/v8/v8_base_without_compiler/value-serializer.o",62),
}
# Critical recursion carriers and the modified direct decoder. Additional
# defined Read* methods are also covered, including compiler variants.
CORE = frozenset(("ReadObjectWrapper","ReadObject","ReadObjectInternal",
                  "ReadOneByteString","ReadJSMap","ReadJSSet","ReadDenseJSArray",
                  "ReadSparseJSArray","ReadJSObject","ReadJSObjectProperties",
                  "ReadJSPrimitiveWrapper","ReadJSError","ReadHostObject",
                  "ReadWasmMemory","ReadJSArrayBuffer","ReadJSArrayBufferView"))
MANGLE = re.compile(r"^_ZN[KVRO]*2v88internal17ValueDeserializer([0-9]+)")
ENTRY = re.compile(r"Entry\s*\{\s*Functions:\s*\[([^\]]*)\]\s*Size:\s*(0x[0-9a-fA-F]+|[0-9]+)\s*\}")

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    p=Path(path)
    with p.open("rb") as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def exact_file(path, *, within=None, allow_symlink=False):
    p=Path(path)
    if not p.is_file() or (p.is_symlink() and not allow_symlink):
        raise ValueError("Missing/unexpected input: "+str(p))
    r=p.resolve(strict=True)
    if within is not None: r.relative_to(Path(within).resolve(strict=True))
    return r

def object_kind(path):
    with Path(path).open("rb") as f: head=f.read(64)
    if head[:4]==b"\x7fELF":
        if len(head)<20 or head[4:6]!=b"\x02\x01":
            raise ValueError("Unsupported ELF class/byte order")
        return ("elf64",int.from_bytes(head[18:20],"little"))
    if head[:4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"):
        return ("llvm-bitcode",None)
    raise ValueError("Unexpected compiler object format")

def method(symbol):
    m=MANGLE.match(symbol)
    if not m:return None
    length=int(m.group(1)); s=symbol[m.end():m.end()+length]
    if len(s)!=length or not s.startswith("Read"):return None
    return s

def parse_frames(text):
    if "StackSizes [" not in text or re.search(r"\b(?:warning|error):",text,re.I):
        raise ValueError("Censored LLVM stack-size report")
    result={}
    for names,raw in ENTRY.findall(text):
        for n in [s.strip() for s in names.split(",")]:
            if method(n) is None:continue
            size=int(raw,0)
            if n in result and result[n]!=size:raise ValueError("Conflicting frame for "+n)
            result[n]=size
    if not result: raise ValueError("No decoded V8 Read* stack frames")
    return result

def parse_nm(text):
    out={}
    for row in text.splitlines():
        fields=row.split()
        if len(fields) != 4:continue
        n,kind,addr,size=fields
        if method(n) is None or kind not in ("t","T","w","W"):continue
        if int(size,16)<=0:continue
        if n in out:raise ValueError("Ambiguous compiler symbol "+n)
        out[n]=int(size,16)
    return out

CHANGED_SIGNATURES = frozenset(("ReadObject","ReadObjectInternal","ReadOneByteString"))

def frame_key(symbol):
    m=method(symbol)
    # PGO/link local-uniquing hash is not identity, but hot/cold/part
    # variants remain distinct. Only the three changed mode-parameter
    # signatures are normalized; all unchanged overloads keep identity.
    cleaned=re.sub(r"\.llvm\.[0-9A-Za-z]+",".llvm.HASH",symbol)
    if m in CHANGED_SIGNATURES:
        suffix=cleaned[cleaned.find("."):] if "." in cleaned else ""
        return m+"|"+suffix
    return cleaned

def compare_frames(baseline,candidate,b_symbols,c_symbols):
    # A defined Read* function without a .stack_sizes entry is censored,
    # including possible dynamic frame allocation. Never silently treat as 0.
    for label,frames,syms in (("baseline",baseline,b_symbols),("candidate",candidate,c_symbols)):
        missing=set(syms)-set(frames)
        if missing:raise ValueError(label+" defined Read* with no stack evidence: "+",".join(sorted(missing)))
        methods={method(n) for n in frames}
        if CORE-methods:raise ValueError(label+" missing required methods: "+",".join(sorted(CORE-methods)))
        if any(x<0 or x>2**31 for x in frames.values()):raise ValueError("Invalid static frame size")
    by=lambda f:{m:sorted(n for s,n in f.items() if frame_key(s)==m)
                   for m in {frame_key(s) for s in f}}
    a,b=by(baseline),by(candidate)
    if set(a)!=set(b):raise ValueError("Changed Read* method/variant coverage: "+str(sorted(set(a)^set(b))))
    rows=[]
    bad=[]
    for m in sorted(a):
        old,new=a[m],b[m]
        if len(old)!=len(new) or any(x>y for x,y in zip(new,old)):
            bad.append({"method":m,"baseline":old,"candidate":new})
        rows.append({"method":m,"baseline":old,"candidate":new,
                     "max_delta":max(new)-max(old)})
    return rows,bad

def parse_prologues(text):
    # Preserve exact machine instruction witness and bounded leading slices;
    # .stack_sizes is the frame oracle, not heuristic prologue arithmetic.
    result={}; current=None
    for line in text.splitlines():
        head=re.match(r"^\s*[0-9a-fA-F]+\s+<([^>]+)>:\s*$",line)
        if head:
            current=head.group(1) if method(head.group(1)) else None
            if current: result.setdefault(current,[])
        elif current:
            insn=re.match(r"^\s*[0-9a-fA-F]+:\s+(.+)$",line)
            if insn and len(result[current])<24:result[current].append(insn.group(1).strip())
    return {k:v for k,v in result.items() if v}

def run(cmd,*,cwd,timeout,log):
    try:
        p=subprocess.run([str(x) for x in cmd],cwd=cwd,stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,check=False)
    except (OSError,subprocess.TimeoutExpired) as exc:
        log.write_text(type(exc).__name__+": "+str(exc)+"\n")
        raise
    log.write_bytes(b"--- stdout ---\n"+p.stdout+b"\n--- stderr ---\n"+p.stderr)
    if p.returncode:
        raise RuntimeError("Native command failed rc="+str(p.returncode)+" log="+str(log))
    return p.stdout.decode("utf8",errors="strict"),p.stderr.decode("utf8",errors="replace")

def command_for(ninja,out,src,target,log):
    text,err=run([ninja,"-C",out,"-t","commands","-s",target],
                 cwd=src,timeout=50,log=log)
    # ninja often emits a single command, sometimes a harmless entering-dir
    # line. Don't execute shell segments or an unexpected wrapper.
    lines=[x for x in text.splitlines() if x.strip() and not x.startswith("ninja: Entering directory")]
    if len(lines)!=1 or err:raise ValueError("Ambiguous exact generated CXX edge: "+str(log))
    argv=shlex.split(lines[0],posix=True)
    if not argv or any(x in (";","&&","||","|",">","<") or x.startswith("@") for x in argv):
        raise ValueError("Unsupported generated CXX shell/rsp command")
    clang=(src/"third_party/llvm-build/Release+Asserts/bin/clang++").resolve(strict=True)
    if Path(out,argv[0]).resolve(strict=True)!=clang:
        raise ValueError("Unexpected exact compiler/wrapper")
    if argv.count("-o")!=1 or argv.count("-MF")!=1 or argv.count("-c")!=1:
        raise ValueError("Unexpected generated CXX arguments")
    if (Path(out,argv[argv.index("-o")+1]).resolve()!=Path(out,target).resolve()
            or Path(out,argv[argv.index("-c")+1]).resolve()!=Path(src,SOURCE).resolve()):
        raise ValueError("Generated edge does not name exact serializer object")
    return argv,sha_bytes(lines[0].encode())

EXTRA_OUTPUT_OR_CACHE_FLAGS = (
    "-serialize-diagnostics","--serialize-diagnostics","-serialize-diagnostic-file",
    "-dependency-file","--dependency-file","--output","-fdiagnostics-serialization-file",
    "-fdiagnostics-serialize-file","-fmodule-output","-fmodules-cache-path",
    "-fmodule-file","-fmodule-map-file","-fmodules","-include-pch","-include-pth",
    "-fcoverage-notes-file","-fcoverage-data-file","-foptimization-record-file",
    "-fsave-optimization-record","-ftime-trace","-save-temps","-save-stats",
    "-stats-file","-fstack-usage","-fcallgraph-info","-gsplit-dwarf-output",
    "-split-dwarf-file","-fprofile-generate","-fprofile-instr-generate",
    "-emit-module","-emit-module-interface","-emit-pch",
)

def module_contract(argv):
    # C69 intentionally carries one read-only unified system PCM. Admit only
    # this exact M158 GN grammar, not arbitrary modules/maps/implicit caches.
    related=[f for f in argv if f.startswith((
        "-fmodule","-fno-module","-fimplicit-module","-fno-implicit-module",
        "-fprebuilt-module"))]
    if not related:
        raise ValueError("Exact C70 serializer targets require explicit system modules")
    if argv.count("-o")!=1:raise ValueError("Missing exact module consumer output")
    target=argv[argv.index("-o")+1]
    if target==TARGETS["runtime_arm64"][0]:
        prefix=""; os_name="android"; cpu="arm64"
        private_module_name=PRIVATE_MODULE_NAMES["runtime_arm64"]
        sysroot="../../third_party/android_toolchain/ndk/toolchains/llvm/prebuilt/linux-x86_64/sysroot"
    elif target==TARGETS["snapshot_x64"][0]:
        prefix="clang_x64_v8_arm64/"; os_name="linux"; cpu="x64"
        private_module_name=PRIVATE_MODULE_NAMES["snapshot_x64"]
        sysroot="../../build/linux/debian_bullseye_amd64-sysroot"
    else:raise ValueError("Unreviewed module consumer target")
    modulemap=prefix+"gen/build/modules/module.modulemap"
    pcm=prefix+"obj/build/modules/system/module.pcm"
    expected=[
        "-fmodule-file-home-is-cwd",
        "-fmodules-cache-path="+MODULE_DUMMY_CACHE,
        "-fmodules","-fno-implicit-module-maps","-fno-implicit-modules",
        "-fmodules-local-submodule-visibility",
        "-fmodules-disable-diagnostic-validation",
        "-fmodule-map-file="+modulemap,
        "-fmodule-file="+MODULE_NAME+"="+pcm,
        "-fmodule-name="+private_module_name,
    ]
    if sorted(related)!=sorted(expected) or any(argv.count(f)!=1 for f in expected):
        raise ValueError("Unreviewed explicit system module grammar")
    for f in expected[:2]+expected[5:7]:
        i=argv.index(f)
        if i==0 or argv[i-1]!="-Xclang":
            raise ValueError("Wrong cc1 module flag routing")
    if not (argv.index("-fmodules")<argv.index("-fno-implicit-module-maps")
            and argv.index("-fmodules")<argv.index("-fno-implicit-modules")):
        raise ValueError("Implicit system module/cache protection order")
    sysroot_flags=[f for f in argv if f=="--sysroot" or f.startswith("--sysroot=")]
    if sysroot_flags!=["--sysroot="+sysroot]:
        raise ValueError("Unexpected system module sysroot")
    return {"enabled":True,"target":target,"os":os_name,"cpu":cpu,
            "module_map":modulemap,"pcm":pcm,"module_name":MODULE_NAME,
            "private_module_name":private_module_name,"sysroot":sysroot,
            "dummy_cache":MODULE_DUMMY_CACHE,"flags":expected}

def dummy_cache_absent():
    p=Path(MODULE_DUMMY_CACHE)
    if p.exists() or p.is_symlink():
        raise ValueError("Dummy system module cache path unexpectedly exists")

def validate_output_flags(argv):
    if argv.count("-o")!=1 or argv.count("-MF")!=1 or argv.count("-c")!=1:
        raise ValueError("Unexpected generated CXX output arguments")
    if sum(argv.count(f) for f in ("-MD","-MMD"))!=1:
        raise ValueError("Unexpected generated dependency mode")
    contract=module_contract(argv)
    admitted=set(contract.get("flags",[]))
    for f in argv:
        if f in admitted:continue
        if (f.startswith("-MJ") or (f.startswith("-MF") and f!="-MF")
            or (f.startswith("-o") and f!="-o")
            or any(f==p or f.startswith(p+"=") for p in EXTRA_OUTPUT_OR_CACHE_FLAGS)):
            raise ValueError("Unadmitted compiler output/cache flag: "+f)
    crash=[i for i,f in enumerate(argv) if f=="-fcrash-diagnostics-dir" or f.startswith("-fcrash-diagnostics-dir=")]
    if len(crash)>1:raise ValueError("Ambiguous compiler crash report output")
    if crash and argv[crash[0]]=="-fcrash-diagnostics-dir" and (
          crash[0]+1>=len(argv) or argv[crash[0]+1].startswith("-")):
        raise ValueError("Missing compiler crash diagnostics directory")
    return crash

def machine_argv(argv,original_kind,obj,dep):
    before=list(argv)
    after=list(argv)
    crash=validate_output_flags(before)
    after[after.index("-o")+1]=str(obj)
    after[after.index("-MF")+1]=str(dep)
    # Chromium pins this compiler crash-report directory in args.gn. Redirect
    # it to the same isolated probe folder as other outputs; never write to
    # the production build tree's diagnostics location.
    if crash:
        i=crash[0]; target=str(obj.parent/(obj.stem+"-clang-crashreports"))
        if after[i]=="-fcrash-diagnostics-dir": after[i+1]=target
        else: after[i]="-fcrash-diagnostics-dir="+target
    flags=["-fstack-size-section"]
    if "-fstack-size-section" in after or "-fno-stack-size-section" in after:
        raise ValueError("Unexpected preexisting stack metadata flag")
    if original_kind=="llvm-bitcode":
        if not any(x in ("-flto","-flto=thin","-flto=full") for x in after):
            raise ValueError("Bitcode without generated LTO flag")
        # Keep all optimizer/PGO/target flags. Only turn off LTO and the
        # optimizations that require it, in isolated diagnostic output.
        # Refuse any CFI requiring LTO, rather than weakening sanitizers.
        if any(x.startswith("-fsanitize=") and any(y.startswith("cfi") for y in x.partition("=")[2].split(",")) for x in after):
            raise ValueError("CFI/LTO machine surrogate would require sanitizer changes")
        flags.append("-fno-lto")
        if "-fsplit-lto-unit" in after:flags.append("-fno-split-lto-unit")
        if "-fwhole-program-vtables" in after:flags.append("-fno-whole-program-vtables")
        if "-fvirtual-function-elimination" in after:flags.append("-fno-virtual-function-elimination")
    return after+flags,flags

def pgo(argv,out):
    result=[]
    for x in argv:
        if not x.startswith(("-fprofile-use=","-fprofile-instr-use=","-fprofile-sample-use=","-fprofile-remapping-file=")):continue
        p=exact_file(Path(out,x.split("=",1)[1]))
        result.append({"flag":x.split("=",1)[0],"sha256":file_sha(p)})
    return result

def native_tool_identity(src,wrapper,logs):
    wrapper=Path(wrapper)
    if wrapper.name!="ninja" or wrapper.is_symlink() or file_sha(wrapper)!=DEPOT_NINJA_SH_SHA:
        raise ValueError("Wrong exact pinned depot Ninja shell launcher")
    py=exact_file(wrapper.parent/"ninja.py",within=wrapper.parent)
    if file_sha(py)!=DEPOT_NINJA_PY_SHA:
        raise ValueError("Wrong exact pinned depot Ninja routing source")
    rev=subprocess.check_output(["git","-C",str(wrapper.parent),"rev-parse","HEAD"],
                                text=True,timeout=15).strip()
    if rev!=DEPOT_REV:raise ValueError("Wrong exact depot_tools revision")
    # The exact pinned wrapper exempts -t commands from Siso dispatch and
    # prefers this project CIPD binary. Invoke it directly, forbidding PATH
    # fallback and Siso graph-tool routing.
    native=exact_file(src/"third_party/ninja/ninja",within=src,allow_symlink=True)
    if not os.access(native,os.X_OK): raise ValueError("Project native Ninja is not executable")
    text,err=run([native,"--version"],cwd=src,timeout=10,log=logs/"native-ninja-version.txt")
    if err or not re.fullmatch(r"1\.12\.1(?:[.a-zA-Z0-9-]*)",text.strip()):
        raise ValueError("Wrong native Ninja 1.12.1 project package version")
    llvm=src/"third_party/llvm-build/Release+Asserts/bin"
    tools={}
    for n in ("clang++","llvm-readobj","llvm-nm","llvm-objdump"):
        exact_file(llvm/n,within=src,allow_symlink=True)
        tools[n]=file_sha(llvm/n)
    if file_sha(native)!=FAILED_C69_NATIVE_NINJA_SHA or tools!=FAILED_C69_LLVM_TOOLS:
        raise ValueError("Native Ninja/LLVM tools differ from exact failed C69 identity")
    return native,{"depot_revision":rev,"depot_ninja_shell_sha256":DEPOT_NINJA_SH_SHA,
                   "depot_ninja_py_sha256":DEPOT_NINJA_PY_SHA,
                   "native_ninja_path":"third_party/ninja/ninja",
                   "native_ninja_cipd_version":NATIVE_NINJA_CIPD_VERSION,
                   "native_ninja_version":text.strip(),"native_ninja_sha256":file_sha(native),
                   "llvm_tools_sha256":tools}

def graph_edge(ninja,out,src,target,log):
    text,err=run([ninja,"-C",out,"-t","commands","-s",target],cwd=src,timeout=50,log=log)
    lines=[l for l in text.splitlines() if l.strip() and not l.startswith("ninja: Entering directory")]
    if err or len(lines)!=1:raise ValueError("Ambiguous system module graph edge: "+target)
    argv=shlex.split(lines[0],posix=True)
    if not argv or any(f in (";","&&","||","|",">","<") or f.startswith("@") for f in argv):
        raise ValueError("Unreviewed system module graph command")
    return argv,sha_bytes(lines[0].encode())

def option_values(args,name):
    values=[]
    for i,f in enumerate(args):
        if f==name:
            if i+1>=len(args) or args[i+1].startswith("-"):
                raise ValueError("Missing module graph option "+name)
            values.append(args[i+1])
        elif f.startswith(name+"="):
            values.append(f.split("=",1)[1])
    return values

def expect_path(out,actual,expected):
    if (out/actual).resolve() != expected.resolve():
        raise ValueError("Unexpected system module graph path: "+actual)

def module_graph(ninja,src,out,contract,logs,label):
    if not contract["enabled"]:return {"enabled":False}
    dummy_cache_absent()
    map_path=out/contract["module_map"]; pcm_path=out/contract["pcm"]
    map_path.resolve().relative_to(out); pcm_path.resolve().relative_to(out)
    clang=(src/"third_party/llvm-build/Release+Asserts/bin/clang++").resolve(strict=True)
    argv,mapsha=graph_edge(ninja,out,src,contract["module_map"],logs/(label+"-modulemap-edge.txt"))
    script=(src/"build/modules/unified/generate_system_modulemap.py").resolve(strict=True)
    if sum((out/x).resolve()==script for x in argv if not x.startswith("-"))!=1:
        raise ValueError("System modulemap is not generated by reviewed source")
    args=argv[:argv.index("--")] if "--" in argv else argv
    opts={p:option_values(args,p) for p in ("--output","--module-name","--modulemap","--clang","--os","--cpu","--sysroot")}
    if (len(opts["--output"])!=1 or opts["--module-name"]!=[MODULE_NAME] or len(opts["--modulemap"])!=2
      or len(opts["--clang"])!=1 or opts["--os"]!=[contract["os"]]
      or opts["--cpu"]!=[contract["cpu"]] or len(opts["--sysroot"])>1):
        raise ValueError("Unreviewed system modulemap generator arguments")
    expect_path(out,opts["--output"][0],map_path)
    expect_path(out,opts["--clang"][0],clang)
    maps={(out/x).resolve() for x in opts["--modulemap"]}
    if maps!={ (src/"third_party/libc++/src/include/module.modulemap.in").resolve(),
                (src/"third_party/llvm-build/Release+Asserts/lib/clang/24/include/module.modulemap").resolve()}:
        raise ValueError("Unreviewed modulemap source inputs")
    if opts["--sysroot"]:expect_path(out,opts["--sysroot"][0],out/contract["sysroot"])
    elif "--" not in argv or "--sysroot="+contract["sysroot"] not in argv[argv.index("--")+1:]:
        raise ValueError("System modulemap generator lacks exact sysroot")
    argv,pcmsha=graph_edge(ninja,out,src,contract["pcm"],logs/(label+"-system-pcm-edge.txt"))
    if (Path(out,argv[0]).resolve(strict=True)!=clang or argv.count("-o")!=1 or argv.count("-c")!=1
      or argv.count("-fmodule-name="+MODULE_NAME)!=1 or argv.count("-emit-module")!=1
      or argv[argv.index("-emit-module")-1]!="-Xclang"
      or any(x=="-fmodule-file" or x.startswith("-fmodule-file=") for x in argv)):
        raise ValueError("System PCM graph edge is not the reviewed standalone module")
    expect_path(out,argv[argv.index("-c")+1],map_path)
    expect_path(out,argv[argv.index("-o")+1],pcm_path)
    return {"enabled":True,"modulemap_command_sha256":mapsha,"pcm_command_sha256":pcmsha,
            "module_map":contract["module_map"],"pcm":contract["pcm"],"module_name":MODULE_NAME}

def allowed_system_path(path,src,out,contract,map_path):
    # Check both literal/resolved paths against specific system header roots.
    # The module map itself is the one generated input outside those roots.
    path=Path(path).resolve()
    if not path.is_relative_to(src):return False
    if path==map_path.resolve():return True
    exact_wrappers={(src/"buildtools/third_party/libc++"/n).resolve()
                    for n in ("__config_site","__assertion_handler")}
    if path in exact_wrappers:return True
    roots=(src/"third_party/libc++/src/include",src/"third_party/libc++abi/src/include",
           src/"third_party/llvm-build/Release+Asserts/lib/clang/24/include",
           (out/contract["sysroot"]).resolve()/"usr/include")
    return any(path.is_relative_to(p.resolve()) for p in roots)

def map_headers(raw):
    # Preserve quoted strings while removing comments, including // in the
    # quoted system module name. Reject external/umbrella directory modules.
    text=re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/',
                lambda m:m.group(1) or "",raw,flags=re.S)
    if not re.match(r'\s*module\s+"//build/modules:system"\s+\[system\]\s*\{',text):
        raise ValueError("Generated root module is not the unified system module")
    if re.search(r'\bextern\s+module\b|\bumbrella\s+"',text):
        raise ValueError("Unreviewed external/umbrella module root")
    paths=re.findall(r'\bheader\s+"([^"\r\n]+)"',text)
    if not paths:raise ValueError("Generated system modulemap has no headers")
    return paths

def resolve_pcm_path(raw,src,out,map_path,contract):
    if not raw or "\\" in raw or "\x00" in raw:
        raise ValueError("Unreviewed PCM input path")
    p=Path(raw)
    candidates=[p] if p.is_absolute() else [out/p,map_path.parent/p]
    matches={q.resolve(strict=True) for q in candidates if q.is_file()}
    if len(matches)!=1:raise ValueError("Unresolved/ambiguous system PCM input: "+raw)
    path=next(iter(matches))
    if not allowed_system_path(path,src,out,contract,map_path):
        raise ValueError("System PCM contains non-system input: "+raw)
    return path

def inspect_module_snapshot(src,out,llvm,contract,logs,label):
    if not contract["enabled"]:return {"enabled":False}
    dummy_cache_absent()
    map_path=exact_file(out/contract["module_map"],within=out)
    pcm_path=exact_file(out/contract["pcm"],within=out)
    raw=map_path.read_text()
    headers=map_headers(raw)
    for name in headers:
        if "\\" in name or "\x00" in name or not allowed_system_path(
                map_path.parent/name,src,out,contract,map_path):
            raise ValueError("Generated system map has non-system header: "+name)
    # Official pinned Clang frontend DumpModuleInfoAction lists the exact
    # inputs and imports. No input path outside the declared system roots.
    detail,err=run([llvm/"clang++","-cc1","-module-file-info",pcm_path],
                   cwd=out,timeout=45,log=logs/(label+"-system-pcm-info.txt"))
    if err:raise ValueError("Censored system PCM metadata")
    names=re.findall(r'^\s*Module name:\s*(\S+)\s*$',detail,re.M)
    maps=re.findall(r'^\s*Module map file:\s*(.+?)\s*$',detail,re.M)
    imports=re.findall(r"^\s*Imports module '(.+?)':",detail,re.M)
    inputs=re.findall(r'^\s*Input file:\s*(.+?)\s*$',detail,re.M)
    if names!=[MODULE_NAME] or len(maps)!=1 or imports or not inputs:
        raise ValueError("Unreviewed system PCM identity/imports/input coverage")
    if resolve_pcm_path(maps[0],src,out,map_path,contract)!=map_path:
        raise ValueError("System PCM metadata modulemap mismatch")
    resolved=set()
    for value in inputs:
        if "[Overridden" in value or re.search(r'\[[^\]]*\bOverridden\b[^\]]*]',value):
            raise ValueError("Unexpected overridden system PCM input")
        raw_path=re.sub(r' \[(?:System|ExplicitModule)(?:, (?:System|ExplicitModule))*\]$','',value)
        resolved.add(resolve_pcm_path(raw_path,src,out,map_path,contract))
    dummy_cache_absent()
    return {"enabled":True,"module_map":contract["module_map"],"pcm":contract["pcm"],
            "module_name":MODULE_NAME,"module_map_sha256":file_sha(map_path),
            "pcm_sha256":file_sha(pcm_path),"map_header_count":len(headers),
            "pcm_input_count":len(inputs),"pcm_unique_inputs":len(resolved),"pcm_import_count":0,
            "module_info_sha256":sha_bytes(detail.encode()),
            "system_inputs_only":True,"dummy_cache_absent":True}

def check_module_snapshot_unchanged(out,contract,before):
    if not contract["enabled"]:return {"enabled":False}
    dummy_cache_absent()
    after={"enabled":True,"module_map_sha256":file_sha(exact_file(out/contract["module_map"],within=out)),
           "pcm_sha256":file_sha(exact_file(out/contract["pcm"],within=out)),
           "dummy_cache_absent":True}
    if (after["module_map_sha256"]!=before["module_map_sha256"]
            or after["pcm_sha256"]!=before["pcm_sha256"]):
        raise ValueError("Production module map or PCM changed during isolated probe")
    return after

def preflight(src,out,wrapper,result,checkout):
    src=src.resolve(strict=True);out=out.resolve(strict=True);out.relative_to(src)
    if file_sha(Path(source.__file__))!=STAGE_SHA:raise ValueError("Wrong exact source stage")
    source.read_exact(src,source.POST)
    logs=result.parent/"v8-map-key-native-preflight-logs"
    if result.exists() or result.is_symlink() or logs.exists() or logs.is_symlink():
        raise ValueError("Unexpected existing preflight proof/logs")
    logs.mkdir()
    report={"schema":"sandium-v8-native-map-key-graph-preflight-v3","status":"fail",
            "checkout":checkout,"parent":PARENT,"safe_source_parent":SAFE_SOURCE_PARENT,"stage_sha256":STAGE_SHA,
            "failed_c69_parent":FAILED_C69_PARENT,
            "failed_c70_preflight_log_sha256":FAILED_C70_PREFLIGHT_LOG_SHA256,
            "failed_c70_host_command_log_sha256":FAILED_C70_HOST_COMMAND_LOG_SHA256,
            "failed_c70_preflight_receipt_sha256":FAILED_C70_PREFLIGHT_RECEIPT_SHA256,
            "failed_c70_full_build_log_sha256":FAILED_C70_FULL_BUILD_LOG_SHA256,
            "failed_c69_preflight_log_sha256":FAILED_C69_PREFLIGHT_LOG_SHA256,
            "failed_c69_command_log_sha256":FAILED_C69_COMMAND_LOG_SHA256,
            "failed_c69_preflight_receipt_sha256":FAILED_C69_PREFLIGHT_RECEIPT_SHA256,
            "module_policy_scope":MODULE_POLICY_SCOPE,
            "source_post_sha256":source.POST,"generated_args_sha256":file_sha(out/"args.gn"),
            "variants":{}}
    phase="project native Ninja and exact tools"
    try:
        native,identity=native_tool_identity(src,wrapper,logs)
        report["tool_identity"]=identity
        for label,(target,machine) in TARGETS.items():
            phase=label+" exact generated edge"
            argv,digest=command_for(native,out,src,target,logs/(label+"-command.txt"))
            contract=module_contract(argv)
            if not contract["enabled"]:
                raise ValueError("Exact C70 system module contract absent")
            graph=module_graph(native,src,out,contract,logs,label)
            lto_flags=[x for x in argv if x in ("-flto","-flto=thin","-flto=full","-fno-lto")]
            kind="llvm-bitcode" if lto_flags and lto_flags[-1]!="-fno-lto" else "elf64"
            _,flags=machine_argv(argv,kind,logs/(label+".unused.o"),logs/(label+".unused.d"))
            report["variants"][label]={"target":target,"expected_machine":machine,
                "generated_command_sha256":digest,"pgo_inputs":pgo(argv,out),
                "inferred_compile_kind":kind,"probe_flags_if_kind_matches":flags,
                "original_depfile":argv[argv.index("-MF")+1],
                "system_module_contract":contract,"system_module_graph":graph,
                "isolated_output_redirections":["-o","-MF"]+(
                  ["-fcrash-diagnostics-dir"] if validate_output_flags(argv) else [])}
        report["status"]="pass"
    except BaseException as exc:
        report["failure_phase"]=phase;report["failure"]=type(exc).__name__+": "+str(exc);raise
    finally:
        result.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf8")
        print("SANDIUM_V8_NATIVE_GRAPH_PREFLIGHT="+report["status"]+" "+file_sha(result),flush=True)

def require_preflight(path,checkout,out=None):
    exact_file(path)
    report=json.loads(path.read_text())
    if (report.get("schema")!="sandium-v8-native-map-key-graph-preflight-v3"
      or report.get("status")!="pass" or report.get("checkout")!=checkout
      or report.get("parent")!=PARENT or report.get("safe_source_parent")!=SAFE_SOURCE_PARENT
      or report.get("stage_sha256")!=STAGE_SHA
      or report.get("failed_c69_parent")!=FAILED_C69_PARENT
      or report.get("failed_c70_preflight_log_sha256")!=FAILED_C70_PREFLIGHT_LOG_SHA256
      or report.get("failed_c70_host_command_log_sha256")!=FAILED_C70_HOST_COMMAND_LOG_SHA256
      or report.get("failed_c70_preflight_receipt_sha256")!=FAILED_C70_PREFLIGHT_RECEIPT_SHA256
      or report.get("failed_c70_full_build_log_sha256")!=FAILED_C70_FULL_BUILD_LOG_SHA256
      or report.get("failed_c69_preflight_log_sha256")!=FAILED_C69_PREFLIGHT_LOG_SHA256
      or report.get("failed_c69_command_log_sha256")!=FAILED_C69_COMMAND_LOG_SHA256
      or report.get("failed_c69_preflight_receipt_sha256")!=FAILED_C69_PREFLIGHT_RECEIPT_SHA256
      or report.get("module_policy_scope")!=MODULE_POLICY_SCOPE
      or report.get("source_post_sha256")!=source.POST
      or set(report.get("variants",{}))!=set(TARGETS)):
        raise ValueError("Wrong native graph preflight proof")
    if out is not None and file_sha(out/"args.gn")!=report.get("generated_args_sha256"):
        raise ValueError("Generated arguments changed after preflight")
    ti=report.get("tool_identity",{})
    if (ti.get("depot_revision")!=DEPOT_REV or ti.get("depot_ninja_shell_sha256")!=DEPOT_NINJA_SH_SHA
      or ti.get("depot_ninja_py_sha256")!=DEPOT_NINJA_PY_SHA
      or ti.get("native_ninja_path")!="third_party/ninja/ninja"
      or ti.get("native_ninja_cipd_version")!=NATIVE_NINJA_CIPD_VERSION
      or ti.get("native_ninja_sha256")!=FAILED_C69_NATIVE_NINJA_SHA
      or ti.get("llvm_tools_sha256")!=FAILED_C69_LLVM_TOOLS):
        raise ValueError("Wrong preflight native Ninja ownership")
    for label,(target,machine) in TARGETS.items():
        v=report["variants"][label]
        if v.get("target")!=target or v.get("expected_machine")!=machine:
            raise ValueError("Wrong preflight native target")
        contract=v.get("system_module_contract",{})
        graph=v.get("system_module_graph",{})
        if contract.get("enabled") is True:
            # Reconstruct strict lexical contract from its own exact flags.
            args=["-o",target,"--sysroot="+contract["sysroot"]]
            for f in contract["flags"]:
                if f in ("-fmodule-file-home-is-cwd","-fmodules-cache-path="+MODULE_DUMMY_CACHE,
                         "-fmodules-local-submodule-visibility","-fmodules-disable-diagnostic-validation"):
                    args.append("-Xclang")
                args.append(f)
            if (module_contract(args)!=contract or graph.get("enabled") is not True
              or graph.get("module_map")!=contract["module_map"] or graph.get("pcm")!=contract["pcm"]
              or graph.get("module_name")!=MODULE_NAME
              or not all(re.fullmatch(r"[0-9a-f]{64}",graph.get(k,"")) for k in (
                         "modulemap_command_sha256","pcm_command_sha256"))):
                raise ValueError("Wrong preflight explicit system module graph")
        else:
            raise ValueError("Exact C70 target lacks explicit system module proof")
    return report

def inspect_object(obj,variant_expected,llvm,out,logbase):
    kind,machine=object_kind(obj)
    if kind!="elf64" or machine!=variant_expected:
        raise ValueError("Probe did not compile actual expected machine architecture")
    frame_text,err=run([llvm/"llvm-readobj","--stack-sizes",obj],cwd=out,timeout=35,log=logbase.with_suffix(".stack.txt"))
    if err:raise ValueError("LLVM stack-size diagnostic: "+str(logbase))
    frames=parse_frames(frame_text)
    symbol_text,err=run([llvm/"llvm-nm","--defined-only","--print-size","--format=posix",obj],cwd=out,timeout=35,log=logbase.with_suffix(".nm.txt"))
    if err:raise ValueError("LLVM nm diagnostic: "+str(logbase))
    syms=parse_nm(symbol_text)
    # Only named recursion carrier symbols, not the entire V8 TU disassembly.
    core=[n for n in frames if method(n) in CORE]
    insn_text,err=run([llvm/"llvm-objdump","-d","--no-show-raw-insn",
                        "--disassemble-symbols="+",".join(sorted(core)),obj],
                       cwd=out,timeout=40,log=logbase.with_suffix(".objdump.txt"))
    if err:raise ValueError("LLVM objdump diagnostic: "+str(logbase))
    witness=parse_prologues(insn_text)
    missing=set(core)-set(witness)
    if missing:raise ValueError("Missing machine prologues: "+",".join(sorted(missing)))
    return {"frames":frames,"symbols":syms,"leading_machine_instructions":witness,
            "object_sha256":file_sha(obj),"architecture":machine,
            "frame_report_sha256":sha_bytes(frame_text.encode()),
            "prologue_report_sha256":sha_bytes(insn_text.encode())}

def restore_source(src,raw,times):
    for r,b in raw.items():
        p=src/r
        p.write_bytes(b)
        a,m=times[r]
        os.utime(p,ns=(a,m))

def collect_linked_witness(out,llvm,logs):
    # This is diagnostic only: baseline signed APK has no retained symbols,
    # and ThinLTO can legitimately inline/rename functions. Never equate
    # missing or candidate-only witness with matched final-link equality.
    lib=out/"lib.unstripped/libchrome.so"
    if not lib.is_file() or lib.is_symlink():return {"scope":"unavailable_no_unstripped_link_output","matches_baseline_final_link":False}
    kind,machine=object_kind(lib)
    if (kind,machine)!=("elf64",183):raise ValueError("Unexpected final unstripped libchrome architecture")
    # Write a streaming, bounded symbol extraction rather than retaining
    # the very large all-library symbol list.
    cmd=[str(llvm/"llvm-nm"),"--defined-only","--print-size","--format=posix",str(lib)]
    nm=logs/"linked-core-nm.txt"
    symbols={}
    # nm itself has a bounded timeout via subprocess.run; library symbol
    # list is consumed from a temporary file rather than process memory.
    with tempfile.TemporaryFile() as f:
        r=subprocess.run(cmd,cwd=out,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.PIPE,timeout=55,check=False)
        if r.returncode or r.stderr:
            return {"scope":"unavailable_nm_diagnostic","details":r.stderr.decode(errors="replace")[:2000],"matches_baseline_final_link":False}
        f.seek(0)
        for b in f:
            line=b.decode("utf8",errors="replace")
            if method(line.split(maxsplit=1)[0] if line.strip() else "") in CORE:
                symbols.update(parse_nm(line))
    nm.write_text("\n".join(sorted(symbols))+"\n")
    found={method(s) for s in symbols}
    if not symbols:return {"scope":"candidate_link_symbols_eliminated_or_censored","missing_methods":sorted(CORE),"matches_baseline_final_link":False}
    text,err=run([llvm/"llvm-objdump","-d","--no-show-raw-insn",
                   "--disassemble-symbols="+",".join(sorted(symbols)),lib],
                   cwd=out,timeout=55,log=logs/"linked-core-objdump.txt")
    if err:return {"scope":"candidate_link_disassembly_censored","missing_methods":sorted(CORE-found),"matches_baseline_final_link":False}
    witness=parse_prologues(text)
    return {"scope":"candidate_only_not_baseline_comparison","missing_methods":sorted(CORE-found),
            "symbols_without_prologue":sorted(set(symbols)-set(witness)),
            "leading_machine_instructions":witness,"report_sha256":sha_bytes(text.encode()),
            "matches_baseline_final_link":False}

def probe(src,out,ninja,apk,result,checkout,preflight_path):
    src=src.resolve(strict=True);out=out.resolve(strict=True);out.relative_to(src)
    apk=exact_file(apk,within=out)
    original_apk_sha=file_sha(apk)
    preflight_proof=require_preflight(preflight_path,checkout,out)
    if file_sha(Path(source.__file__))!=STAGE_SHA:raise ValueError("Wrong exact source stage")
    candidate=source.read_exact(src,source.POST)
    baseline={r:source.transform(r,b,reverse=True) for r,b in candidate.items()}
    stamps={r:((src/r).stat().st_atime_ns,(src/r).stat().st_mtime_ns) for r in candidate}
    logs=result.parent/"v8-map-key-native-stack-logs"
    if result.exists() or result.is_symlink() or logs.exists() or logs.is_symlink():
        raise ValueError("Unexpected existing native proof/logs")
    logs.mkdir()
    llvm=src/"third_party/llvm-build/Release+Asserts/bin"
    report={"schema":"sandium-v8-native-map-key-frame-probe-v3","status":"fail",
            "checkout":checkout,"parent":PARENT,"safe_source_parent":SAFE_SOURCE_PARENT,"upstream":source.UPSTREAM,
            "failed_c69_parent":FAILED_C69_PARENT,
            "failed_c70_preflight_log_sha256":FAILED_C70_PREFLIGHT_LOG_SHA256,
            "failed_c70_host_command_log_sha256":FAILED_C70_HOST_COMMAND_LOG_SHA256,
            "failed_c70_preflight_receipt_sha256":FAILED_C70_PREFLIGHT_RECEIPT_SHA256,
            "failed_c70_full_build_log_sha256":FAILED_C70_FULL_BUILD_LOG_SHA256,
            "failed_c69_preflight_log_sha256":FAILED_C69_PREFLIGHT_LOG_SHA256,
            "failed_c69_command_log_sha256":FAILED_C69_COMMAND_LOG_SHA256,
            "failed_c69_preflight_receipt_sha256":FAILED_C69_PREFLIGHT_RECEIPT_SHA256,
            "module_policy_scope":MODULE_POLICY_SCOPE,
            "source_pre_sha256":source.PRE,"source_post_sha256":source.POST,
            "stage_sha256":STAGE_SHA,"compiler_sha256":file_sha(llvm/"clang++"),
            "llvm_readobj_sha256":file_sha(llvm/"llvm-readobj"),
            "llvm_objdump_sha256":file_sha(llvm/"llvm-objdump"),
            "llvm_nm_sha256":file_sha(llvm/"llvm-nm"),
            "variants":{},"candidate_runtime_verified":False,
            "generated_args_sha256":file_sha(out/"args.gn"),
            "graph_preflight_sha256":file_sha(preflight_path),
            "apk_sha256_before_probe":original_apk_sha,
            "final_link_frame_equality_verified":False}
    original_objects={}
    original_deps={}
    module_snapshots={}
    edges={}
    phase="edge discovery"
    try:
        native,identity=native_tool_identity(src,ninja,logs)
        report["tool_identity"]=identity
        if identity!=preflight_proof["tool_identity"]:
            raise ValueError("Native tool identity changed after graph preflight")
        # Snapshot BOTH production variants/depfiles before any source swap.
        for key,(target,expected) in TARGETS.items():
            actual=exact_file(out/target,within=out)
            original=object_kind(actual)
            if original[0]=="elf64" and original[1]!=expected:raise ValueError("Production object architecture mismatch")
            original_objects[actual]=file_sha(actual)
            argv,cmdsha=command_for(native,out,src,target,logs/(key+"-command.txt"))
            profile=pgo(argv,out)
            depname=argv[argv.index("-MF")+1]
            raw_depfile=out/depname
            depfile=raw_depfile.resolve()
            depfile.relative_to(out)
            if raw_depfile.is_symlink() or (depfile.exists() and not depfile.is_file()):
                raise ValueError("Unexpected production dependency file")
            original_deps[depfile]=file_sha(depfile) if depfile.is_file() else None
            pf=preflight_proof["variants"][key]
            if (cmdsha!=pf["generated_command_sha256"] or profile!=pf["pgo_inputs"]
              or depname!=pf["original_depfile"] or original[0]!=pf["inferred_compile_kind"]):
                raise ValueError("Generated edge/PGO/object mode changed after preflight")
            contract=module_contract(argv)
            graph=module_graph(native,src,out,contract,logs,key)
            if contract!=pf["system_module_contract"] or graph!=pf["system_module_graph"]:
                raise ValueError("Generated system module graph changed after preflight")
            snapshot=inspect_module_snapshot(src,out,llvm,contract,logs,key)
            module_snapshots[key]=(contract,snapshot)
            edges[key]=(actual,original,argv,cmdsha,profile,depfile,contract,graph,snapshot)
        with tempfile.TemporaryDirectory(prefix="sandium-v8-frame-probe-",dir=out) as td:
            temp=Path(td)
            for key,(target,expected) in TARGETS.items():
                phase=key+" exact generated edge"
                actual,original,argv,cmdsha,profile,depfile,contract,graph,snapshot=edges[key]
                record={"target":target,"expected_machine":expected,"production_object_kind":original[0],
                        "production_object_sha256":original_objects[actual],"generated_command_sha256":cmdsha,
                        "production_depfile_sha256":original_deps[depfile],
                        "pgo_inputs":profile,"comparative_frame_gate_passed":False,
                        "system_module_contract":contract,"system_module_graph":graph,
                        "system_module_before":snapshot}
                report["variants"][key]=record
                for label,raw in (("baseline",baseline),("candidate",candidate)):
                    phase=key+" "+label+" machine compile"
                    restore_source(src,raw,stamps)
                    source.read_exact(src,source.PRE if label=="baseline" else source.POST)
                    obj=temp/(key+"-"+label+".o");dep=temp/(key+"-"+label+".d")
                    command,flags=machine_argv(argv,original[0],obj,dep)
                    if flags!=preflight_proof["variants"][key]["probe_flags_if_kind_matches"]:
                        raise ValueError("Machine probe flags changed after graph preflight")
                    if validate_output_flags(argv):
                        (obj.parent/(obj.stem+"-clang-crashreports")).mkdir()
                    record["isolated_probe_extra_flags"]=flags
                    record["isolated_output_redirections"]=["-o","-MF"]+(
                        ["-fcrash-diagnostics-dir"] if validate_output_flags(argv) else [])
                    if record["isolated_output_redirections"]!=preflight_proof["variants"][key]["isolated_output_redirections"]:
                        raise ValueError("Changed isolated output redirections after preflight")
                    record["scope"]="translation_unit_machine_probe_no_lto_surrogate" if original[0]=="llvm-bitcode" else "production_flags_native_translation_unit_stack_metadata"
                    dummy_cache_absent()
                    run(command,cwd=out,timeout=100,log=logs/(key+"-"+label+"-compile.txt"))
                    record["system_module_after_"+label]=check_module_snapshot_unchanged(out,contract,snapshot)
                    source.read_exact(src,source.PRE if label=="baseline" else source.POST)
                    phase=key+" "+label+" static frame evidence"
                    record[label]=inspect_object(obj,expected,llvm,out,logs/(key+"-"+label))
                phase=key+" compare machine frames"
                old,new=record["baseline"],record["candidate"]
                if pgo(argv,out)!=profile:
                    raise ValueError("PGO input changed during native machine probe")
                rows,bad=compare_frames(old["frames"],new["frames"],old["symbols"],new["symbols"])
                record["comparison"]=rows;record["regressions"]=bad
                if bad:raise ValueError("Native frame increase or changed variants: "+json.dumps(bad))
                if original[0]=="elf64":
                    phase=key+" exact production object prologue witness"
                    names=sorted(new["leading_machine_instructions"])
                    text,err=run([llvm/"llvm-objdump","-d","--no-show-raw-insn",
                                  "--disassemble-symbols="+",".join(names),actual],
                                 cwd=out,timeout=40,log=logs/(key+"-actual-object-prologues.txt"))
                    actual_witness=parse_prologues(text)
                    record["actual_object_prologues_sha256"]=sha_bytes(text.encode())
                    record["actual_object_prologues_match_probe"]=(not err and actual_witness==new["leading_machine_instructions"])
                    if not record["actual_object_prologues_match_probe"]:
                        raise ValueError("Actual production ELF prologue witness differs from native probe")
                else:
                    record["actual_object_prologues_match_probe"]=None
                record["comparative_frame_gate_passed"]=True
        phase="restore candidate source"
        restore_source(src,candidate,stamps)
        source.read_exact(src,source.POST)
        if any(file_sha(p)!=h for p,h in original_objects.items()):
            raise ValueError("Production object changed during isolated probe")
        if any((file_sha(p) if p.is_file() else None)!=h or p.is_symlink() for p,h in original_deps.items()):
            raise ValueError("Production dependency file changed during isolated probe")
        for key,(contract,snapshot) in module_snapshots.items():
            report["variants"][key]["system_module_after_all_probes"]=check_module_snapshot_unchanged(out,contract,snapshot)
        dummy_cache_absent()
        report["production_system_modules_unchanged"]=True
        if file_sha(apk)!=original_apk_sha:
            raise ValueError("Actual compiled APK changed during isolated probe")
        phase="actual linked candidate witness"
        # Candidate-linked evidence is optional/censored, never equivalent
        # to final matched code. Keep the true comparative TU gate mandatory.
        try:report["candidate_linked_witness"]=collect_linked_witness(out,llvm,logs)
        except Exception as exc:
            report["candidate_linked_witness"]={"scope":"censored","reason":str(exc),"matches_baseline_final_link":False}
        phase="signed build identity"
        final_apk_sha=file_sha(apk)
        if final_apk_sha!=original_apk_sha:raise ValueError("APK changed before final probe receipt")
        report["apk_sha256"]=final_apk_sha
        report["apk_sha256_after_probe"]=final_apk_sha
        report["production_apk_unchanged"]=True
        report["production_depfiles_unchanged"]=True
        report["production_objects_unchanged"]=True
        report["source_restored_exact"]=True
        report["status"]="pass"
    except BaseException as exc:
        report["failure_phase"]=phase;report["failure"]=type(exc).__name__+": "+str(exc)
        raise
    finally:
        try:
            # Even failure must leave candidate correct; never save a
            # baseline/partial workspace under the candidate's checkout.
            restore_source(src,candidate,stamps)
            source.read_exact(src,source.POST)
            report["source_restored_exact"]=True
            # A failed compiler must not silently leave a changed system PCM,
            # map or dummy cache even while source restoration succeeds.
            for key,(contract,snapshot) in module_snapshots.items():
                check_module_snapshot_unchanged(out,contract,snapshot)
            dummy_cache_absent()
            report["system_module_inputs_unchanged_on_exit"]=True
            report["apk_sha256_after_probe"]=file_sha(apk) if apk.is_file() else None
            report["production_apk_unchanged"]=(report["apk_sha256_after_probe"]==original_apk_sha)
            if not report["production_apk_unchanged"]:
                report["status"]="fail";report["failure"]="APK changed during probe/recovery"
                raise ValueError("Actual compiled APK changed")
        except BaseException as exc:
            report["source_restored_exact"]=False;report["status"]="fail"
            report["restore_error"]=repr(exc);raise
        finally:
            result.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf8")
            print("SANDIUM_V8_NATIVE_FRAME_PROBE="+report["status"]+" "+file_sha(result),flush=True)

def validate_receipt(report,checkout,apk_sha,preflight_path):
    preflight=require_preflight(preflight_path,checkout)
    if (report.get("schema")!="sandium-v8-native-map-key-frame-probe-v3"
      or report.get("status")!="pass" or report.get("checkout")!=checkout
      or report.get("parent")!=PARENT or report.get("safe_source_parent")!=SAFE_SOURCE_PARENT
      or report.get("failed_c69_parent")!=FAILED_C69_PARENT
      or report.get("failed_c70_preflight_log_sha256")!=FAILED_C70_PREFLIGHT_LOG_SHA256
      or report.get("failed_c70_host_command_log_sha256")!=FAILED_C70_HOST_COMMAND_LOG_SHA256
      or report.get("failed_c70_preflight_receipt_sha256")!=FAILED_C70_PREFLIGHT_RECEIPT_SHA256
      or report.get("failed_c70_full_build_log_sha256")!=FAILED_C70_FULL_BUILD_LOG_SHA256
      or report.get("failed_c69_preflight_log_sha256")!=FAILED_C69_PREFLIGHT_LOG_SHA256
      or report.get("failed_c69_command_log_sha256")!=FAILED_C69_COMMAND_LOG_SHA256
      or report.get("failed_c69_preflight_receipt_sha256")!=FAILED_C69_PREFLIGHT_RECEIPT_SHA256
      or report.get("module_policy_scope")!=MODULE_POLICY_SCOPE
      or report.get("source_pre_sha256")!=source.PRE
      or report.get("source_post_sha256")!=source.POST or report.get("stage_sha256")!=STAGE_SHA
      or report.get("apk_sha256")!=apk_sha or report.get("apk_sha256_before_probe")!=apk_sha
      or report.get("apk_sha256_after_probe")!=apk_sha or report.get("production_apk_unchanged") is not True
      or report.get("source_restored_exact") is not True or report.get("production_depfiles_unchanged") is not True
      or report.get("graph_preflight_sha256")!=file_sha(preflight_path)
      or report.get("tool_identity")!=preflight.get("tool_identity")
      or report.get("generated_args_sha256")!=preflight.get("generated_args_sha256")
      or report.get("production_objects_unchanged") is not True
      or report.get("production_system_modules_unchanged") is not True
      or report.get("system_module_inputs_unchanged_on_exit") is not True
      or report.get("candidate_runtime_verified") is not False
      or report.get("final_link_frame_equality_verified") is not False
      or set(report.get("variants",{}))!=set(TARGETS)):
        raise ValueError("Exact native comparative frame proof mismatch")
    for key,(target,machine) in TARGETS.items():
        v=report["variants"][key]; pf=preflight["variants"][key]
        if (v.get("generated_command_sha256")!=pf.get("generated_command_sha256")
          or v.get("production_object_kind")!=pf.get("inferred_compile_kind")
          or v.get("pgo_inputs")!=pf.get("pgo_inputs")
          or v.get("isolated_probe_extra_flags")!=pf.get("probe_flags_if_kind_matches")
          or v.get("isolated_output_redirections")!=pf.get("isolated_output_redirections")
          or v.get("system_module_contract")!=pf.get("system_module_contract")
          or v.get("system_module_graph")!=pf.get("system_module_graph")
          or v.get("target")!=target or v.get("expected_machine")!=machine
          or v.get("comparative_frame_gate_passed") is not True or v.get("regressions")!=[]):
            raise ValueError("Wrong native variant comparative proof")
        contract=v["system_module_contract"]; before=v["system_module_before"]
        after=[v["system_module_after_"+label] for label in ("baseline","candidate","all_probes")]
        if contract["enabled"]:
            if (before.get("enabled") is not True or before.get("module_name")!=MODULE_NAME
              or before.get("module_map")!=contract["module_map"] or before.get("pcm")!=contract["pcm"]
              or before.get("system_inputs_only") is not True or before.get("dummy_cache_absent") is not True
              or before.get("pcm_import_count")!=0 or not before.get("pcm_input_count")
              or not before.get("map_header_count") or not before.get("pcm_unique_inputs")
              or not all(re.fullmatch(r"[0-9a-f]{64}",before.get(k,"")) for k in (
                         "module_map_sha256","pcm_sha256","module_info_sha256"))
              or any(x.get("enabled") is not True or x.get("dummy_cache_absent") is not True
                    or x.get("module_map_sha256")!=before["module_map_sha256"]
                    or x.get("pcm_sha256")!=before["pcm_sha256"] for x in after)):
                raise ValueError("Wrong immutable system PCM/map evidence")
        else:
            raise ValueError("Exact C70 target lacks immutable system module evidence")
        a,b=v["baseline"],v["candidate"]
        if a["architecture"]!=machine or b["architecture"]!=machine:
            raise ValueError("Wrong machine witness")
        rows,bad=compare_frames(a["frames"],b["frames"],a["symbols"],b["symbols"])
        if rows!=v["comparison"] or bad:raise ValueError("Unreproducible frame comparison")
        if v.get("production_object_kind")=="elf64":
            if (v.get("scope")!="production_flags_native_translation_unit_stack_metadata"
                    or v.get("actual_object_prologues_match_probe") is not True):
                raise ValueError("Wrong actual production ELF witness")
        elif v.get("production_object_kind")=="llvm-bitcode":
            if (v.get("scope")!="translation_unit_machine_probe_no_lto_surrogate"
                    or v.get("actual_object_prologues_match_probe") is not None):
                raise ValueError("Wrong censored LTO scope")
        else:raise ValueError("Unknown production object kind")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--src",type=Path);p.add_argument("--out",type=Path)
    p.add_argument("--ninja",type=Path);p.add_argument("--apk",type=Path)
    p.add_argument("--result",type=Path,required=True);p.add_argument("--checkout",required=True)
    p.add_argument("--validate-apk-sha")
    p.add_argument("--preflight",action="store_true")
    p.add_argument("--preflight-proof",type=Path)
    a=p.parse_args()
    if a.preflight:
        if a.validate_apk_sha or a.preflight_proof or a.apk or any(x is None for x in (a.src,a.out,a.ninja)):
            p.error("invalid preflight paths/mode")
        preflight(a.src,a.out,a.ninja,a.result,a.checkout)
    elif a.validate_apk_sha:
        if a.preflight_proof is None:p.error("missing graph preflight receipt")
        validate_receipt(json.loads(a.result.read_text()),a.checkout,a.validate_apk_sha,a.preflight_proof)
    else:
        if any(x is None for x in (a.src,a.out,a.ninja,a.apk,a.preflight_proof)):p.error("missing probe paths")
        # A bounded outer CI timeout must enter the source-restoration
        # finally block instead of leaving the baseline temporarily active.
        def interrupted(signum, frame):
            raise TimeoutError("Native frame gate interrupted by signal "+str(signum))
        signal.signal(signal.SIGTERM,interrupted)
        probe(a.src,a.out,a.ninja,a.apk,a.result,a.checkout,a.preflight_proof)

if __name__=="__main__":main()
