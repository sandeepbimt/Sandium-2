#!/usr/bin/env python3
"""Experimental global Firefox Android 17 mobile UA plus exact Google Search
capability from the reviewed Search-only leaf. No partner codes, additional
header destinations, DNS, transport, identity overrides, or profile changes.
Both source leaves are mechanically composed; the shared client hints source
is independently verified in both application orders.
"""
from pathlib import Path
import argparse, base64, hashlib, json, os, tempfile
PRE = {'chrome/browser/android/content/content_utils.cc': '8e5b978b1498058147989cc61f2bc46f2d2b081d5fbddccf7fb453996d6a0e7a',
 'chrome/browser/chrome_content_browser_client.cc': '870b015a31ef53316189ec581f70978a1d18dc9c3dd0a6ae732196a3fdabb76b',
 'chrome/browser/chrome_content_browser_client.h': 'c4d7b5023942127bbbf9ab19e82a18c16dc9827d547a84e569b814ef33e04bb9',
 'components/embedder_support/user_agent_utils.cc': 'b3eb390912deec66b1f56117e3164f25365938fc8b8748972b73403ecd5b1365',
 'components/embedder_support/user_agent_utils.h': '8ca0d6ed4f9af92817e63b1861688125c30ee6f6054715c5193c97d10adb99cb',
 'content/browser/client_hints/client_hints.cc': '75cc721c03e71eae36aac609d138dcaa4444544fe1ed8929ce42e971714000cf',
 'content/browser/renderer_host/navigation_request.cc': 'ad2c65d941fc0df1d742ec1b91db9e09c9dee36f098319e0ce870a5dcfd2ea23',
 'content/browser/renderer_host/navigation_request.h': 'aaceba61fa85cff430a4a872ae66ad99dba389ad90f617b70876f5750f172640',
 'content/public/browser/content_browser_client.cc': '4872bcd769c1bb791f55864ac51d447d07b120f98aa90972804581275b1fd7ac',
 'content/public/browser/content_browser_client.h': '16ebb69cb8df708614302e8c2d3a1d134f1e0db50ae9217d8bacc651185f05af',
 'third_party/blink/renderer/core/frame/local_frame_client_impl.cc': 'dc511ecdad56778133003291e3500ac626f81e66ffa8eb9be06a49f86ea9b641'}
POST = {'chrome/browser/android/content/content_utils.cc': '5baf1c70343b912f7aacff7f6e7106540d9ffd2e3b62a45fc28486484cbe01be',
 'chrome/browser/chrome_content_browser_client.cc': 'ac2d95793d2c57918794a2a2eb4f6ae660c7aa9e34c6e980798717cf8900aef1',
 'chrome/browser/chrome_content_browser_client.h': '9b34ead5fa73bf0130cb544819c4bc7c2bdaad7a5825d0fb21c45c9ccdbacd2a',
 'components/embedder_support/user_agent_utils.cc': '51b765026f984f059c1f82e52424b3a8789a65cd91eb4ac42104de5953ead72a',
 'components/embedder_support/user_agent_utils.h': 'b57997e917b6d8289b5ccd281ae131e9088fd02b792f78cd7ae35a0edceb3ba0',
 'content/browser/client_hints/client_hints.cc': '6b20b34979722938dc03ca78af3e187cb2c15f52ebdd2571cec72a87ccb85dba',
 'content/browser/renderer_host/navigation_request.cc': '1cc4705334a62234112a50428ae3180a5a4a56db1bbdcd1926539e02e13bf481',
 'content/browser/renderer_host/navigation_request.h': '272b526e1f622e4c3cc06eb2ea3541d52f2557845c622bbce6c94769c5cfde4a',
 'content/public/browser/content_browser_client.cc': '673966a49fef2d626e04acbd5f7490016a6bc55c3fe6f4ae2fbf1916a64489bd',
 'content/public/browser/content_browser_client.h': '1e82683c7105406a763c705c81bfd69102f98cdd8c13bab338f9cb5f4ac650d1',
 'third_party/blink/renderer/core/frame/local_frame_client_impl.cc': '06d9fc84ca6b8a1e6e8f27e21988b70e0a1b60fe2078eec783cc5756f4b11c95'}
