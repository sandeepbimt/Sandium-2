#!/usr/bin/env python3
"""Held add-on for exact C75/C77 owned transport QA. Diagnostic only, no policy changes.

Apply ONLY after exact pinned stage_owned_connection_qa.py, not directly to production.
Every marker is numeric, exact top-main URL -> fresh transport manager -> fresh DNS job.
Shared/preconnect/reused/retried/ambiguous owners are censored; no raw DNS data.
"""
import argparse, hashlib, json
from pathlib import Path
HDR="net/http/sandium_owned_connection_qa.h"
AM="net/http/http_stream_pool_attempt_manager.cc"
TX="net/http/http_network_transaction.cc"
JOB="net/dns/host_resolver_manager_job.cc"
TASK="net/dns/host_resolver_dns_task.cc"
RES="net/dns/dns_task_results_manager.cc"
BASE_STAGE_SHA="b5c9d59f31f984ad88c6127b65912c0ffcbb57ad02d7d8ce61170e053565d75b"
PRE={HDR:"01a36ae1bc951ea17c1b6ca28ca97ce063d7729ead9c48a0a6a3e9d8fe24ea3d",
 AM:"1ad1359baa2527613faf9fb9458195cc6ef37e376349672bbfdb266646099f58",
 JOB:"0c1cb9efe71f5874f42f8c7899bb1578c29d387edb274b82b225a5801d832de1",
 TASK:"e675c6a7da3e6b256c5552071cf83f5ace308b43aa363a12d11eed479d42f6b2",
 RES:"e8078016f6f5c2ad7cc2f58a7ae9efa9407c8be5f68e0c84d7663fa2ff986403"}
GUARDS={TX:"9358e056c30ba22acfd272db0058f0f022be301726e619e76d983c22e0930f1e"}
URL="https://doc.rust-lang.org/book/ch08-01-vectors.html?sandiumbench=8dbca34b7c25-3-0-cold"
PHASES={20:"exact manager begins service endpoint resolution, job may not bind on cache/reused path",
21:"fresh resolver job bound to exact manager; a=secure_dns_mode, b=query mask A1 AAAA2 HTTPS4",
22:"job RunNextTask a=task type (SYSTEM0 DNS1 SECURE_DNS2 DNS_PLATFORM10)",
23:"transaction start a=QTYPE1/28/65, b=attempt mode classic0 DoH1 platform2",
24:"transaction callback a=QTYPE,b=attempt mode,c=net_error,d=response_present",
25:"results manager receives completed transaction a=QTYPE,b=prior a_received,c=prior aaaa_received,d=prior metadata_ready",
26:"A-before-AAAA delay timer starts a=configured delay ms,b=metadata_ready,c=AAAA outstanding",
27:"delay completed a=timedout,b=elapsed ms,c=metadata_ready,d=AAAA response received",
28:"endpoint update a=nonempty,b=metadata_ready,c=AAAA response received,d=timedout",
29:"transport manager endpoint notification a=endpoint nonempty,b=crypto ready",
30:"transport manager resolver finished a=rv,b=endpoint nonempty,c=crypto ready",
31:"resolver task finish a=net_error,b=task type or -1",
99:"bounded marker cap terminal censor; connection QA 98 covers shared/ambiguous owner"}
HEADER_ADD=r'''
// DNS-specific companion: namespace shared only with exact owned connection QA.
// No names, addresses, resolver templates, endpoint contents or text are emitted.
inline void EmitDnsLocked(State& s, int phase, int64_t a, int64_t b,
                          int64_t c, int64_t d) {
  if (s.dns_marks >= 96) return;
  if (s.dns_marks == 95) {
    phase = 99;
    s.invalid = true;
  }
  char name[150];
  int n = std::snprintf(
      name, sizeof(name), "SandiumDnsQA.%d.%u.%u.%u.%lld.%lld.%lld.%lld",
      phase, static_cast<unsigned>(s.request), static_cast<unsigned>(s.manager),
      static_cast<unsigned>(s.dns_job), static_cast<long long>(a),
      static_cast<long long>(b), static_cast<long long>(c),
      static_cast<long long>(d));
  if (n > 0 && static_cast<unsigned>(n) < sizeof(name)) {
    ++s.dns_marks;
    ATrace_beginSection(name);
    ATrace_endSection();
  }
}
inline void BindDns(uint32_t manager, uint32_t job, bool fresh,
                    bool speculative, int mode, int qmask) {
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.invalid || !s.request || !s.manager) return;
  if (s.manager != manager) {
    if (s.dns_job && s.dns_job == job) InvalidLocked(s);
    return;
  }
  if (!job || !fresh || speculative || s.dns_job) {
    InvalidLocked(s);
    return;
  }
  s.dns_job = job;
  EmitDnsLocked(s, 21, mode, qmask, 0, 0);
}
inline void RejectDnsShared(uint32_t job) {
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.dns_job && s.dns_job == job) InvalidLocked(s);
}
inline void DnsJob(uint32_t job, int phase, int64_t a, int64_t b,
                   int64_t c, int64_t d) {
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.invalid || !s.request || !s.dns_job || s.dns_job != job) return;
  EmitDnsLocked(s, phase, a, b, c, d);
}
inline void DnsManager(uint32_t manager, int phase, int64_t a, int64_t b,
                       int64_t c, int64_t d) {
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.invalid || !s.request || !s.manager || s.manager != manager) return;
  EmitDnsLocked(s, phase, a, b, c, d);
}
'''
INCLUDE='#include "net/http/sandium_owned_connection_qa.h"\n'
def ev(fn,phase,values,indent=2):
 p=" "*indent
 return "#if BUILDFLAG(IS_ANDROID)\n"+p+"if (ATrace_isEnabled()) {\n"+p+"  sandium_owned_connection_qa::"+fn+"(net_log_.source().id, "+str(phase)+",\n"+p+"      "+values+");\n"+p+"}\n#endif\n"
