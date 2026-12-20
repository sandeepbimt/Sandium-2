#!/usr/bin/env python3
"""Pinned one-branch De-AMP streaming correction, post-response stage, no new policies."""
import argparse
import hashlib
from pathlib import Path

TARGET=Path('chrome/browser/sandium_deamp/body_sniffer_url_loader.cc')
PRE='f84bb2ef42dca913296fbd3078fb3ea8926c1efdc947a0fcce16191bd290919b'
OLD=b"""  if (bytes_remaining_in_buffer_) {
    SendReceivedBodyToClient();
    return;
  }

  CompleteSending();
}

void BodySnifferURLLoader::CompleteSending()"""
NEW=b"""  if (bytes_remaining_in_buffer_) {
    SendReceivedBodyToClient();
    return;
  }

  // An empty sniff prefix is not EOF. The normal forwarding path waits for
  // delayed bytes and completes only when the source is absent or reaches EOF.
  ForwardBodyToClient();
}

void BodySnifferURLLoader::CompleteSending()"""
POST='c117c5d108b733f91de00a3dfc93afda5b368f0ebffdb8b3f9e2bac11cf547a3'
def sha(b):return hashlib.sha256(b).hexdigest()
def rewrite(raw):
 if sha(raw)!=PRE or raw.count(OLD)!=1:raise ValueError('Exact generated source or unique tail anchor differs')
 out=raw.replace(OLD,NEW,1)
 if sha(out)!=POST or undo(out)!=raw:raise ValueError('Unexpected postimage or reversal mismatch')
 return out
def undo(raw):
 if sha(raw)!=POST or raw.count(NEW)!=1:raise ValueError('Exact correction postimage or reversal anchor differs')
 out=raw.replace(NEW,OLD,1)
 if sha(out)!=PRE:raise ValueError('Preimage reversal mismatch')
 return out
def stage(root,check=False):
 p=root/TARGET
 if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
  raise ValueError('Unexpected checkout target')
 original=p.read_bytes()
 generated=rewrite(original)
 if not check:
  import tempfile
  with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.sandium.empty-source.',delete=False) as temp:
   name=Path(temp.name)
   temp.write(generated)
  try:
   if p.read_bytes()!=original:raise ValueError('Checkout target changed during staging')
   name.replace(p)
  finally:name.unlink(missing_ok=True)
 print(f'SANDIUM_DEAMP_EMPTY_SOURCE_FORWARD_STAGED pre={PRE} post={POST} check={check}')
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('root',type=Path)
 parser.add_argument('--check',action='store_true')
 opts=parser.parse_args()
 stage(opts.root,opts.check)
