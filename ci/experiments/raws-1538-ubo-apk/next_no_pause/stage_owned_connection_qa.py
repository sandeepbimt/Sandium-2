"""Exact C75/C77 behavior held Android transport diagnostic. No scheduling or network changes.
Only one predeclared public Rust top-main GET navigation can activate numeric ATrace markers.
A fresh browser process per run and exact request->manager binding are required.
No URL, IP, host, certificate, cookies, headers, response body or DNS result is emitted."""
import argparse, hashlib, json, re
from pathlib import Path
TX="net/http/http_network_transaction.cc"
AM="net/http/http_stream_pool_attempt_manager.cc"
HDR="net/http/sandium_owned_connection_qa.h"
PRE={TX:"f0f9bb5013359c22ab7e844ef1c2c10e89d6d92256dfed61621dcd9d89fc33a9",
 AM:"fcb2dd2c0b2d8cce350af969129fc7c3aac4f20b5d4ffe103a20c3b4a8d0333b"}
URL="https://doc.rust-lang.org/book/ch08-01-vectors.html?sandiumbench=8dbca34b7c25-3-0-cold"
PHASES={1:"exact main GET network start",2:"exact transaction create stream",3:"exact stream creation result",
 10:"exact request-source to fresh attempt-manager binding",11:"QUIC attempt created and about to start",
 12:"QUIC classified slow",13:"TCP grace passed",14:"TCP grace cancellation",
 15:"TCP candidate about to start",16:"TCP attempt completion",17:"QUIC attempt completion",
 18:"manager shutting down",98:"ambiguous owner/shared manager/retry",99:"bounded marker limit reached"}
HEADER=r'''// Held QA-only numerical ATrace witness. No change to transport policy.
#ifndef NET_HTTP_SANDIUM_OWNED_CONNECTION_QA_H_
#define NET_HTTP_SANDIUM_OWNED_CONNECTION_QA_H_
#include "build/build_config.h"
#if BUILDFLAG(IS_ANDROID)
#include <android/trace.h>
#include <cstdint>
#include <cstdio>
#include "base/no_destructor.h"
#include "base/synchronization/lock.h"

namespace net::sandium_owned_connection_qa {
inline constexpr char kOwnedUrl[] =
    "https://doc.rust-lang.org/book/ch08-01-vectors.html?sandiumbench=8dbca34b7c25-3-0-cold";
struct State {
  base::Lock lock;
  uint32_t request = 0;
  uint32_t manager = 0;
  unsigned marks = 0;
  bool invalid = false;
};
inline State& GetState() {
  static base::NoDestructor<State> state;
  return *state;
}
// Caller owns lock; only bounded numeric scalars enter ATrace. 99 and 98 are
// terminal censor marks, not success. Never emit any URL or address.
inline void EmitLocked(State& s, int phase, int64_t delay, bool blocked,
                       bool timer, bool tcp_allowed, bool quic_allowed,
                       int tcp_state, unsigned slots, bool shutting,
                       int result) {
  if (s.marks >= 64) return;
  if (s.marks == 63) phase = 99;
  char name[124];
  int n = std::snprintf(
      name, sizeof(name),
      "SandiumConnQA.%d.%u.%u.%lld.%d.%d.%d.%d.%d.%u.%d.%d",
      phase, static_cast<unsigned>(s.request),
      static_cast<unsigned>(s.manager), static_cast<long long>(delay),
      blocked, timer, tcp_allowed, quic_allowed, tcp_state, slots, shutting,
      result);
  if (n > 0 && static_cast<unsigned>(n) < sizeof(name)) {
    ++s.marks;
    ATrace_beginSection(name);
    ATrace_endSection();
  }
}
inline void InvalidLocked(State& s) {
  if (s.invalid) return;
  EmitLocked(s, 98, -1, false, false, false, false, -1, 0, false, 0);
  s.invalid = true;
}
inline void Register(uint32_t request) {
  if (!request) return;
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.request) {
    InvalidLocked(s);
    return;
  }
  s.request = request;
  EmitLocked(s, 1, -1, false, false, false, false, -1, 0, false, 0);
}
inline void Tx(uint32_t request, int phase, int result) {
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.invalid || !s.request || s.request != request) return;
  EmitLocked(s, phase, -1, false, false, false, false, -1, 0, false, result);
}
inline void Bind(uint32_t request, uint32_t manager, bool fresh,
                 int64_t delay, bool blocked, bool timer, bool tcp_allowed,
                 bool quic_allowed, int tcp_state, unsigned slots,
                 bool shutting) {
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.invalid || !s.request) return;
  if (s.request != request) {
    if (s.manager && s.manager == manager) InvalidLocked(s);
    return;
  }
  // Never infer ownership by matching the origin alone. Also refuse earlier
  // jobs/preconnects/repeated bindings. A cold trial must own one new manager.
  if (!manager || !fresh || s.manager || shutting) {
    InvalidLocked(s);
    return;
  }
  s.manager = manager;
  EmitLocked(s, 10, delay, blocked, timer, tcp_allowed, quic_allowed,
             tcp_state, slots, shutting, 0);
}
inline void RejectIfShared(uint32_t manager) {
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.request && s.manager && s.manager == manager) InvalidLocked(s);
}
inline void Manager(uint32_t manager, int phase, int64_t delay, bool blocked,
                    bool timer, bool tcp_allowed, bool quic_allowed,
                    int tcp_state, unsigned slots, bool shutting, int result) {
  auto& s = GetState();
  base::AutoLock guard(s.lock);
  if (s.invalid || !s.request || !s.manager || s.manager != manager) return;
  EmitLocked(s, phase, delay, blocked, timer, tcp_allowed, quic_allowed,
             tcp_state, slots, shutting, result);
}
}  // namespace net::sandium_owned_connection_qa
#endif  // BUILDFLAG(IS_ANDROID)
#endif  // NET_HTTP_SANDIUM_OWNED_CONNECTION_QA_H_
'''
TX_COND='ATrace_isEnabled() && request_info->is_main_frame_navigation &&\n      request_info->method == "GET" &&\n      request_info->url.spec() == sandium_owned_connection_qa::kOwnedUrl'
TM_COND='ATrace_isEnabled() && request_ && request_->is_main_frame_navigation &&\n      request_->method == "GET" &&\n      request_->url.spec() == sandium_owned_connection_qa::kOwnedUrl'
ORIGIN='ATrace_isEnabled() && stream_key().destination().scheme() == "https" &&\n      stream_key().destination().host() == "doc.rust-lang.org" &&\n      stream_key().destination().port() == 443'
STATE='''tcp_based_attempt_delay_.InMilliseconds(), should_block_tcp_based_attempt_,
        tcp_based_attempt_delay_timer_.IsRunning(), CanUseTcpBasedProtocols(),
        CanUseQuic(), static_cast<int>(tcp_based_attempt_state_),
        static_cast<unsigned>(TotalTcpBasedAttemptCount()), is_shutting_down()'''
