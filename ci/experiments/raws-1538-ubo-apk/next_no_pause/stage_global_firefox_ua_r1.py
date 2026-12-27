#!/usr/bin/env python3
"""Diagnostic-only Android Firefox 164 mobile UA; no engine, protocol, DNS,
privacy settings, renderer content policy or desktop-site mode change.
Exact Chromium 52bdd21723d5db0c9ab11716d38feac74828cf84 input.
"""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import tempfile
PRE = {'chrome/browser/android/content/content_utils.cc': '8e5b978b1498058147989cc61f2bc46f2d2b081d5fbddccf7fb453996d6a0e7a',
 'components/embedder_support/user_agent_utils.cc': 'b3eb390912deec66b1f56117e3164f25365938fc8b8748972b73403ecd5b1365',
 'components/embedder_support/user_agent_utils.h': '8ca0d6ed4f9af92817e63b1861688125c30ee6f6054715c5193c97d10adb99cb',
 'content/browser/client_hints/client_hints.cc': '75cc721c03e71eae36aac609d138dcaa4444544fe1ed8929ce42e971714000cf',
 'third_party/blink/renderer/core/frame/local_frame_client_impl.cc': 'dc511ecdad56778133003291e3500ac626f81e66ffa8eb9be06a49f86ea9b641'}
POST = {'chrome/browser/android/content/content_utils.cc': '5baf1c70343b912f7aacff7f6e7106540d9ffd2e3b62a45fc28486484cbe01be',
 'components/embedder_support/user_agent_utils.cc': '0f24d58ceafa2e06b981643a838390f6a248c938df8ada25f948f5ab6627037f',
 'components/embedder_support/user_agent_utils.h': 'b57997e917b6d8289b5ccd281ae131e9088fd02b792f78cd7ae35a0edceb3ba0',
 'content/browser/client_hints/client_hints.cc': 'ee37a7db865da977d4772eca4e1b57b1b0182fda33cc264c1fe6ea124abdef39',
 'third_party/blink/renderer/core/frame/local_frame_client_impl.cc': '44f156097cf79e10596e20c35ee13659cffcf26624c3ba6e5babb54adf39ab85'}