def qmask():return "(key_.query_types.Has(DnsQueryType::A) ? 1 : 0) |\n        (key_.query_types.Has(DnsQueryType::AAAA) ? 2 : 0) |\n        (key_.query_types.Has(DnsQueryType::HTTPS) ? 4 : 0)"
BIND=r'''#if BUILDFLAG(IS_ANDROID)
  if (ATrace_isEnabled()) {
    sandium_owned_connection_qa::BindDns(
        request->net_log().source().id, net_log_.source().id,
        num_active_requests() == 0 && !is_running() && !dns_task_,
        request->parameters().is_speculative,
        static_cast<int>(key_.secure_dns_mode),
        (key_.query_types.Has(DnsQueryType::A) ? 1 : 0) |
            (key_.query_types.Has(DnsQueryType::AAAA) ? 2 : 0) |
            (key_.query_types.Has(DnsQueryType::HTTPS) ? 4 : 0));
  }
#endif
'''
SHARED=r'''#if BUILDFLAG(IS_ANDROID)
  if (ATrace_isEnabled()) {
    sandium_owned_connection_qa::RejectDnsShared(net_log_.source().id);
  }
#endif
'''
Q="query_type == DnsQueryType::A ? 1 :\n        (query_type == DnsQueryType::AAAA ? 28 :\n         (query_type == DnsQueryType::HTTPS ? 65 : 0))"
EDITS={
 HDR:[
 ("  unsigned marks = 0;\n","  unsigned marks = 0;\n  uint32_t dns_job = 0;\n  unsigned dns_marks = 0;\n"),
 ("}  // namespace net::sandium_owned_connection_qa\n",HEADER_ADD+"}  // namespace net::sandium_owned_connection_qa\n"),
 ],
 AM:[
 ("request_jobs_.empty() && preconnect_jobs_.empty() &&\n        !quic_attempt_", "request_jobs_.empty() && preconnect_jobs_.empty() &&\n        !service_endpoint_request_ && !service_endpoint_request_finished_ &&\n        !quic_attempt_"),
 ("  dns_resolution_start_time_ = base::TimeTicks::Now();\n",
  "  dns_resolution_start_time_ = base::TimeTicks::Now();\n"+ev("DnsManager",20,"0, 0, 0, 0")),
 ("void HttpStreamPool::AttemptManager::OnServiceEndpointsUpdated() {\n  if (is_shutting_down()) {\n    return;\n  }\n\n  CHECK(service_endpoint_request_);\n",
  "void HttpStreamPool::AttemptManager::OnServiceEndpointsUpdated() {\n  if (is_shutting_down()) {\n    return;\n  }\n\n  CHECK(service_endpoint_request_);\n"+ev("DnsManager",29,"!service_endpoint_request_->GetEndpointResults().empty(),\n      service_endpoint_request_->EndpointsCryptoReady(), 0, 0")),
 ("  CHECK(!service_endpoint_request_finished_);\n  CHECK(service_endpoint_request_);\n",
  "  CHECK(!service_endpoint_request_finished_);\n  CHECK(service_endpoint_request_);\n"+ev("DnsManager",30,"rv, !service_endpoint_request_->GetEndpointResults().empty(),\n      service_endpoint_request_->EndpointsCryptoReady(), 0")),
 ],
 JOB:[
 ('#include "net/dns/dns_client.h"\n','#include "net/dns/dns_client.h"\n'+INCLUDE),
 ("void HostResolverManager::Job::AddRequest(RequestImpl* request) {\n","void HostResolverManager::Job::AddRequest(RequestImpl* request) {\n"+SHARED),
 ("void HostResolverManager::Job::AddServiceEndpointRequest(\n    ServiceEndpointRequestImpl* request) {\n  CHECK_EQ(host_cache_, request->host_cache());\n",
  "void HostResolverManager::Job::AddServiceEndpointRequest(\n    ServiceEndpointRequestImpl* request) {\n  CHECK_EQ(host_cache_, request->host_cache());\n"+BIND),
 ("  tasks_.pop_front();\n  job_running_ = true;\n",
  "  tasks_.pop_front();\n  job_running_ = true;\n"+ev("DnsJob",22,"static_cast<int>(next_task), 0, 0, 0")),
 ("  net_log_.EndEventWithNetErrorCode(NetLogEventType::HOST_RESOLVER_MANAGER_JOB,\n                                    results.error());\n",
  ev("DnsJob",31,"results.error(), task_type.has_value() ? static_cast<int>(*task_type) : -1, 0, 0")+"  net_log_.EndEventWithNetErrorCode(NetLogEventType::HOST_RESOLVER_MANAGER_JOB,\n                                    results.error());\n"),
 ],
 TASK:[
 ('#include "net/dns/dns_client.h"\n','#include "net/dns/dns_client.h"\n'+INCLUDE),
 ("  DCHECK_NE(DnsQueryType::UNSPECIFIED, transaction_info->type);\n",
  "  DCHECK_NE(DnsQueryType::UNSPECIFIED, transaction_info->type);\n"+ev("DnsJob",23,"DnsQueryTypeToQtype(transaction_info->type),\n      static_cast<int>(attempt_mode_), 0, 0")),
 ("  CHECK(transaction_info_ptr);\n",
  "  CHECK(transaction_info_ptr);\n"+ev("DnsJob",24,"DnsQueryTypeToQtype(transaction_info_ptr->type),\n      static_cast<int>(attempt_mode_), net_error, response != nullptr")),
 ],
 RES:[
 ('#include "net/dns/dns_alias_utility.h"\n','#include "net/dns/dns_alias_utility.h"\n'+INCLUDE),
 ("  CHECK(query_types_.Has(query_type));\n",
  "  CHECK(query_types_.Has(query_type));\n"+ev("DnsJob",25,Q+", a_response_received_, aaaa_response_received_, IsMetadataReady()")),
 ("      resolution_delay_start_time_ = base::TimeTicks::Now();\n",
  "      resolution_delay_start_time_ = base::TimeTicks::Now();\n"+ev("DnsJob",26,"GetResolutionDelay().InMilliseconds(),\n      IsMetadataReady(), !aaaa_response_received_, 0",6)),
 ("void DnsTaskResultsManager::RecordResolutionDelayResult(bool timedout) {\n",
  "void DnsTaskResultsManager::RecordResolutionDelayResult(bool timedout) {\n"+ev("DnsJob",27,"timedout, (base::TimeTicks::Now() - resolution_delay_start_time_).InMilliseconds(),\n      IsMetadataReady(), aaaa_response_received_")),
 ("  delegate_->OnServiceEndpointsUpdated();\n}\n\nbool DnsTaskResultsManager::MaybeStopResolutionDelayTimer()",
  ev("DnsJob",28,"!current_endpoints_.empty(), IsMetadataReady(),\n      aaaa_response_received_, aaaa_resolution_delay_timed_out_")+"  delegate_->OnServiceEndpointsUpdated();\n}\n\nbool DnsTaskResultsManager::MaybeStopResolutionDelayTimer()"),
 ]}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
 if not v:raise ValueError(m)