def manager_event(phase,result="0"):
 return '#if BUILDFLAG(IS_ANDROID)\n  if ('+ORIGIN+') {\n    sandium_owned_connection_qa::Manager(net_log_.source().id, '+str(phase)+',\n        '+STATE+', '+result+');\n  }\n#endif\n'
def tx_event(phase,result="0"):
 return '#if BUILDFLAG(IS_ANDROID)\n  if ('+TM_COND+') {\n    sandium_owned_connection_qa::Tx(net_log_.source().id, '+str(phase)+', '+result+');\n  }\n#endif\n'
register='#if BUILDFLAG(IS_ANDROID)\n  if ('+TX_COND+') {\n    sandium_owned_connection_qa::Register(net_log_.source().id);\n  }\n#endif\n'
preconnect='#if BUILDFLAG(IS_ANDROID)\n  if ('+ORIGIN+') {\n    sandium_owned_connection_qa::RejectIfShared(net_log_.source().id);\n  }\n#endif\n'
bind='#if BUILDFLAG(IS_ANDROID)\n  if ('+ORIGIN+') {\n    sandium_owned_connection_qa::Bind(job->request_net_log().source().id,\n        net_log_.source().id,\n        request_jobs_.empty() && preconnect_jobs_.empty() &&\n        !quic_attempt_ && !quic_attempt_result_.has_value() &&\n        TotalTcpBasedAttemptCount() == 0 &&\n        tcp_based_attempt_state_ == TcpBasedAttemptState::kNotStarted,\n        '+STATE+');\n  }\n#endif\n'
# Exact anchors unique in retained C75 post-HE3 source.
EDITS={
 TX:[
 ('#include "net/http/http_network_session.h"\n','#include "net/http/http_network_session.h"\n#include "net/http/sandium_owned_connection_qa.h"\n'),
 ('  net_log_ = net_log;\n','  net_log_ = net_log;\n'+register),
 ('int HttpNetworkTransaction::DoCreateStream() {\n','int HttpNetworkTransaction::DoCreateStream() {\n'+tx_event(2)),
 ('int HttpNetworkTransaction::DoCreateStreamComplete(int result) {\n','int HttpNetworkTransaction::DoCreateStreamComplete(int result) {\n'+tx_event(3,"result")),
 ],
 AM:[
 ('#include "net/http/http_stream_pool_tcp_based_attempt.h"\n','#include "net/http/http_stream_pool_tcp_based_attempt.h"\n#include "net/http/sandium_owned_connection_qa.h"\n'),
 ('void HttpStreamPool::AttemptManager::RequestStream(Job* job) {\n','void HttpStreamPool::AttemptManager::RequestStream(Job* job) {\n'+bind),
 ('void HttpStreamPool::AttemptManager::Preconnect(Job* job) {\n','void HttpStreamPool::AttemptManager::Preconnect(Job* job) {\n'+preconnect),
 ('void HttpStreamPool::AttemptManager::OnQuicAttemptSlow() {\n','void HttpStreamPool::AttemptManager::OnQuicAttemptSlow() {\n'+manager_event(12)),
 ('void HttpStreamPool::AttemptManager::OnTcpBasedAttemptDelayPassed() {\n','void HttpStreamPool::AttemptManager::OnTcpBasedAttemptDelayPassed() {\n'+manager_event(13)),
 ('void HttpStreamPool::AttemptManager::CancelTcpBasedAttemptDelayTimer() {\n','void HttpStreamPool::AttemptManager::CancelTcpBasedAttemptDelayTimer() {\n'+manager_event(14)),
 ('    quic_attempt_->Start();\n',manager_event(11)+'    quic_attempt_->Start();\n'),
 ('void HttpStreamPool::AttemptManager::CreateAndStartTcpBasedAttempt(\n    IPEndPoint ip_endpoint,\n    TcpBasedAttemptSlot* slot) {\n','void HttpStreamPool::AttemptManager::CreateAndStartTcpBasedAttempt(\n    IPEndPoint ip_endpoint,\n    TcpBasedAttemptSlot* slot) {\n'+manager_event(15)),
 ('void HttpStreamPool::AttemptManager::OnTcpBasedAttemptComplete(\n    TcpBasedAttempt* raw_attempt,\n    int rv) {\n','void HttpStreamPool::AttemptManager::OnTcpBasedAttemptComplete(\n    TcpBasedAttempt* raw_attempt,\n    int rv) {\n'+manager_event(16,"rv")),
 ('void HttpStreamPool::AttemptManager::OnQuicAttemptComplete(\n    QuicAttemptOutcome outcome) {\n','void HttpStreamPool::AttemptManager::OnQuicAttemptComplete(\n    QuicAttemptOutcome outcome) {\n'+manager_event(17,"outcome.result")),
 ('HttpStreamPool::AttemptManager::~AttemptManager() {\n','HttpStreamPool::AttemptManager::~AttemptManager() {\n'+manager_event(18)),
 ]}