EDITS_B64 = {'chrome/browser/android/content/content_utils.cc': [('ICBjb25zdCBibGluazo6VXNlckFnZW50TWV0YWRhdGEgbWV0YWRhdGEgPQogICAgICBlbWJlZGRlcl9zdXBwb3J0OjpHZXRVc2VyQWdlbnRNZXRhZGF0YSgpOw==',
                                                      'ICBjb25zdCBibGluazo6VXNlckFnZW50TWV0YWRhdGEgbWV0YWRhdGEgPQogICAgICBlbWJlZGRlcl9zdXBwb3J0OjpHZXRTdG9ja1VzZXJBZ2VudE1ldGFkYXRhRm9yU2FuZGl1bVRyaWFsKCk7')],
 'chrome/browser/chrome_content_browser_client.cc': [('c3RkOjpzdHJpbmcgQ2hyb21lQ29udGVudEJyb3dzZXJDbGllbnQ6OkdldFVzZXJBZ2VudCgpIHsKICByZXR1cm4gZW1iZWRkZXJfc3VwcG9ydDo6R2V0VXNlckFnZW50KCk7Cn0K',
                                                      'c3RkOjpzdHJpbmcgQ2hyb21lQ29udGVudEJyb3dzZXJDbGllbnQ6OkdldFVzZXJBZ2VudCgpIHsKICByZXR1cm4gZW1iZWRkZXJfc3VwcG9ydDo6R2V0VXNlckFnZW50KCk7Cn0KCnN0ZDo6c3RyaW5nIENocm9tZUNvbnRlbnRCcm93c2VyQ2xpZW50OjpHZXRTYW5kaXVtU2VhcmNoV2lyZVVzZXJBZ2VudCgKICAgIGNvbnRlbnQ6OldlYkNvbnRlbnRzKiBjb250ZW50cywgY29uc3QgR1VSTCYgdXJsKSB7CiNpZiBCVUlMREZMQUcoSVNfQU5EUk9JRCkKICAvLyBPbmx5IG9yZGluYXJ5IEdvb2dsZSB0ZXh0IHNlYXJjaCBpbiBhIHJlZ3VsYXIgU2FuZGl1bSB0YWIuCiAgaWYgKGVtYmVkZGVyX3N1cHBvcnQ6OkdldFVzZXJBZ2VudEZyb21Db21tYW5kTGluZSgpLmhhc192YWx1ZSgpIHx8CiAgICAgICFjb250ZW50cyB8fCAhVGFiQW5kcm9pZDo6RnJvbVdlYkNvbnRlbnRzKGNvbnRlbnRzKSB8fAogICAgICAhY29udGVudHMtPkdldERlbGVnYXRlKCkgfHwgIXVybC5TY2hlbWVJcygiaHR0cHMiKSB8fAogICAgICB1cmwuaG9zdCgpICE9ICJ3d3cuZ29vZ2xlLmNvbSIgfHwgdXJsLnBhdGgoKSAhPSAiL3NlYXJjaCIgfHwKICAgICAgdXJsLmhhc191c2VybmFtZSgpIHx8IHVybC5oYXNfcGFzc3dvcmQoKSB8fCB1cmwuaGFzX3BvcnQoKSB8fAogICAgICB1cmwuaGFzX3JlZigpKSB7CiAgICByZXR1cm4gc3RkOjpzdHJpbmcoKTsKICB9CiAgYXV0byogZGVsZWdhdGUgPSBzdGF0aWNfY2FzdDxhbmRyb2lkOjpUYWJXZWJDb250ZW50c0RlbGVnYXRlQW5kcm9pZCo+KAogICAgICBjb250ZW50cy0+R2V0RGVsZWdhdGUoKSk7CiAgaWYgKGRlbGVnYXRlLT5Jc0N1c3RvbVRhYigpKQogICAgcmV0dXJuIHN0ZDo6c3RyaW5nKCk7CiAgYXV0byogcHJvZmlsZSA9IFByb2ZpbGU6OkZyb21Ccm93c2VyQ29udGV4dChjb250ZW50cy0+R2V0QnJvd3NlckNvbnRleHQoKSk7CiAgaWYgKHByb2ZpbGUtPklzT2ZmVGhlUmVjb3JkKCkgfHwKICAgICAgIXByb2ZpbGUtPkdldFByZWZzKCktPkdldEJvb2xlYW4oCiAgICAgICAgICBzYW5kaXVtOjphZGJsb2NrX25hdGl2ZTo6a1Jhd1NHb29nbGVEZUFtcFByZWYpKSB7CiAgICByZXR1cm4gc3RkOjpzdHJpbmcoKTsKICB9CiAgc3RkOjpzdHJpbmcgcXVlcnk7CiAgaWYgKCFuZXQ6OkdldFZhbHVlRm9yS2V5SW5RdWVyeSh1cmwsICJxIiwgJnF1ZXJ5KSB8fCBxdWVyeS5lbXB0eSgpIHx8CiAgICAgIG5ldDo6R2V0VmFsdWVGb3JLZXlJblF1ZXJ5KHVybCwgInRibSIsIG51bGxwdHIpIHx8CiAgICAgIG5ldDo6R2V0VmFsdWVGb3JLZXlJblF1ZXJ5KHVybCwgInVkbSIsIG51bGxwdHIpIHx8CiAgICAgIG5ldDo6R2V0VmFsdWVGb3JLZXlJblF1ZXJ5KHVybCwgImtnbWlkIiwgbnVsbHB0cikgfHwKICAgICAgbmV0OjpHZXRWYWx1ZUZvcktleUluUXVlcnkodXJsLCAiaWJwIiwgbnVsbHB0cikpIHsKICAgIHJldHVybiBzdGQ6OnN0cmluZygpOwogIH0KICAvLyBFeGFjdCBGaXJlZm94IEFuZHJvaWQgd2lyZSBVQSB1c2VkIGluIHRoZSAjMTk5OCBjb250cm9sbGVkIEEvQi4KICByZXR1cm4gIk1vemlsbGEvNS4wIChBbmRyb2lkIDE3OyBNb2JpbGU7IHJ2OjE2NC4wKSBHZWNrby8xNjQuMCBGaXJlZm94LzE2NC4wIjsKI2Vsc2UKICByZXR1cm4gc3RkOjpzdHJpbmcoKTsKI2VuZGlmCn0K')],
 'chrome/browser/chrome_content_browser_client.h': [('ICBzdGQ6OnN0cmluZyBHZXRVc2VyQWdlbnQoKSBvdmVycmlkZTsK',
                                                     'ICBzdGQ6OnN0cmluZyBHZXRVc2VyQWdlbnQoKSBvdmVycmlkZTsKICBzdGQ6OnN0cmluZyBHZXRTYW5kaXVtU2VhcmNoV2lyZVVzZXJBZ2VudCgKICAgICAgY29udGVudDo6V2ViQ29udGVudHMqIGNvbnRlbnRzLCBjb25zdCBHVVJMJiB1cmwpIG92ZXJyaWRlOwo=')],
 'components/embedder_support/user_agent_utils.cc': [('ICByZXR1cm4gR2V0VXNlckFnZW50SW50ZXJuYWwoKTsKfQ==',
                                                      'I2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQogIC8vIFNhbmRpdW0gZ2xvYmFsIG1vYmlsZSBGaXJlZm94LVVBIGV4cGVyaW1lbnQuIFRoZSBlbmdpbmUgaXMgc3RpbGwgQ2hyb21pdW07CiAgLy8ga2VlcCBleHBsaWNpdCBvdmVycmlkZXMgYW5kIGRlc2t0b3AvWFIgZm9ybSBmYWN0b3JzIHVudG91Y2hlZC4KICBpZiAoYmFzZTo6Q29tbWFuZExpbmU6OkZvckN1cnJlbnRQcm9jZXNzKCktPkhhc1N3aXRjaChrVXNlTW9iaWxlVXNlckFnZW50KSAmJgogICAgICAhYmFzZTo6YW5kcm9pZDo6ZGV2aWNlX2luZm86OmlzX2Rlc2t0b3AoKSAmJgogICAgICAhYmFzZTo6YW5kcm9pZDo6ZGV2aWNlX2luZm86OmlzX3hyKCkpIHsKICAgIHJldHVybiAiTW96aWxsYS81LjAgKEFuZHJvaWQgMTc7IE1vYmlsZTsgcnY6MTY0LjApIEdlY2tvLzE2NC4wIEZpcmVmb3gvMTY0LjAiOwogIH0KI2VuZGlmCiAgcmV0dXJuIEdldFVzZXJBZ2VudEludGVybmFsKCk7Cn0='),
                                                     ('Ymxpbms6OlVzZXJBZ2VudE1ldGFkYXRhIEdldFVzZXJBZ2VudE1ldGFkYXRhKGJvb2wgb25seV9sb3dfZW50cm9weV9jaCkgewogIGJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YSBtZXRhZGF0YTs=',
                                                      'I2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQpibGluazo6VXNlckFnZW50TWV0YWRhdGEgR2V0U3RvY2tVc2VyQWdlbnRNZXRhZGF0YUZvclNhbmRpdW1UcmlhbCgKICAgIGJvb2wgb25seV9sb3dfZW50cm9weV9jaCkgewojZWxzZQpibGluazo6VXNlckFnZW50TWV0YWRhdGEgR2V0VXNlckFnZW50TWV0YWRhdGEoYm9vbCBvbmx5X2xvd19lbnRyb3B5X2NoKSB7CiNlbmRpZgogIGJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YSBtZXRhZGF0YTs='),
                                                     ('ICBtZXRhZGF0YS5wbGF0Zm9ybV92ZXJzaW9uID0gR2V0UGxhdGZvcm1WZXJzaW9uKCk7CiAgcmV0dXJuIG1ldGFkYXRhOwp9CgpzdGQ6OnZlY3RvcjxzdGQ6OnN0cmluZz4gR2V0Rm9ybUZhY3RvcnNDbGllbnRIaW50KA==',
                                                      'ICBtZXRhZGF0YS5wbGF0Zm9ybV92ZXJzaW9uID0gR2V0UGxhdGZvcm1WZXJzaW9uKCk7CiAgcmV0dXJuIG1ldGFkYXRhOwp9CgojaWYgQlVJTERGTEFHKElTX0FORFJPSUQpCmJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YSBHZXRVc2VyQWdlbnRNZXRhZGF0YShib29sIG9ubHlfbG93X2VudHJvcHlfY2gpIHsKICAvLyBCbGFuayBtZXRhZGF0YSBpcyBwcm9wYWdhdGVkIHRvIHNlcnZpY2Uvc2hhcmVkIHdvcmtlcnMgYW5kIHJlbmRlcmVyCiAgLy8gaW5pdGlhbGl6YXRpb24uIFdpcmUgVUEtQ0ggaXMgb21pdHRlZCBieSB0aGUgYnJvd3NlciBhbmQgZnJhbWUgcGF0aHMuCiAgaWYgKEdldFVzZXJBZ2VudCgpID09CiAgICAgICJNb3ppbGxhLzUuMCAoQW5kcm9pZCAxNzsgTW9iaWxlOyBydjoxNjQuMCkgR2Vja28vMTY0LjAgRmlyZWZveC8xNjQuMCIpIHsKICAgIHJldHVybiBibGluazo6VXNlckFnZW50TWV0YWRhdGEoKTsKICB9CiAgcmV0dXJuIEdldFN0b2NrVXNlckFnZW50TWV0YWRhdGFGb3JTYW5kaXVtVHJpYWwob25seV9sb3dfZW50cm9weV9jaCk7Cn0KI2VuZGlmCgpzdGQ6OnZlY3RvcjxzdGQ6OnN0cmluZz4gR2V0Rm9ybUZhY3RvcnNDbGllbnRIaW50KA==')],
 'components/embedder_support/user_agent_utils.h': [('Ymxpbms6OlVzZXJBZ2VudE1ldGFkYXRhIEdldFVzZXJBZ2VudE1ldGFkYXRhKGJvb2wgb25seV9sb3dfZW50cm9weV9jaCA9IGZhbHNlKTsK',
                                                     'Ymxpbms6OlVzZXJBZ2VudE1ldGFkYXRhIEdldFVzZXJBZ2VudE1ldGFkYXRhKGJvb2wgb25seV9sb3dfZW50cm9weV9jaCA9IGZhbHNlKTsKI2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQovLyBTYW5kaXVtIGRpYWdub3N0aWMtb25seSBGaXJlZm94IFVBIGV4cGVyaW1lbnQ6IGV4cGxpY2l0IGRlc2t0b3Agc2l0ZSBrZWVwcwovLyB0aGUgdW5tb2RpZmllZCBDaHJvbWl1bSBtZXRhZGF0YS4KYmxpbms6OlVzZXJBZ2VudE1ldGFkYXRhIEdldFN0b2NrVXNlckFnZW50TWV0YWRhdGFGb3JTYW5kaXVtVHJpYWwoCiAgICBib29sIG9ubHlfbG93X2VudHJvcHlfY2ggPSBmYWxzZSk7CiNlbmRpZgo=')],
 'content/browser/client_hints/client_hints.cc': [('ICBpZiAoIWRpc2FibGVfZHVlX3RvX2N1c3RvbV91YSkgewogICAgaWYgKCF1YV9tZXRhZGF0YS5oYXNfdmFsdWUoKSkKICAgICAgdWFfbWV0YWRhdGEgPSBkZWxlZ2F0ZS0+R2V0VXNlckFnZW50TWV0YWRhdGEoKTs=',
                                                   'I2lmIEJVSUxERkxBRyhJU19BTkRST0lEKQogIC8vIE9taXQsIHJhdGhlciB0aGFuIGVtaXQgZW1wdHksIFVBIGNsaWVudCBoaW50cyBmb3IgdGhlIGdsb2JhbCBGaXJlZm94LVVBCiAgLy8gdHJpYWwuIFByZXNlcnZlIGV4cGxpY2l0IFdlYkNvbnRlbnRzL0RldlRvb2xzIG1ldGFkYXRhIG92ZXJyaWRlcy4KICBpZiAoIWRpc2FibGVfZHVlX3RvX2N1c3RvbV91YSAmJiAhdWFfbWV0YWRhdGEuaGFzX3ZhbHVlKCkgJiYKICAgICAgIWlzX3VhX292ZXJyaWRlX29uICYmCiAgICAgIEdldENvbnRlbnRDbGllbnQoKS0+YnJvd3NlcigpLT5HZXRVc2VyQWdlbnQoKSA9PQogICAgICAgICAgIk1vemlsbGEvNS4wIChBbmRyb2lkIDE3OyBNb2JpbGU7IHJ2OjE2NC4wKSBHZWNrby8xNjQuMCBGaXJlZm94LzE2NC4wIikgewogICAgZGlzYWJsZV9kdWVfdG9fY3VzdG9tX3VhID0gdHJ1ZTsKICB9CiNlbmRpZgoKICBpZiAoIWRpc2FibGVfZHVlX3RvX2N1c3RvbV91YSkgewogICAgaWYgKCF1YV9tZXRhZGF0YS5oYXNfdmFsdWUoKSkKICAgICAgdWFfbWV0YWRhdGEgPSBkZWxlZ2F0ZS0+R2V0VXNlckFnZW50TWV0YWRhdGEoKTs='),
                                                  ('I2luY2x1ZGUgImNvbnRlbnQvYnJvd3Nlci9jbGllbnRfaGludHMvY2xpZW50X2hpbnRzLmgiCg==',
                                                   'I2luY2x1ZGUgImNvbnRlbnQvYnJvd3Nlci9jbGllbnRfaGludHMvY2xpZW50X2hpbnRzLmgiCiNpbmNsdWRlICJjb250ZW50L2Jyb3dzZXIvcmVuZGVyZXJfaG9zdC9uYXZpZ2F0aW9uX3JlcXVlc3QuaCIK'),
                                                  ('ICBBZGRSZXF1ZXN0Q2xpZW50SGludHNIZWFkZXJzKAogICAgICBvcmlnaW4sIGhlYWRlcnMsIGNvbnRleHQsIGRlbGVnYXRlLCBpc191YV9vdmVycmlkZV9vbiwgZnJhbWVfdHJlZV9ub2RlLAogICAgICBjb250YWluZXJfcG9saWN5LCAvKmZ0bl9mb3JfZGV2dG9vbHNfb3ZlcnJpZGU9Ki9mcmFtZV90cmVlX25vZGUpOwp9Cg==',
                                                   'ICBBZGRSZXF1ZXN0Q2xpZW50SGludHNIZWFkZXJzKAogICAgICBvcmlnaW4sIGhlYWRlcnMsIGNvbnRleHQsIGRlbGVnYXRlLCBpc191YV9vdmVycmlkZV9vbiwgZnJhbWVfdHJlZV9ub2RlLAogICAgICBjb250YWluZXJfcG9saWN5LCAvKmZ0bl9mb3JfZGV2dG9vbHNfb3ZlcnJpZGU9Ki9mcmFtZV90cmVlX25vZGUpOwogIC8vIEFMUFMgQWNjZXB0LUNIIGFuZCBDcml0aWNhbC1DSCByZXN0YXJ0IHBhdGhzIGNhbGwgdGhpcyBzYW1lIGZ1bmN0aW9uLgogIGlmIChhdXRvKiBuYXZpZ2F0aW9uID0gZnJhbWVfdHJlZV9ub2RlLT5uYXZpZ2F0aW9uX3JlcXVlc3QoKTsKICAgICAgbmF2aWdhdGlvbiAmJgogICAgICBuYXZpZ2F0aW9uLT5Jc1NhbmRpdW1TZWFyY2hXaXJlVWFBY3RpdmVGb3JDbGllbnRIaW50cyhvcmlnaW4pKSB7CiAgICBmb3IgKGNvbnN0IGF1dG8mIGl0ZW0gOiBuZXR3b3JrOjpHZXRDbGllbnRIaW50VG9OYW1lTWFwKCkpIHsKICAgICAgaWYgKGJhc2U6OlN0YXJ0c1dpdGgoaXRlbS5zZWNvbmQsICJTZWMtQ0gtVUEiLAogICAgICAgICAgICAgICAgICAgICAgICAgICBiYXNlOjpDb21wYXJlQ2FzZTo6SU5TRU5TSVRJVkVfQVNDSUkpKSB7CiAgICAgICAgaGVhZGVycy0+UmVtb3ZlSGVhZGVyKGl0ZW0uc2Vjb25kKTsKICAgICAgfQogICAgfQogIH0KfQo=')],
 'content/browser/renderer_host/navigation_request.cc': [('ICAgIGhlYWRlcnMuTWVyZ2VGcm9tKGhlYWRlcnNfdXBkYXRlX3BhcmFtc18ubW9kaWZpZWRfaGVhZGVycyk7CiAgICBoZWFkZXJzX3VwZGF0ZV9wYXJhbXNfLkNsZWFyKCk7CiAgICBiZWdpbl9wYXJhbXNfLT5oZWFkZXJzID0gaGVhZGVycy5Ub1N0cmluZygpOwo=',
                                                          'ICAgIGhlYWRlcnMuTWVyZ2VGcm9tKGhlYWRlcnNfdXBkYXRlX3BhcmFtc18ubW9kaWZpZWRfaGVhZGVycyk7CiAgICBoZWFkZXJzX3VwZGF0ZV9wYXJhbXNfLkNsZWFyKCk7CiAgICBBcHBseVNhbmRpdW1TZWFyY2hXaXJlVXNlckFnZW50KCZoZWFkZXJzKTsKICAgIGJlZ2luX3BhcmFtc18tPmhlYWRlcnMgPSBoZWFkZXJzLlRvU3RyaW5nKCk7Cg=='),
                                                         ('ICAvLyBSZW1vdmVzIGFsbCBDbGllbnQgSGludHMgZnJvbSB0aGUgcmVxdWVzdCwgdGhhdCB3ZXJlIHBhc3NlZCBvbiBmcm9tIHRoZQogIC8vIHByZXZpb3VzIG9uZS4K',
                                                          'ICAvLyBSZWJ1aWxkIGRlc3RpbmF0aW9uIG1ldGFkYXRhIHVuZGVyIHN0b2NrIHBvbGljeSBmaXJzdC4gRXZlbiBhCiAgLy8gc2FtZS1vcmlnaW4gcmVkaXJlY3QgdG8gYSBkaWZmZXJlbnQgR29vZ2xlIHBhdGggZG9lcyBub3QgaW5oZXJpdCBpdC4KICBjb25zdCBib29sIGhhZF9zYW5kaXVtX3NlYXJjaF93aXJlX3VhID0gc2FuZGl1bV9zZWFyY2hfd2lyZV91YV9hY3RpdmVfOwogIHNhbmRpdW1fc2VhcmNoX3dpcmVfdWFfYWN0aXZlXyA9IGZhbHNlOwogIGlmIChoYWRfc2FuZGl1bV9zZWFyY2hfd2lyZV91YSkgewogICAgLy8gUmVtb3ZlIHRoZSBuYXZpZ2F0aW9uLW93bmVkIGhhcmR3YXJlIGNhcGFiaWxpdHkgYmVmb3JlIGV2ZXJ5IGhvcC4KICAgIC8vIEFuIGVsaWdpYmxlIGRlc3RpbmF0aW9uIG1heSByZS1lc3RhYmxpc2ggaXQgYWZ0ZXIgc3RvY2sgaGVhZGVyIHJlYnVpbGQuCiAgICBoZWFkZXJzX3VwZGF0ZV9wYXJhbXMucmVtb3ZlZF9oZWFkZXJzLnB1c2hfYmFjaygiWC1TZWFyY2gtU3ViZGl2aXNpb24iKTsKICB9CgogIC8vIFJlbW92ZXMgYWxsIENsaWVudCBIaW50cyBmcm9tIHRoZSByZXF1ZXN0LCB0aGF0IHdlcmUgcGFzc2VkIG9uIGZyb20gdGhlCiAgLy8gcHJldmlvdXMgb25lLgo='),
                                                         ('ICBsb2FkZXJfLT5Gb2xsb3dSZWRpcmVjdChzdGQ6Om1vdmUoaGVhZGVyc191cGRhdGVfcGFyYW1zKSk7Cg==',
                                                          'ICAvLyBDb3ZlciB0aGUgbm8tY2xpZW50LWhpbnRzLWRlbGVnYXRlIGNhc2UgdG9vIGJlZm9yZSBmb2xsb3dpbmcgYSByZWRpcmVjdC4KICBpZiAoaGFkX3NhbmRpdW1fc2VhcmNoX3dpcmVfdWEgJiYKICAgICAgIWhlYWRlcnNfdXBkYXRlX3BhcmFtcy5tb2RpZmllZF9oZWFkZXJzLkhhc0hlYWRlcigKICAgICAgICAgIG5ldDo6SHR0cFJlcXVlc3RIZWFkZXJzOjprVXNlckFnZW50KSkgewogICAgaGVhZGVyc191cGRhdGVfcGFyYW1zLm1vZGlmaWVkX2hlYWRlcnMuU2V0SGVhZGVyKAogICAgICAgIG5ldDo6SHR0cFJlcXVlc3RIZWFkZXJzOjprVXNlckFnZW50LAogICAgICAgIENvbXB1dGVVc2VyQWdlbnRWYWx1ZShHZXRVc2VyQWdlbnRPdmVycmlkZSgpKSk7CiAgfQogIEFwcGx5U2FuZGl1bVNlYXJjaFdpcmVVc2VyQWdlbnQoJmhlYWRlcnNfdXBkYXRlX3BhcmFtcy5tb2RpZmllZF9oZWFkZXJzKTsKICBsb2FkZXJfLT5Gb2xsb3dSZWRpcmVjdChzdGQ6Om1vdmUoaGVhZGVyc191cGRhdGVfcGFyYW1zKSk7Cg=='),
                                                         ('c3RkOjpzdHJpbmcgTmF2aWdhdGlvblJlcXVlc3Q6OkdldFVzZXJBZ2VudE92ZXJyaWRlKCkgewo=',
                                                          'Ym9vbCBOYXZpZ2F0aW9uUmVxdWVzdDo6SXNTYW5kaXVtU2VhcmNoV2lyZVVhQWN0aXZlRm9yQ2xpZW50SGludHMoCiAgICBjb25zdCB1cmw6Ok9yaWdpbiYgb3JpZ2luKSBjb25zdCB7CiAgcmV0dXJuIHNhbmRpdW1fc2VhcmNoX3dpcmVfdWFfYWN0aXZlXyAmJgogICAgICAgICB1cmw6Ok9yaWdpbjo6Q3JlYXRlKGNvbW1vbl9wYXJhbXNfLT51cmwpLklzU2FtZU9yaWdpbldpdGgob3JpZ2luKTsKfQoKdm9pZCBOYXZpZ2F0aW9uUmVxdWVzdDo6QXBwbHlTYW5kaXVtU2VhcmNoV2lyZVVzZXJBZ2VudCgKICAgIG5ldDo6SHR0cFJlcXVlc3RIZWFkZXJzKiBoZWFkZXJzKSB7CiAgc2FuZGl1bV9zZWFyY2hfd2lyZV91YV9hY3RpdmVfID0gZmFsc2U7CiNpZiBCVUlMREZMQUcoSVNfQU5EUk9JRCkKICBpZiAoIUlzSW5QcmltYXJ5TWFpbkZyYW1lKCkgfHwgSXNTYW1lRG9jdW1lbnQoKSB8fCBJc1BhZ2VBY3RpdmF0aW9uKCkgfHwKICAgICAgY29tbW9uX3BhcmFtc18tPm1ldGhvZCAhPSAiR0VUIiB8fCBpc19vdmVycmlkaW5nX3VzZXJfYWdlbnQoKSB8fAogICAgICBkZXZ0b29sc191c2VyX2FnZW50X292ZXJyaWRlXyB8fCAhR2V0V2ViQ29udGVudHMoKSkgewogICAgcmV0dXJuOwogIH0KICBhdXRvKiBicm93c2VyID0gR2V0Q29udGVudENsaWVudCgpLT5icm93c2VyKCk7CiAgLy8gRG8gbm90IHJlcGxhY2UgYW4gZXhwbGljaXQgY2FsbGVyLXN1cHBsaWVkIGNhcGFiaWxpdHkgb3IgVUEuCiAgaWYgKGhlYWRlcnMtPkhhc0hlYWRlcigiWC1TZWFyY2gtU3ViZGl2aXNpb24iKSB8fAogICAgICBoZWFkZXJzLT5HZXRIZWFkZXIobmV0OjpIdHRwUmVxdWVzdEhlYWRlcnM6OmtVc2VyQWdlbnQpLnZhbHVlX29yKCIiKSAhPQogICAgICAgICAgYnJvd3Nlci0+R2V0VXNlckFnZW50KCkpIHsKICAgIHJldHVybjsKICB9CiAgY29uc3Qgc3RkOjpzdHJpbmcgdXNlcl9hZ2VudCA9IGJyb3dzZXItPkdldFNhbmRpdW1TZWFyY2hXaXJlVXNlckFnZW50KAogICAgICBHZXRXZWJDb250ZW50cygpLCBjb21tb25fcGFyYW1zXy0+dXJsKTsKICBpZiAodXNlcl9hZ2VudC5lbXB0eSgpKQogICAgcmV0dXJuOwogIGhlYWRlcnMtPlNldEhlYWRlcihuZXQ6Okh0dHBSZXF1ZXN0SGVhZGVyczo6a1VzZXJBZ2VudCwgdXNlcl9hZ2VudCk7CiAgLy8gTW96aWxsYSBjb21wdXRlcyB0aGlzIG9uZS1iaXQgZGV2aWNlIGNhcGFiaWxpdHkgZnJvbSBpbnRlZ2VyIE1pQiwKICAvLyB3aXRoIGEgc3RyaWN0ID4gMTAyNCB0aHJlc2hvbGQuIFNlbmQgb25seSB0aGUgYWN0dWFsIGNhcGFiaWxpdHksIG5vdAogIC8vIG1lbW9yeSBzaXplLCBhbmQgb25seSBmcm9tIHRoaXMgYWxyZWFkeS1hdXRob3JpemVkIFNlYXJjaCBuYXZpZ2F0aW9uLgogIGhlYWRlcnMtPlNldEhlYWRlcigKICAgICAgIlgtU2VhcmNoLVN1YmRpdmlzaW9uIiwKICAgICAgYmFzZTo6U3lzSW5mbzo6QW1vdW50T2ZUb3RhbFBoeXNpY2FsTWVtb3J5KCkuSW5NaUIoKSA+IDEwMjQgPyAiMSIgOiAiMCIpOwogIGZvciAoY29uc3QgYXV0byYgaXRlbSA6IG5ldHdvcms6OkdldENsaWVudEhpbnRUb05hbWVNYXAoKSkgewogICAgaWYgKGJhc2U6OlN0YXJ0c1dpdGgoaXRlbS5zZWNvbmQsICJTZWMtQ0gtVUEiLAogICAgICAgICAgICAgICAgICAgICAgICAgYmFzZTo6Q29tcGFyZUNhc2U6OklOU0VOU0lUSVZFX0FTQ0lJKSkgewogICAgICBoZWFkZXJzLT5SZW1vdmVIZWFkZXIoaXRlbS5zZWNvbmQpOwogICAgfQogIH0KICBzYW5kaXVtX3NlYXJjaF93aXJlX3VhX2FjdGl2ZV8gPSB0cnVlOwogIFRSQUNFX0VWRU5UX0lOU1RBTlQoIm5hdmlnYXRpb24iLCAiU2FuZGl1bVNlYXJjaFdpcmVVQS5BcHBsaWVkIik7CiNlbmRpZgp9CgpzdGQ6OnN0cmluZyBOYXZpZ2F0aW9uUmVxdWVzdDo6R2V0VXNlckFnZW50T3ZlcnJpZGUoKSB7Cg==')],
 'content/browser/renderer_host/navigation_request.h': [('ICBib29sIGlzX292ZXJyaWRpbmdfdXNlcl9hZ2VudCgpIGNvbnN0IHsKICAgIHJldHVybiBjb21taXRfcGFyYW1zXy0+aXNfb3ZlcnJpZGluZ191c2VyX2FnZW50OwogIH0K',
                                                         'ICBib29sIGlzX292ZXJyaWRpbmdfdXNlcl9hZ2VudCgpIGNvbnN0IHsKICAgIHJldHVybiBjb21taXRfcGFyYW1zXy0+aXNfb3ZlcnJpZGluZ191c2VyX2FnZW50OwogIH0KCiAgYm9vbCBJc1NhbmRpdW1TZWFyY2hXaXJlVWFBY3RpdmVGb3JDbGllbnRIaW50cygKICAgICAgY29uc3QgdXJsOjpPcmlnaW4mIG9yaWdpbikgY29uc3Q7Cg=='),
                                                        ('ICBzdGQ6OnN0cmluZyBHZXRVc2VyQWdlbnRPdmVycmlkZSgpOwo=',
                                                         'ICBzdGQ6OnN0cmluZyBHZXRVc2VyQWdlbnRPdmVycmlkZSgpOwoKICB2b2lkIEFwcGx5U2FuZGl1bVNlYXJjaFdpcmVVc2VyQWdlbnQobmV0OjpIdHRwUmVxdWVzdEhlYWRlcnMqIGhlYWRlcnMpOwo='),
                                                        ('ICBib29sIGRldnRvb2xzX3VzZXJfYWdlbnRfb3ZlcnJpZGVfID0gZmFsc2U7Cg==',
                                                         'ICBib29sIGRldnRvb2xzX3VzZXJfYWdlbnRfb3ZlcnJpZGVfID0gZmFsc2U7CiAgYm9vbCBzYW5kaXVtX3NlYXJjaF93aXJlX3VhX2FjdGl2ZV8gPSBmYWxzZTsK')],
 'content/public/browser/content_browser_client.cc': [('c3RkOjpzdHJpbmcgQ29udGVudEJyb3dzZXJDbGllbnQ6OkdldFVzZXJBZ2VudCgpIHsKICByZXR1cm4gc3RkOjpzdHJpbmcoKTsKfQo=',
                                                       'c3RkOjpzdHJpbmcgQ29udGVudEJyb3dzZXJDbGllbnQ6OkdldFVzZXJBZ2VudCgpIHsKICByZXR1cm4gc3RkOjpzdHJpbmcoKTsKfQoKc3RkOjpzdHJpbmcgQ29udGVudEJyb3dzZXJDbGllbnQ6OkdldFNhbmRpdW1TZWFyY2hXaXJlVXNlckFnZW50KAogICAgV2ViQ29udGVudHMqLCBjb25zdCBHVVJMJikgewogIHJldHVybiBzdGQ6OnN0cmluZygpOwp9Cg==')],
 'content/public/browser/content_browser_client.h': [('ICB2aXJ0dWFsIHN0ZDo6c3RyaW5nIEdldFVzZXJBZ2VudCgpOwo=',
                                                      'ICB2aXJ0dWFsIHN0ZDo6c3RyaW5nIEdldFVzZXJBZ2VudCgpOwoKICAvLyBPcHRpb25hbCBuYXZpZ2F0aW9uLW93bmVkIHdpcmUgVXNlci1BZ2VudDsgbmV2ZXIgYSByZW5kZXJlciBvdmVycmlkZS4KICB2aXJ0dWFsIHN0ZDo6c3RyaW5nIEdldFNhbmRpdW1TZWFyY2hXaXJlVXNlckFnZW50KAogICAgICBXZWJDb250ZW50cyosIGNvbnN0IEdVUkwmKTsK')],
 'third_party/blink/renderer/core/frame/local_frame_client_impl.cc': [('ICBzdGQ6Om9wdGlvbmFsPGJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YT4gdXNlcl9hZ2VudF9tZXRhZGF0YSA9CiAgICAgIHVhX292ZXJyaWRlX29uID8gd2ViX2ZyYW1lXy0+Q2xpZW50KCktPlVzZXJBZ2VudE1ldGFkYXRhT3ZlcnJpZGUoKQogICAgICAgICAgICAgICAgICAgICA6IFBsYXRmb3JtOjpDdXJyZW50KCktPlVzZXJBZ2VudE1ldGFkYXRhKCk7CgogIERvY3VtZW50KiBkb2N1bWVudCA9IHdlYl9mcmFtZV8tPkdldERvY3VtZW50KCk7',
                                                                       'ICBzdGQ6Om9wdGlvbmFsPGJsaW5rOjpVc2VyQWdlbnRNZXRhZGF0YT4gdXNlcl9hZ2VudF9tZXRhZGF0YSA9CiAgICAgIHVhX292ZXJyaWRlX29uID8gd2ViX2ZyYW1lXy0+Q2xpZW50KCktPlVzZXJBZ2VudE1ldGFkYXRhT3ZlcnJpZGUoKQogICAgICAgICAgICAgICAgICAgICA6IFBsYXRmb3JtOjpDdXJyZW50KCktPlVzZXJBZ2VudE1ldGFkYXRhKCk7CgojaWYgQlVJTERGTEFHKElTX0FORFJPSUQpCiAgLy8gTm8gVUEtQ0ggZm9yIHRoZSBkZWZhdWx0IFNhbmRpdW0gRmlyZWZveC1VQSB0cmlhbDogbnVsbG9wdCBhbHNvIGluZm9ybXMKICAvLyBGcmFtZUZldGNoQ29udGV4dCBhbmQga2VlcHMgQ2hyb21pdW0gYnJhbmRzIG91dCBvZiBuYXZpZ2F0b3IgVUEgbWV0YWRhdGEuCiAgLy8gTGVhdmUgZGVza3RvcCBvdmVycmlkZXMgYW5kIERldlRvb2xzIHByb2JpbmcgaW50YWN0LgogIGlmICghdWFfb3ZlcnJpZGVfb24gJiYKICAgICAgVXNlckFnZW50KCkgPT0KICAgICAgICAgICJNb3ppbGxhLzUuMCAoQW5kcm9pZCAxNzsgTW9iaWxlOyBydjoxNjQuMCkgR2Vja28vMTY0LjAgRmlyZWZveC8xNjQuMCIpIHsKICAgIHVzZXJfYWdlbnRfbWV0YWRhdGEucmVzZXQoKTsKICB9CiNlbmRpZgoKICBEb2N1bWVudCogZG9jdW1lbnQgPSB3ZWJfZnJhbWVfLT5HZXREb2N1bWVudCgpOw==')]}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def transform(path, raw, reverse=False):
    pairs = EDITS_B64[path]
    for old, new in reversed(pairs) if reverse else pairs:
        old,new=base64.b64decode(old),base64.b64decode(new)
        if reverse:
            old,new=new,old
        if raw.count(old) != 1:
            raise ValueError("Exact combined UA anchor mismatch: "+path)
        raw=raw.replace(old,new,1)
    return raw