EDITS_B64 = {'chrome/browser/android/content/content_utils.cc': [('ICBjb25zdCBibGluazo6VXNlckFnZW50TWV0YWRhdGEgbWV0YWRhdGEgPQogICAgICBlbWJlZGRlcl9zdXBwb3J0OjpHZXRVc2VyQWdlbnRNZXRhZGF0YSgpOw==',
                                                      'ICBjb25zdCBibGluazo6VXNlckFnZW50TWV0YWRhdGEgbWV0YWRhdGEgPQogICAgICBlbWJlZGRlcl9zdXBwb3J0OjpHZXRTdG9ja1VzZXJBZ2VudE1ldGFkYXRhRm9yU2FuZGl1bVRyaWFsKCk7')],
 'components/embedder_support/user_agent_utils.cc': [('ICByZXR1cm4gR2V0VXNlckFnZW50SW50ZXJuYWwoKTsKfQ==',
                                                      'I2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQogIC8vIFNhbmRpdW0gZ2xvYmFsIG1vYmlsZSBGaXJlZm94LVVBIGV4cGVyaW1lbnQuIFRoZSBlbmdpbmUgaXMgc3RpbGwgQ2hyb21pdW07CiAgLy8ga2VlcCBleHBsaWNpdCBvdmVycmlkZXMgYW5kIGRlc2t0b3AvWFIgZm9ybSBmYWN0b3JzIHVudG91Y2hlZC4KICBpZiAoYmFzZTo6Q29tbWFuZExpbmU6OkZvckN1cnJlbnRQcm9jZXNzKCktPkhhc1N3aXRjaChrVXNlTW9iaWxlVXNlckFnZW50KSAmJgogICAgICAhYmFzZTo6YW5kcm9pZDo6ZGV2aWNlX2luZm86OmlzX2Rlc2t0b3AoKSAmJgogICAgICAhYmFzZTo6YW5kcm9pZDo6ZGV2aWNlX2luZm86OmlzX3hyKCkpIHsKICAgIHJldHVybiAiTW96aWxsYS81LjAgKEFuZHJvaWQgMTA7IE1vYmlsZTsgcnY6MTY0LjApIEdlY2tvLzE2NC4wIEZpcmVmb3gvMTY0LjAiOwogIH0KI2VuZGlmCiAgcmV0dXJuIEdldFVzZXJBZ2VudEludGVybmFsKCk7Cn0='),
                                                     ('Ymxpbms6OlVzZXJBZ2VudE1ldGFkYXRhIEdldFVzZXJBZ2VudE1ldGFkYXRhKGJvb2wgb25seV9sb3dfZW50cm9weV9jaCkgewogIGJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YSBtZXRhZGF0YTs=',
                                                      'I2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQpibGluazo6VXNlckFnZW50TWV0YWRhdGEgR2V0U3RvY2tVc2VyQWdlbnRNZXRhZGF0YUZvclNhbmRpdW1UcmlhbCgKICAgIGJvb2wgb25seV9sb3dfZW50cm9weV9jaCkgewojZWxzZQpibGluazo6VXNlckFnZW50TWV0YWRhdGEgR2V0VXNlckFnZW50TWV0YWRhdGEoYm9vbCBvbmx5X2xvd19lbnRyb3B5X2NoKSB7CiNlbmRpZgogIGJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YSBtZXRhZGF0YTs='),
                                                     ('ICBtZXRhZGF0YS5wbGF0Zm9ybV92ZXJzaW9uID0gR2V0UGxhdGZvcm1WZXJzaW9uKCk7CiAgcmV0dXJuIG1ldGFkYXRhOwp9CgpzdGQ6OnZlY3RvcjxzdGQ6OnN0cmluZz4gR2V0Rm9ybUZhY3RvcnNDbGllbnRIaW50KA==',
                                                      'ICBtZXRhZGF0YS5wbGF0Zm9ybV92ZXJzaW9uID0gR2V0UGxhdGZvcm1WZXJzaW9uKCk7CiAgcmV0dXJuIG1ldGFkYXRhOwp9CgojaWYgQlVJTERGTEFHKElTX0FORFJPSUQpCmJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YSBHZXRVc2VyQWdlbnRNZXRhZGF0YShib29sIG9ubHlfbG93X2VudHJvcHlfY2gpIHsKICAvLyBCbGFuayBtZXRhZGF0YSBpcyBwcm9wYWdhdGVkIHRvIHNlcnZpY2Uvc2hhcmVkIHdvcmtlcnMgYW5kIHJlbmRlcmVyCiAgLy8gaW5pdGlhbGl6YXRpb24uIFdpcmUgVUEtQ0ggaXMgb21pdHRlZCBieSB0aGUgYnJvd3NlciBhbmQgZnJhbWUgcGF0aHMuCiAgaWYgKEdldFVzZXJBZ2VudCgpID09CiAgICAgICJNb3ppbGxhLzUuMCAoQW5kcm9pZCAxMDsgTW9iaWxlOyBydjoxNjQuMCkgR2Vja28vMTY0LjAgRmlyZWZveC8xNjQuMCIpIHsKICAgIHJldHVybiBibGluazo6VXNlckFnZW50TWV0YWRhdGEoKTsKICB9CiAgcmV0dXJuIEdldFN0b2NrVXNlckFnZW50TWV0YWRhdGFGb3JTYW5kaXVtVHJpYWwob25seV9sb3dfZW50cm9weV9jaCk7Cn0KI2VuZGlmCgpzdGQ6OnZlY3RvcjxzdGQ6OnN0cmluZz4gR2V0Rm9ybUZhY3RvcnNDbGllbnRIaW50KA==')],
 'components/embedder_support/user_agent_utils.h': [('Ymxpbms6OlVzZXJBZ2VudE1ldGFkYXRhIEdldFVzZXJBZ2VudE1ldGFkYXRhKGJvb2wgb25seV9sb3dfZW50cm9weV9jaCA9IGZhbHNlKTsK',
                                                     'Ymxpbms6OlVzZXJBZ2VudE1ldGFkYXRhIEdldFVzZXJBZ2VudE1ldGFkYXRhKGJvb2wgb25seV9sb3dfZW50cm9weV9jaCA9IGZhbHNlKTsKI2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQovLyBTYW5kaXVtIGRpYWdub3N0aWMtb25seSBGaXJlZm94IFVBIGV4cGVyaW1lbnQ6IGV4cGxpY2l0IGRlc2t0b3Agc2l0ZSBrZWVwcwovLyB0aGUgdW5tb2RpZmllZCBDaHJvbWl1bSBtZXRhZGF0YS4KYmxpbms6OlVzZXJBZ2VudE1ldGFkYXRhIEdldFN0b2NrVXNlckFnZW50TWV0YWRhdGFGb3JTYW5kaXVtVHJpYWwoCiAgICBib29sIG9ubHlfbG93X2VudHJvcHlfY2ggPSBmYWxzZSk7CiNlbmRpZgo=')],
 'content/browser/client_hints/client_hints.cc': [('ICBpZiAoIWRpc2FibGVfZHVlX3RvX2N1c3RvbV91YSkgewogICAgaWYgKCF1YV9tZXRhZGF0YS5oYXNfdmFsdWUoKSkKICAgICAgdWFfbWV0YWRhdGEgPSBkZWxlZ2F0ZS0+R2V0VXNlckFnZW50TWV0YWRhdGEoKTs=',
                                                   'I2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQogIC8vIE9taXQsIHJhdGhlciB0aGFuIGVtaXQgZW1wdHksIFVBIGNsaWVudCBoaW50cyBmb3IgdGhlIGdsb2JhbCBGaXJlZm94LVVBCiAgLy8gdHJpYWwuIFByZXNlcnZlIGV4cGxpY2l0IFdlYkNvbnRlbnRzL0RldlRvb2xzIG1ldGFkYXRhIG92ZXJyaWRlcy4KICBpZiAoIWRpc2FibGVfZHVlX3RvX2N1c3RvbV91YSAmJiAhdWFfbWV0YWRhdGEuaGFzX3ZhbHVlKCkgJiYKICAgICAgIWlzX3VhX292ZXJyaWRlX29uICYmCiAgICAgIEdldENvbnRlbnRDbGllbnQoKS0+YnJvd3NlcigpLT5HZXRVc2VyQWdlbnQoKSA9PQogICAgICAgICAgIk1vemlsbGEvNS4wIChBbmRyb2lkIDEwOyBNb2JpbGU7IHJ2OjE2NC4wKSBHZWNrby8xNjQuMCBGaXJlZm94LzE2NC4wIikgewogICAgZGlzYWJsZV9kdWVfdG9fY3VzdG9tX3VhID0gdHJ1ZTsKICB9CiNlbmRpZgoKICBpZiAoIWRpc2FibGVfZHVlX3RvX2N1c3RvbV91YSkgewogICAgaWYgKCF1YV9tZXRhZGF0YS5oYXNfdmFsdWUoKSkKICAgICAgdWFfbWV0YWRhdGEgPSBkZWxlZ2F0ZS0+R2V0VXNlckFnZW50TWV0YWRhdGEoKTs=')],
 'third_party/blink/renderer/core/frame/local_frame_client_impl.cc': [('ICBzdGQ6Om9wdGlvbmFsPGJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YT4gdXNlcl9hZ2VudF9tZXRhZGF0YSA9CiAgICAgIHVhX292ZXJyaWRlX29uID8gd2ViX2ZyYW1lXy0+Q2xpZW50KCktPlVzZXJBZ2VudE1ldGFkYXRhT3ZlcnJpZGUoKQogICAgICAgICAgICAgICAgICAgICA6IFBsYXRmb3JtOjpDdXJyZW50KCktPlVzZXJBZ2VudE1ldGFkYXRhKCk7CgogIERvY3VtZW50KiBkb2N1bWVudCA9IHdlYl9mcmFtZV8tPkdldERvY3VtZW50KCk7',
                                                                       'ICBzdGQ6Om9wdGlvbmFsPGJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YT4gdXNlcl9hZ2VudF9tZXRhZGF0YSA9CiAgICAgIHVhX292ZXJyaWRlX29uID8gd2ViX2ZyYW1lXy0+Q2xpZW50KCktPlVzZXJBZ2VudE1ldGFkYXRhT3ZlcnJpZGUoKQogICAgICAgICAgICAgICAgICAgICA6IFBsYXRmb3JtOjpDdXJyZW50KCktPlVzZXJBZ2VudE1ldGFkYXRhKCk7CgojaWYgQlVJTERGTEFHKElTX0FORFJPSUQpCiAgLy8gTm8gVUEtQ0ggZm9yIHRoZSBkZWZhdWx0IFNhbmRpdW0gRmlyZWZveC1VQSB0cmlhbDogbnVsbG9wdCBhbHNvIGluZm9ybXMKICAvLyBGcmFtZUZldGNoQ29udGV4dCBhbmQga2VlcHMgQ2hyb21pdW0gYnJhbmRzIG91dCBvZiBuYXZpZ2F0b3IgVUEgbWV0YWRhdGEuCiAgLy8gTGVhdmUgZGVza3RvcCBvdmVycmlkZXMgYW5kIERldlRvb2xzIHByb2JpbmcgaW50YWN0LgogIGlmICghdWFfb3ZlcnJpZGVfb24gJiYKICAgICAgVXNlckFnZW50KCkgPT0KICAgICAgICAgICJNb3ppbGxhLzUuMCAoQW5kcm9pZCAxMDsgTW9iaWxlOyBydjoxNjQuMCkgR2Vja28vMTY0LjAgRmlyZWZveC8xNjQuMCIpIHsKICAgIHVzZXJfYWdlbnRfbWV0YWRhdGEucmVzZXQoKTsKICB9CiNlbmRpZgoKICBEb2N1bWVudCogZG9jdW1lbnQgPSB3ZWJfZnJhbWVfLT5HZXREb2N1bWVudCgpOw==')]}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stage(root, mode):
    root = root.resolve(strict=True)
    changes = []
    for name, expected in PRE.items():
        path = root / name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Invalid pinned file: {name}")
        before = path.read_bytes()
        if mode == "verify":
            if sha(before) != POST[name]:
                raise ValueError(f"Unexpected verified postimage: {name} {sha(before)}")
            continue
        if sha(before) != expected:
            raise ValueError(f"Unexpected pinned preimage: {name} {sha(before)}")
        after = before
        for a, b in EDITS_B64[name]:
            a, b = base64.b64decode(a), base64.b64decode(b)
            if after.count(a) != 1:
                raise ValueError(f"Unexpected exact anchor: {name}")
            after = after.replace(a, b, 1)
        if sha(after) != POST[name]:
            raise ValueError(f"Unexpected postimage: {name}")
        changes.append((path, before, after))
    if mode == "apply":
        # Preflight all exact pins and anchors before any edit.
        for path, before, after in changes:
            if path.read_bytes() != before:
                raise ValueError(f"Source changed during stage: {path}")
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".sandium-firefox-ua-", delete=False) as f:
                f.write(after)
                tmp = Path(f.name)
            try:
                os.chmod(tmp, path.stat().st_mode & 0o777)
                if path.read_bytes() != before:
                    raise ValueError(f"Source changed during write: {path}")
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
        stage(root, "verify")
    print(f"SANDIUM_GLOBAL_FIREFOX_UA_R1_{mode.upper()}_PASS")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.src, "check" if args.check else "verify" if args.verify else "apply")