def transform(rel,b):
 need(sha(b)==PRE[rel],"unexpected exact preimage "+rel)
 for old,new in EDITS[rel]:
  a,c=old.encode(),new.encode();need(b.count(a)==1,"nonunique exact preimage anchor "+rel+" "+old[:45]);b=b.replace(a,c,1)
 return b
def undo(rel,b):
 for old,new in reversed(EDITS[rel]):
  a,c=old.encode(),new.encode();need(b.count(c)==1,"nonunique inverse "+rel);b=b.replace(c,a,1)
 need(sha(b)==PRE[rel],"inverse differs "+rel);return b
def stage(root,mode):
 root=root.resolve(strict=True);out={}
 for k,h in GUARDS.items():
  p=root/k;need(p.resolve()==p and p.is_file() and not p.is_symlink() and sha(p.read_bytes())==h,"base connection QA guard mismatch "+k)
 for rel in PRE:
  p=root/rel;need(p.resolve()==p and p.is_file() and not p.is_symlink(),"unsafe or absent "+rel);b=p.read_bytes()
  if mode=="verify":need(transform(rel,undo(rel,b))==b,"forward replay mismatch "+rel);out[rel]=b
  else:out[rel]=transform(rel,b)
  need(sha(undo(rel,out[rel]))==PRE[rel],"inverse mismatch")
 if mode=="apply":
  for k in PRE:need(sha((root/k).read_bytes())==PRE[k],"preimage changed during transaction "+k)
  for k,b in out.items():(root/k).write_bytes(b)
 result={"status":"HELD_SOURCE_ONLY_NO_COMPILE_OR_RUNTIME","mode":mode,"base_connection_stage_sha256":BASE_STAGE_SHA,"exact_url":URL,"pre":PRE,"post":{k:sha(b) for k,b in out.items()},"guards":GUARDS,"phases":PHASES,"scope":"exact top-main source→fresh manager→fresh DNS job; shared/reused/ambiguous owner or incomplete marker sequence unscored. Numeric attempt-mode, QTYPE, timer, metadata/endpoint booleans, no raw DNS values. No transport/DNS/IPv6/ECH/HTTPS/DoH policy changes."}
 print("SANDIUM_OWNED_DNS_QA_"+mode.upper()+"="+json.dumps(result,sort_keys=True));return result
if __name__=="__main__":
 ap=argparse.ArgumentParser();ap.add_argument("src",type=Path);g=ap.add_mutually_exclusive_group();g.add_argument("--check",action="store_true");g.add_argument("--verify",action="store_true");a=ap.parse_args();stage(a.src,"verify" if a.verify else "check" if a.check else "apply")