def rewrite(path, raw):
    if sha(raw)!=PRE[path]:
        raise ValueError("Exact combined UA preimage mismatch: "+path)
    out=transform(path,raw)
    if sha(out)!=POST[path]:
        raise ValueError("Exact combined UA postimage mismatch: "+path)
    return out

def undo(path, raw):
    if sha(raw)!=POST[path]:
        raise ValueError("Exact combined UA inverse postimage mismatch: "+path)
    prior=transform(path,raw,True)
    if sha(prior)!=PRE[path] or rewrite(path,prior)!=raw:
        raise ValueError("Exact combined UA inverse mismatch: "+path)
    return prior

def source_path(root,name):
    p=root/name
    if not p.is_file() or any(x.is_symlink() for x in (p,*p.parents)
                              if x!=root and x.is_relative_to(root)):
        raise ValueError("Unexpected exact combined source path: "+name)
    return p

def stage(root, mode):
    root=root.resolve(strict=True)
    plans={}
    for name in PRE:
        p=source_path(root,name)
        raw=p.read_bytes()
        if mode=="verify":
            orig=undo(name,raw)
            plans[name]=(p,orig,raw)
        else:
            out=rewrite(name,raw)
            if undo(name,out)!=raw:
                raise ValueError("Exact combined UA roundtrip mismatch: "+name)
            plans[name]=(p,raw,out)
    if mode=="apply":
        # All source pins and inverses have been checked before any write.
        for name,(p,raw,out) in plans.items():
            if p.read_bytes()!=raw:
                raise ValueError("Source changed during exact combined stage: "+name)
            with tempfile.NamedTemporaryFile(dir=p.parent,prefix=".sandium-global-search-",delete=False) as f:
                temp=Path(f.name)
                f.write(out)
            try:
                os.chmod(temp,p.stat().st_mode & 0o777)
                if p.read_bytes()!=raw:
                    raise ValueError("Source changed during write: "+name)
                temp.replace(p)
            finally:
                temp.unlink(missing_ok=True)
            if undo(name,p.read_bytes())!=raw:
                raise ValueError("Written combined source inverse mismatch: "+name)
    receipt={name:{"pre_sha256":sha(raw),"post_sha256":sha(out)}
             for name,(_,raw,out) in plans.items()}
    print(json.dumps(receipt,sort_keys=True),flush=True)
    return receipt

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--check",action="store_true")
    group.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    stage(args.root,"check" if args.check else "verify" if args.verify else "apply")