def sha(b):return hashlib.sha256(b).hexdigest()
def require(v,m):
 if not v:raise ValueError(m)
def transform(rel,b):
 require(sha(b)==PRE[rel],"Reviewed input changed: "+rel)
 for old,new in EDITS[rel]:
  a,c=old.encode(),new.encode();require(b.count(a)==1,"Nonunique exact anchor: "+old[:45]);b=b.replace(a,c,1)
 return b
def undo(rel,b):
 for old,new in reversed(EDITS[rel]):
  a,c=old.encode(),new.encode();require(b.count(c)==1,"Nonunique inverse anchor");b=b.replace(c,a,1)
 require(sha(b)==PRE[rel],"Inverse mismatch "+rel);return b
def path(root,rel,exists=True):
 p=root/rel
 require(root.resolve()==root and p.resolve()==p and p.is_relative_to(root) and not p.is_symlink(),"Unsafe exact path "+rel)
 if exists:require(p.is_file(),"Missing "+rel)
 return p
def stage(root,mode):
 root=root.resolve(strict=True);out={}
 for rel in PRE:
  p=path(root,rel);b=p.read_bytes()
  if mode=="verify":
   old=undo(rel,b);require(transform(rel,old)==b,"Exact stage forward replay failed")
   out[rel]=b
  else:out[rel]=transform(rel,b)
 h=path(root,HDR,False)
 if mode=="verify":require(h.read_bytes()==HEADER.encode(),"Held QA header drift")
 else:require(not h.exists(),"Unexpected existing QA header")
 for k,b in out.items():require(sha(undo(k,b))==PRE[k],"No behavioral edits allowed")
 if mode=="apply":
  for k,b in out.items():
   p=path(root,k);require(sha(p.read_bytes())==PRE[k],"Concurrent change");p.write_bytes(b)
  with h.open('xb') as f:f.write(HEADER.encode())
 result={"status":"HELD_SOURCE_ONLY_NO_COMPILE_OR_RUNTIME","scope":"one exact top-main GET; source-ID binding; same-origin shared/reused/ambiguous manager or retries unscored; no packet or user data; force-stop before each leg", "url":URL,"pre":PRE,"post":{**{k:sha(b) for k,b in out.items()},HDR:sha(HEADER.encode())},"phases":PHASES,"mode":mode}
 print("SANDIUM_OWNED_CONNECTION_QA_"+mode.upper()+"="+json.dumps(result,sort_keys=True));return result
def main():
 a=argparse.ArgumentParser();a.add_argument("src",type=Path);g=a.add_mutually_exclusive_group();g.add_argument("--check",action="store_true");g.add_argument("--verify",action="store_true");x=a.parse_args()
 stage(x.src,"verify" if x.verify else "check" if x.check else "apply")
if __name__=="__main__":main()

