"""Read-only baseline restore and bounded isolated ARM64 APK compile."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

KIT = Path(__file__).resolve().parent
ROOT = KIT.parents[2]
sys.path[:0] = [str(ROOT/'tools'), str(KIT)]
from ci_compile import fingerprint, file_sha, install_host_and_hooks
from ci_remote import bootstrap_depot, configure, remote_command, run_logged
import ci_restore_only as ro
from ci_prepare_raws_engine import prepare as stage_engine
from prepare import prepare as desktop_prepare, OUTPUT, safe_path
from raw import lock
import slice_state
from build_status import checkpoint, emit

BASE = 'a274d3f2e250aad22c8ca4309ba75841f9db65dd'

OWNED_DNS_QA_PARENT = 'a2744ff83de3f29d42d5c302ae0c6eabbd547d5e'
OWNED_DNS_QA_PARENT_TREE = '888c71fed72a8da920027dc9813d712429d4a9b2'
OWNED_DNS_QA_PARENT_BUILD_BLOB = '6c83c8e8e8d27399698e63a5ad4f6233f33097d8'
OWNED_DNS_QA_PARENT_CONFIG_BLOB = 'bb1c28b129887afa10f71dc09128e7e49c452fc1'
OWNED_DNS_QA_PARENT_APK = 'd829fa65a160b6b2e2703b1cb1ab0cd99aeadbfee9f8b16423e2f1bccd43d294'
OWNED_DNS_QA_PARENT_PROOF = '199ca76c1e12a4855c1220f47c0905ae27c64d6cf1119ad01da7ed348ff0a00c'
OWNED_DNS_QA_ACTUAL_VARIATION_WITNESS_SHA = '7de0c58d7a5184576a84cd555f0db635c52b04d1a4710df11b85916b6f2113f6'
OWNED_DNS_QA_BASE_STAGE = 'stage_owned_connection_qa.py'
OWNED_DNS_QA_STAGE = 'stage_owned_dns_resolution_qa.py'
OWNED_DNS_QA_STAGE_PINS = {'stage_owned_connection_qa.py': 'b5c9d59f31f984ad88c6127b65912c0ffcbb57ad02d7d8ce61170e053565d75b', 'stage_owned_dns_resolution_qa.py': 'f26ae427f5b4cfe7da64d04f6273c708d89dd6b6ee6b5b0c0cf4defee4a7eaec'}
OWNED_DNS_QA_PRE = {'net/http/http_network_transaction.cc': 'f0f9bb5013359c22ab7e844ef1c2c10e89d6d92256dfed61621dcd9d89fc33a9', 'net/http/http_stream_pool_attempt_manager.cc': 'fcb2dd2c0b2d8cce350af969129fc7c3aac4f20b5d4ffe103a20c3b4a8d0333b', 'net/dns/dns_task_results_manager.cc': 'e8078016f6f5c2ad7cc2f58a7ae9efa9407c8be5f68e0c84d7663fa2ff986403', 'net/dns/host_resolver_dns_task.cc': 'e675c6a7da3e6b256c5552071cf83f5ace308b43aa363a12d11eed479d42f6b2', 'net/dns/host_resolver_manager_job.cc': '0c1cb9efe71f5874f42f8c7899bb1578c29d387edb274b82b225a5801d832de1'}
OWNED_DNS_QA_INTERMEDIATE = {'net/http/http_network_transaction.cc': '9358e056c30ba22acfd272db0058f0f022be301726e619e76d983c22e0930f1e', 'net/http/http_stream_pool_attempt_manager.cc': '1ad1359baa2527613faf9fb9458195cc6ef37e376349672bbfdb266646099f58', 'net/http/sandium_owned_connection_qa.h': '01a36ae1bc951ea17c1b6ca28ca97ce063d7729ead9c48a0a6a3e9d8fe24ea3d'}
OWNED_DNS_QA_POST = {'net/http/http_network_transaction.cc': '9358e056c30ba22acfd272db0058f0f022be301726e619e76d983c22e0930f1e', 'net/http/http_stream_pool_attempt_manager.cc': 'e2c91c362e3d34c840f0b6661c74f7a82cffd14890cc180464d896b8622e6783', 'net/http/sandium_owned_connection_qa.h': 'f32d579503415040312251477d2e74b170f25f66ece0e7e62e9fbf6391de767a', 'net/dns/dns_task_results_manager.cc': '72bd4db2e5bd237188e4b5f022dadcaf7b147c6776fe102e56ae6ceec9512ba8', 'net/dns/host_resolver_dns_task.cc': 'cb919a95b458d4db4c29be14bc446f01815fcc549372fd098dec953bed8ec78b', 'net/dns/host_resolver_manager_job.cc': '57ed1f3dbeda0a66de2820d3bb7252f78deb41484bb117a90166314589e9ed9b'}
OWNED_DNS_QA_OBJECTS = {'obj/net/net/http_network_transaction.o': 'net/http/http_network_transaction.cc', 'obj/net/net/http_stream_pool_attempt_manager.o': 'net/http/http_stream_pool_attempt_manager.cc', 'obj/net/dns/dns/host_resolver_manager_job.o': 'net/dns/host_resolver_manager_job.cc', 'obj/net/dns/dns/host_resolver_dns_task.o': 'net/dns/host_resolver_dns_task.cc', 'obj/net/dns/dns/dns_task_results_manager.o': 'net/dns/dns_task_results_manager.cc'}
OWNED_DNS_QA_MARKERS = (b'SandiumConnQA.%d.%u.%u.%lld.%d.%d.%d.%d.%d.%u.%d.%d', b'SandiumDnsQA.%d.%u.%u.%u.%lld.%lld.%lld.%lld')
OWNED_DNS_QA_URL = 'https://doc.rust-lang.org/book/ch08-01-vectors.html?sandiumbench=8dbca34b7c25-3-0-cold'
OWNED_DNS_QA_SCOPE = 'exact_main_GET_fresh_transport_manager_fresh_resolver_job_numeric_markers_only_policy_unchanged'
C80_MULTITARGET_PARENT = '4ca9b621d3430d9d72e1fbe9493b34dacbc2bc00'
C80_MULTITARGET_PARENT_TREE = 'b14e2aec22abfd36431c264e635e7e0ebc1aa396'
C80_MULTITARGET_PARENT_BUILD_BLOB = '8d92524ab07cb163126e21fb5e0ccf51cf476a1e'
C80_MULTITARGET_PARENT_CONFIG_BLOB = 'bb1c28b129887afa10f71dc09128e7e49c452fc1'
C80_MULTITARGET_CONFIG_BLOB = '12373762c84955512c6e261da9373329c88e42d0'
C80_CACHE_RETRY_PARENT = '425652d668ac997d211dab92fbd00d043a08b74e'
C80_CACHE_RETRY_PARENT_TREE = '887e532f7eb75afb42e98afff85dcb079e5a2942'
C80_CACHE_RETRY_PARENT_BUILD_BLOB = '8b78c88089da1e1899f6de1b6c8638b447ecd411'
C80_CACHE_RETRY_PARENT_CONFIG_BLOB = '12373762c84955512c6e261da9373329c88e42d0'
C80_CACHE_RETRY_CONFIG_BLOB = '2e84940624acaa823911f884704d40c61115f965'
C81_PARENT = '84fc7b68ae8c6c0c5b0d9bc46c51650984a4705a'
C81_PARENT_TREE = '2c8edd90a1d7189422f4364d962214d049840a14'
C81_PARENT_BUILD_BLOB = '815f25afefb9a757b56f4687f7d740b62c89f679'
C81_CONFIG_BLOB = '2e84940624acaa823911f884704d40c61115f965'
C81_PARENT_APK = None
C81_PARENT_PROOF = None
C81_FAILED_DIAGNOSTIC_EVIDENCE_SHA256 = 'ecaae229f5dfffc8a7efe5289a75da8a28511a9f892fb9850e7e0e8d4ac09108'
C81_FAILED_DIAGNOSTIC_PARENT = {'status': 'failed', 'pipeline_number': 1982, 'pipeline_id': 'fb779383-02ca-43f7-930f-0ea209b5c123', 'workflow_id': '26719a65-dee0-4922-8fd7-9268cde5a7c7', 'job_number': 6034, 'job_id': 'ce99e493-cc3f-4af4-9bf4-617fe9dfb122', 'checkout': '84fc7b68ae8c6c0c5b0d9bc46c51650984a4705a', 'tree': '2c8edd90a1d7189422f4364d962214d049840a14', 'parent': '425652d668ac997d211dab92fbd00d043a08b74e', 'workflow_stopped_at': '2026-12-25T22:33:12.22Z', 'job_stopped_at': '2026-12-25T22:33:12.22Z', 'first_failed_phase': 'ubo-apk', 'first_failed_exit': 1, 'apk_published': False, 'exact_1980_restore_observed': True, 'files_sha256': {'pipeline.json': '8c4ececd481c9a5603092290ee298c15918152f6a19fd64e0b12178066d1c9ad', 'workflow.json': '4b0dd9e8182c5a129fa4a3a4b8a877c012b8dabcaf3d6e6895c082325e8a9e9f', 'workflow-jobs.json': '18d1872ebb35c76a640bab3d42033514bafd16c1b99354080c8e8950fa6e53b5', 'job.json': '175e013a13e67c967a84fa4078107bf759d3069e0d9274f9d0b6322960a7814a', 'artifact-list.json': '31108e48963cb54f27b9aacb666704087870f7d44c1fab80d065c3c56dd0e93c', 'full-build.log': '39196b6251802dbd9f2f71a75de2eaed4a6da1665e63d609cd4dfa47854c2532'}, 'scope': 'Official retained C80 terminal failure and source genealogy only; no signed APK/proof and no runtime claim'}
C81_STABLE_BEHAVIOR_PARENT = 'a2744ff83de3f29d42d5c302ae0c6eabbd547d5e'
C81_STABLE_BEHAVIOR_PARENT_APK = 'd829fa65a160b6b2e2703b1cb1ab0cd99aeadbfee9f8b16423e2f1bccd43d294'
C81_STABLE_BEHAVIOR_PARENT_PROOF = '199ca76c1e12a4855c1220f47c0905ae27c64d6cf1119ad01da7ed348ff0a00c'
C81_FACET_STAGE = 'stage_deamp_exact_facet_amp.py'
C81_FACET_STAGE_SHA256 = '649b53ed69b18a6571489693b819be01366b3e3964b4b2d1ce1e72035db4d3cb'
C81_FACET_SOURCE = 'chrome/browser/sandium_deamp/handler.cc'
C81_FACET_PRE = 'eb99aca63866a09f20b1c8e498853ee36f4fb1f74a8847f4e2553a6c6e90410b'
C81_FACET_POST = '89c5e0ad8e98d271d34ade04e72094221571e5e04bada1130504f2b45164a8d4'
C81_FACET_OBJECT = 'obj/chrome/browser/sandium_deamp_response/handler.o'
C81_FACET_MARKER = b'SandiumDeAmp.ExactFacetCanonicalQueued'
C81_FACET_SCOPE = 'exact_positive_amp_document_singleton_facet_amp_same_canonical_url_except_original_query_and_fragment_preserve_existing_guards'
DEAMP_PARTIAL_SELFCLOSE_STAGE = 'stage_deamp_partial_selfclose.py'
DEAMP_PARTIAL_SELFCLOSE_STAGE_SHA256 = 'e376029eae6e178b7c9061583c6765dfe9df0e3737a1a98ca005096fadafa962'
DEAMP_PARTIAL_SELFCLOSE_SOURCE = 'chrome/browser/sandium_deamp/amp_head.h'
DEAMP_PARTIAL_SELFCLOSE_PRE = 'd2774a0ac98e71e85688c316c94a36c5388306549cc1223f3c14ea859c8b4b67'
DEAMP_PARTIAL_SELFCLOSE_POST = '14c3d78474969488ded9274e5b2375618a2e747350e2e36b78fb6b4515c23ef1'
DEAMP_PARTIAL_SELFCLOSE_SCOPE = 'incomplete_self_closing_tag_slash_returns_need_more_only_bounded_precommit_deadline_and_complete_html_policy_unchanged'
C80_MULTITARGET_PARENT_APK = 'f8cd37fe0193e56d2a89be3e47b44abaf65f394368c607ec665ef4b21b9bf891'
C80_MULTITARGET_PARENT_PROOF = '5753e836f9adbac063dbc8cd931def374f317caaefb169be33955a53956fedfa'
C80_MULTITARGET_STAGE = 'stage_c80_multitarget_direct_nav.py'
C80_MULTITARGET_STAGE_SHA256 = 'e5c055e8f86ee47a1fb8bd04125257c53cbded4a2d3bfccfbde8a11eed9c3c47'
C80_MULTITARGET_PRE = {'content/browser/renderer_host/navigation_request.cc': 'ad2c65d941fc0df1d742ec1b91db9e09c9dee36f098319e0ce870a5dcfd2ea23', 'net/http/http_network_transaction.cc': '9358e056c30ba22acfd272db0058f0f022be301726e619e76d983c22e0930f1e', 'net/http/sandium_owned_connection_qa.h': 'f32d579503415040312251477d2e74b170f25f66ece0e7e62e9fbf6391de767a'}
C80_MULTITARGET_POST = {'content/browser/renderer_host/navigation_request.cc': '3475bbdf665c4829e5aece507b4555732d6d22cdbd995317696f977eec607c5f', 'net/http/http_network_transaction.cc': '62fc301240b54fa44c3d9cea4e65816963221afc1ce6265ccaffa015f98187f2', 'net/http/sandium_owned_connection_qa.h': '21710e37c55a125b82afa32baafc78d75fea1a1ce00307789740d9719b89a723'}
C80_MULTITARGET_GUARDS = {'net/dns/dns_task_results_manager.cc': '72bd4db2e5bd237188e4b5f022dadcaf7b147c6776fe102e56ae6ceec9512ba8', 'net/dns/host_resolver_dns_task.cc': 'cb919a95b458d4db4c29be14bc446f01815fcc549372fd098dec953bed8ec78b', 'net/dns/host_resolver_manager_job.cc': '57ed1f3dbeda0a66de2820d3bb7252f78deb41484bb117a90166314589e9ed9b', 'net/http/http_stream_pool_attempt_manager.cc': 'e2c91c362e3d34c840f0b6661c74f7a82cffd14890cc180464d896b8622e6783'}
C80_MULTITARGET_EXACT_SLOTS = ['https://doc.rust-lang.org/book/ch08-01-vectors.html?sandiumbench=697fa5f1c9164c5f-c80-1-cold', 'https://doc.rust-lang.org/book/ch08-01-vectors.html?sandiumbench=f55f7c7079f51d14-c80-2-cold', 'https://doc.rust-lang.org/book/ch08-01-vectors.html?sandiumbench=1836064268aad3cd-c80-3-cold', 'https://doc.rust-lang.org/book/ch08-01-vectors.html?sandiumbench=815c83a27af0de39-c80-4-cold']
C80_MULTITARGET_MARKERS = (b'SandiumConnQA2.%u.%d.%u.%u.%lld.%d.%d.%d.%d.%d.%u.%d.%d', b'SandiumDnsQA2.%u.%d.%u.%u.%u.%lld.%lld.%lld.%lld', b'SandiumNavQA2.%u.%d.%lld.%lld')
C80_MULTITARGET_RECOVERY_PLAN_SHA256 = '87701f699c2b8404c97434057259dd91562d8d53605944893389f5a773d7b2fe'
C80_MULTITARGET_SCOPE = 'exact_four_slot_public_main_GET_direct_navigation_id_independent_transport_resolver_owner_numeric_only_no_policy_change'
C80_MULTITARGET_FINAL_POST = {**C80_MULTITARGET_GUARDS, **C80_MULTITARGET_POST}
C80_MULTITARGET_OBJECTS = {**OWNED_DNS_QA_OBJECTS, 'obj/content/browser/browser/navigation_request.o':'content/browser/renderer_host/navigation_request.cc'}
BRANCH = 'experiment/sandium-he3-slow-quic-cookie-reseed-held-dec28'
RESEED_PARENT = 'dc036654fc10b2922b87d3a6eb51f97ce44d1d27'
RESEED_PARENT_BUILD = '4cd09ec25ad0ea49f52187f00e27877d11cf8dbe'
RESEED_PARENT_CONFIG = '78fd671cb0e8b9dd00721f5fc9116893932198d3'
RESEED_CONFIG = '1d5c8eb4df298265f7bc85a16d7b476773135c71'
RESEED_PROOF_PARENT = '5e237e6f6bc0a4f6e757c76bacc3e753c5a70eb1'
RESEED_PROOF_PARENT_TREE = '56230b973c7ee4124ddec7d4352bf73dff717f29'
RESEED_PROOF_PARENT_BUILD = '2d26fa26c893b8add12499eb660558f1655dcba2'
RESEED_ARCHIVE_PARENT = '63f8ec394e858f9b013a957140604eb96183afcf'
RESEED_ARCHIVE_PARENT_TREE = '17ec9ad0795c53c6633bce50625a10080b7e4222'
RESEED_ARCHIVE_PARENT_BUILD = '977fb35fe8b982dfd1a067f33e7add4d488c6d96'
SUCCESSOR_PARENT = '3d4ee17db16c4198754a051ebe0383b4b5f444be'
SUCCESSOR_PARENT_TREE = 'c2cb3b5e54342b1149513e9ad328e4312ac13e4e'
SUCCESSOR_PARENT_BUILD = '2671e426cfc3cd827d43df22418a5902f66887f6'
SUCCESSOR_CONFIG = '78fd671cb0e8b9dd00721f5fc9116893932198d3'
SLOW_QUIC_STAGE = 'stage_he3_slow_quic_grace_r1.py'
SLOW_QUIC_STAGE_SHA = 'd3161d9729454d71a05c31f2df3c2b38fdd4db1b7f40843b7d32df83124114ba'
SLOW_QUIC_TARGET = 'net/http/http_stream_pool_attempt_manager.cc'
SLOW_QUIC_PRE = 'fcb2dd2c0b2d8cce350af969129fc7c3aac4f20b5d4ffe103a20c3b4a8d0333b'
SLOW_QUIC_POST = '2e851b797e049be92057e604f122673bf8ea35fe8e542d5367e216d0ae128528'
SLOW_QUIC_TEST_TARGET = 'net/http/http_stream_pool_attempt_manager_unittest.cc'
SLOW_QUIC_TEST_PRE = '0ca715103fcf224536650551a61e380abe711af098f5818117ae5746ab317acc'
SLOW_QUIC_TEST_POST = 'd31a96074bf2971b9bc8e78130439fc86c70d3184532e1a26a8b8d9dcec82604'
COOKIE_NOTICES_STAGE = 'stage_ubo_easylist_cookie_notices_default.py'
COOKIE_NOTICES_STAGE_SHA = '977b7605e7abe25d08069768193675beccf6099af58466e5ca5bc8e6ef35beb8'
COOKIE_NOTICES_TARGET = 'extensions/browser/crx_installer.cc'
COOKIE_NOTICES_PRE = 'bb1ba98b23a73c8c9e762b2d3ef9d4a093d28545bb2e32fc0d326e95271c8aab'
SUCCESSOR_NATIVE_OWNERS = {SLOW_QUIC_TARGET: ('obj/net/net/http_stream_pool_attempt_manager.o', 'obj/net/net.ninja', b'AttemptManager::TcpUnblockedSlowQuic'), COOKIE_NOTICES_TARGET: ('obj/extensions/browser/crx_installer/crx_installer.o','obj/extensions/browser/crx_installer.ninja',b'fanboy-cookiemonster')}
UBO_BETA_PARENT = 'ad1ec80b5c414ddbc45e746e85eb8955cd3efd88'
UBO_BETA_PARENT_TREE = '809d6ca3cd46a3133b11904e288bc86392eecd1b'
UBO_BETA_PARENT_BUILD = 'd62f61706fae91054afa06c2b055629c2d7b6c1d'
UBO_BETA_CONFIG = '763c27834d45dcacbd81cfdb832276817f0cf1db'
UBO_BETA_STAGE = 'stage_ubo_beta_1783b2.py'
UBO_BETA_STAGE_SHA = '1f07682987b1bcf1348d716eae8e925822dc29fde179dffba57fb704fe6ed041'
UBO_BETA_VERSION = '1.78.3.2'
UBO_BETA_TAG = '1.78.3b2'
UBO_BETA_SIZE = 4451091
UBO_BETA_CRX = '85cce5295b64830e34d2cdd212eb19954190f35fa118053d239b1377d8753f56'
UBO_BETA_MANIFEST = '1abc665ef95541915c77a3d1fcd12b0de88bfad56bc56d3c7d04def1e109942b'
UBO_BETA_SOURCE = 'debd9b36fe25d97b87baf4800177aeea39a3b678'
UBO_BETA_GRAPH = '4b159ac6d0c60182939b49ad41994939021d767e026e5c3ed54fe1ae1ec13a98'
UBO_BETA_GRAPH_BYTES = 1823358
UBO_BETA_FRONTIER_BYTES = 73956
UBO_BETA_NATIVE_MARKERS = (UBO_BETA_CRX, UBO_BETA_VERSION, 'uBlock0_1.78.3b2.chromium.crx')

CRX_PICKER_STAGE = 'stage_crx_picker_handoff_feedback_r1.py'
CRX_PICKER_STAGE_SHA = '82bd22f1615a442733736de6a0583eb4bf6842155d61919f4b7a6222a61d7865'
CRX_PICKER_PRE = {'chrome/browser/extensions/api/developer_private/developer_private_functions.cc': 'bf2cf9b42cecc4ad6f344b1ef0f8e947fb4d839dde618bdf3066078b7a1c70bb', 'chrome/browser/extensions/api/developer_private/developer_private_functions.h': 'fca37ad8b22f5e9dfd9192646c44fdfa29d9fe23d755f11f04a9f00c59324db5', 'chrome/browser/resources/extensions/toolbar.html.ts': '8bc2dcbdd1fdf05f942b4a2030a6031ea01e52d94c2a4bf6083214fda673bb6c', 'chrome/browser/resources/extensions/toolbar.ts': 'ea369b3c5aff6b9cfec4a36aac7d60df3f6ef3371b35e0107de5f996f9d61c4f'}
CRX_PICKER_POST = {'chrome/browser/extensions/api/developer_private/developer_private_functions.cc': '18166d09b7bc274f726976b8fb017b7411ffb83dc6771508b4408d3f987cfef6', 'chrome/browser/extensions/api/developer_private/developer_private_functions.h': '2460a2b4279bac8b0ff89fac50aca65a63c5d352f14693993ef5b22380f378b1', 'chrome/browser/resources/extensions/toolbar.html.ts': 'a2048198d37fc9961da739edba75f8d89ba1b505aa4bdcc8cc481c6db47d16d6', 'chrome/browser/resources/extensions/toolbar.ts': 'a4cc2ec803b5130ef3977a1b5ab3c16a46ded4b0b60b7e5d3da91738d9b9b9d8'}
CRX_PICKER_NATIVE_SOURCE = 'chrome/browser/extensions/api/developer_private/developer_private_functions.cc'
CRX_PICKER_NATIVE_OBJECT = 'obj/chrome/browser/extensions/extensions/developer_private_functions.o'
CRX_PICKER_NATIVE_MARKERS = ('Select exactly one signed CRX file.', 'Extension installed successfully.', 'This uBlock Origin package is protected by Sandium.')
CRX_PICKER_WEBUI_MARKERS = ('crxInstallStatus', 'Select one signed CRX file to install.')
COMBINED_EXTENSIONS_WEBUI_SHA = 'af72d36cde68416ff2dd8bc73536d01f5f2d338434b496a6ed87bb205465b963'

FIREFOX_UA_PARENT = '7943603a535319caadd06788a7e7a0f5a0a6355f'
FIREFOX_UA_PARENT_TREE = 'b32efd2f3ae24adf6317256038264f8a40f3c843'
FIREFOX_UA_PARENT_BUILD = '5c54227bb874f0aa7844d364cd2200b909e4ceb6'
FIREFOX_UA_CANDIDATE_CONFIG = 'b5e089e2f92afb8ac1cf57cfec65a82da158119e'
FIREFOX_UA_STAGE = 'stage_search_wire_user_agent_final.py'
FIREFOX_UA_STAGE_SHA = '3361e46873f7303cd8181ea2598cb7c6855bcdda0e64f8ca6a3d678c63fc14ae'
FIREFOX_UA_CAPABILITY_PARENT = '8b5f8316fb010b0226d85c34959b195194f20482'
FIREFOX_UA_CAPABILITY_PARENT_TREE = '333f63b56d9ec4f6a3ac18ae1988749af3cbb760'
FIREFOX_UA_CAPABILITY_PARENT_BUILD_BLOB = '15d7b2525a857bb3e658d35a8f841cdb0a8a6a2c'
FIREFOX_UA_CAPABILITY_PARENT_STAGE_BLOB = '7098e823e4a99d8d1a075f6775c086838e8b38f8'
FIREFOX_UA_FAILED_STYLE_PARENT = 'ef9e975db1dc7b0eb81145bdf53d2dc9bce078f2'
FIREFOX_UA_FAILED_STYLE_TREE = '0772cd4d8ec90a54ecbdadd75531a541e805a880'
FIREFOX_UA_FAILED_STYLE_STAGE_BLOB = 'acdefeea40f08d07bc5662dc19ffa24dbf9e525a'
FIREFOX_UA_FAILED_STYLE_BUILD_BLOB = '9fd1dc4ba19200f1182e227c9af4ef41ed49c59f'
FIREFOX_UA_FAILED_SOURCE_PARENT = '0640d26c0d68c9c21fb3fb3ed21e35187a9fb985'
FIREFOX_UA_FAILED_SOURCE_TREE = 'e98ae6601ceaa599a4725feb159738b607d68955'
FIREFOX_UA_FAILED_SOURCE_STAGE_BLOB = 'f7dd8ca2226a93a3e672faa0fb16431c8e3cee5d'
FIREFOX_UA_PRE = {'content/browser/renderer_host/navigation_request.cc': 'ad2c65d941fc0df1d742ec1b91db9e09c9dee36f098319e0ce870a5dcfd2ea23', 'content/browser/renderer_host/navigation_request.h': 'aaceba61fa85cff430a4a872ae66ad99dba389ad90f617b70876f5750f172640', 'content/browser/client_hints/client_hints.cc': '75cc721c03e71eae36aac609d138dcaa4444544fe1ed8929ce42e971714000cf', 'content/public/browser/content_browser_client.h': '16ebb69cb8df708614302e8c2d3a1d134f1e0db50ae9217d8bacc651185f05af', 'chrome/browser/chrome_content_browser_client.h': 'c4d7b5023942127bbbf9ab19e82a18c16dc9827d547a84e569b814ef33e04bb9', 'chrome/browser/chrome_content_browser_client.cc': '870b015a31ef53316189ec581f70978a1d18dc9c3dd0a6ae732196a3fdabb76b', 'content/public/browser/content_browser_client.cc': '4872bcd769c1bb791f55864ac51d447d07b120f98aa90972804581275b1fd7ac'}
FIREFOX_UA_POST = {'content/public/browser/content_browser_client.h': '1e82683c7105406a763c705c81bfd69102f98cdd8c13bab338f9cb5f4ac650d1', 'chrome/browser/chrome_content_browser_client.h': '9b34ead5fa73bf0130cb544819c4bc7c2bdaad7a5825d0fb21c45c9ccdbacd2a', 'chrome/browser/chrome_content_browser_client.cc': 'ac2d95793d2c57918794a2a2eb4f6ae660c7aa9e34c6e980798717cf8900aef1', 'content/browser/renderer_host/navigation_request.h': '272b526e1f622e4c3cc06eb2ea3541d52f2557845c622bbce6c94769c5cfde4a', 'content/browser/renderer_host/navigation_request.cc': '1cc4705334a62234112a50428ae3180a5a4a56db1bbdcd1926539e02e13bf481', 'content/browser/client_hints/client_hints.cc': 'e55c0a849614c4c4877105e87535ce0938e4c149f003bf2272cf41d6baf1cc59', 'content/public/browser/content_browser_client.cc': '673966a49fef2d626e04acbd5f7490016a6bc55c3fe6f4ae2fbf1916a64489bd'}
FIREFOX_UA_OWNERS = {'obj/content/browser/browser/navigation_request.o': 'content/browser/renderer_host/navigation_request.cc', 'obj/content/browser/browser/client_hints.o': 'content/browser/client_hints/client_hints.cc', 'obj/chrome/browser/core/chrome_content_browser_client.o': 'chrome/browser/chrome_content_browser_client.cc', 'obj/content/public/browser/browser_sources/content_browser_client.o': 'content/public/browser/content_browser_client.cc'}
FIREFOX_UA_OWNER_SOURCE_PINS = {}
FIREFOX_UA_MARKERS = ('SandiumSearchWireUA.Applied', 'Mozilla/5.0 (Android 17; Mobile; rv:164.0) Gecko/164.0 Firefox/164.0', 'X-Search-Subdivision')
FIREFOX_UA_SCOPE = 'experimental_deamp_enabled_google_com_search_regular_primary_get_android17_wire_and_truthful_ram_capability_no_partner_attribution_excludes_incognito_cct_desktop_override'
FIREFOX_UA_EXPERIMENTAL_GLOBAL = False
FIREFOX_UA_INVERSE_MODE = 'path_raw'
FIREFOX_UA_DYNAMIC_POST = True
MASTHEAD_DAILY_BASE = 'ad415230b79555980ddc96f7dfff8a9fe7a013f3'
MASTHEAD_FAILED_COMPILE_PARENT = 'fd4a2c3c4e1c2798b0a82bf72a47e7bb4941aed7'
MASTHEAD_FAILED_COMPILE_TREE = 'bbf4c5dcaaf51e27f301abe2c6239089494c7b25'
MASTHEAD_FAILED_LINK_PARENT = 'f6de1231691871dd524ab4df8d16ef08f14c74ba'
MASTHEAD_FAILED_LINK_TREE = '7bd40d0669373c459c01d3d14f53ec0514708729'
MASTHEAD_SIGNED_LOGO_PARENT = 'a413fbb81f29557c3ae9e6c6ee4dfce9620c7407'
MASTHEAD_SIGNED_LOGO_TREE = '4c3720de0b8509c23332aabeda70db23c462aef9'
MASTHEAD_NUMBERED_PHYSICAL_CONFIG = 'edc4553e7d03a43e8620d051823656c9c527430a'
MASTHEAD_NUMBERED_BASE = '03e629257ef27d3ab2bb883722d8c25dde186f81'
MASTHEAD_NUMBERED_TREE = '93e47d236fecf0009617f3a736b77f997502a394'
MASTHEAD_NUMBERED_CONFIG = '67c133779b51d640d93de38f0a7b5ab952a18525'
MASTHEAD_DAILY_BUILD = 'ebd79ada222262283a89c1379dcee0e004c3db33'
MASTHEAD_STAGE = 'stage_additive_masthead_contrast.py'
MASTHEAD_STAGE_SHA = 'f1083b3f4c0b907be966af688127a109bd67d49317d1fc6a6caa518efb5e1062'
MASTHEAD_POST = {'third_party/blink/renderer/core/paint/sandium_brand_contrast.h': '76a179fedf341b3531c6f8932cb9f193c2dd8ab4e63001c6336822eed997cf79', 'cc/paint/color_filter.cc': 'c2536db748e3f3bbadc76a4f1ecb7baa7ae0c70fbda4acf78b5778d52f3b8e99', 'third_party/blink/renderer/core/paint/svg_root_painter.cc': 'a0be44f2be87646958aaa681209151815601b13373f6a5c4a18092e1a4b0c5e9'}
UBO_DEFER_UNLIMITED_DICT_ACCOUNTING_STAGE_SHA256 = '5ea7ec5a33fb15be08984143c52791862cd5154cc01517c517fb2f58c2fa0f01'
UBO_STORAGE_OPERATION_KIND_STAGE_SHA256 = '77b750026f37e2b478563e339400cb74f85a18e69db399c740bf2d0cc0ecc2ec'
PINNED_UBO_MODULEPRELOAD_STAGE_SHA256 = 'd806703c8fa999f7c963d935930bea4d9a2ffe3ed914887f4448b1a52b59ef68'
REVIEWED_1957_SAT_FAST_PATH_PARENT = '5c9275515c6907b3c5296906bbcb78d2d2424e3c'
REVIEWED_1956_MANUAL_FRAME_QA_PARENT = 'a82e9a6b9b2a912557e9b221db154d8bc7d32a89'
MANUAL_BEGIN_FRAME_QA_STAGE_SHA256 = '98b24c333bb014f2710f97a3803547288cc06dc75608dcf8cdb3236a02c5c885'
REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE = '40cb4f996f79c0d050e1de29aa59a4ce55293aaa'
REVIEWED_1954_RUNTIME_SOURCE = '4b18c61aa2a36d570b4d7c6c1e210045123b5384'
OMNIBOX_OPTIONAL_FALLBACK_STAGE_SHA256 = '85c54c2c75f64cbcea3d52239120a2709003975954c06b8ac966935029c4c86f'
OMNIBOX_OPTIONAL_FALLBACK_SOURCE_SHA256 = '53671f6f9ced4472820cbbff7ff4121a5625dc50b54b9fd11a9f2bc2acf25502'
REVIEWED_1953_RUNTIME_SOURCE = 'e306c78c259d54222be5e7cc220edcb0bbcba53e'
REVIEWED_1952_RUNTIME_SOURCE = '2d6d2580975fd151b4c5ead41ddf91443c5fcff8'
REVIEWED_1951_QA_SOURCE = '1e05660b0494034dcdb4c7e2bd5d4208fb32ef51'
REVIEWED_1949_QA_SOURCE = 'a2a0d879929ae22474157d5232c3de15675e504e'
REVIEWED_1947_RUNTIME_SOURCE = 'abbb2e15f9ff9d6cc1b3383bc826335b90cb1ebd'
REVIEWED_1946_RUNTIME_SOURCE = '8d247e086ddb9c53e9b189922b903f4c449fed05'
REVIEWED_1945_RUNTIME_SOURCE = 'f5caccf4c6bcf151cde709b7972a4b7b5b6a7a3c'
REVIEWED_1944_RUNTIME_SOURCE = 'fd52f783da9c2b0640808bd7acc0c8f8000a9e53'
REVIEWED_LATEST_MAP_PROOF_SOURCE = 'b61db8d014e4bc06b6ef4509a1171c436efce953'
REVIEWED_POPUP_MAP_PROOF_SOURCE = '78a4543fe7bbca3b0056da440ee7890e2e84d6ca'
REVIEWED_SPEED_MAP_PROOF_SOURCE = '3bc0927fc7093e7dc1872e9b9e71d8c2af696a2c'
REVIEWED_1940_RUNTIME_SOURCE = '234d2520213e9f2cb6ac13e6037881a4315d7add'
REVIEWED_1939_PROOF_ONLY_SOURCE = 'df58e5442c7eae9b450b2253e2bcb6933e75919a'
REVIEWED_1938_SOURCE = 'e91ed98c9d7fbe27dddee10f9fa1dbad746d960e'
REVIEWED_QA_ONLY_SUCCESSOR_SOURCE = 'af5c23954abeae317061b782ebc40c47ab535bf2'
REVIEWED_1936_SOURCE = '13894fd1c5bd658172701a4d51259186be29bc8e'
REVIEWED_1935_SOURCE = '42eb4c940acce11e8ace65b415d390e5a5c1a344'
UBO_NUMERIC_OWNER_TRACE_STAGE_SHA256 = 'd315f42b222dd07bc4364fc8c04eadd8548580281c26d65386ac1ea75c48bfd5'
UBO_NUMERIC_HOST_OWNER_TRACE_STAGE_SHA256 = 'df30253381394b1ed5b2c326d29ac8c203ca7d78d1827805dd6f35b331eafdb8'
UBO_EXACT_ASSET_IDB_TRACE_STAGE_SHA256 = '9538b9232a33dec5e0176bdfcf8e1f92366e18bd9a870632856e495839f645ce'
UBO_EXACT_ASSET_IDB_TXN_FINISH_STAGE_SHA256 = '6fc31ea303119d76006ea3961f9d7a4eff4fa83af9271752e72e94fff4e3cc5b'
UBO_PRIVATE_IDB_TRACEEVENT_STAGE_SHA256 = 'bfb82faf82f5e9f4a577ad321a4f07d86e274dbcbfbbb4a36077e0de3d035d89'
UBO_MODULE_CACHE_PRODUCE_TRACE_STAGE_SHA256 = '34d869b7210b0f7e794f497b74986f5ac0202b82589a169f49bb46b161289ea5'
UBO_CACHE_RESPONSE_FENCE_TRACE_STAGE_SHA256 = '546bfccfda6682e25ce687dc8fbfe435558b4bb944453f327848e222759a3443'
V8_COLLECTION_DESERIALIZATION_STAGE_SHA256 = '9155398f7aced033c679c54e861c0b18093704a8e5c595c0cba9f2e4ab92aebb'
V8_COLLECTION_DESERIALIZATION_SOURCE_SHA256 = 'fa726a8259b7921b4d6187cd768fb9560d92067193cac10f2c93813e2b84c33b'
# Exact native-only successor; preserve the reviewed primitive pass as preimage.
REVIEWED_1958_V8_SINGLE_LOOKUP_PARENT = '2bf23ec91b28500f43dedc13b22ab8fb9fc320d1'
V8_COLLECTION_SINGLE_LOOKUP_STAGE_SHA256 = '774057d3dd7c9e173768002c61e5b330a1f812a9bbef0572e04e4c964868db41'
V8_COLLECTION_SINGLE_LOOKUP_SOURCE_SHA256 = 'ff0ce50c1bb9b2271115d9198e4475a9d373eb971ba5eb4504ad95ba6c38c10e'
DEFAULTS_FAILED_1969 = 'feb468bf555ec96b6000bab043d83cfdb04e07ef'
DEFAULTS_FAILED_1970 = '73c42215a3f59c4b68a610770d6484191aac35b5'
DEFAULTS_PREV_1971 = 'db087f0802e76f140f7d1bcbf4b3ec04d4c104e4'
DEFAULTS_EXACT_1968 = '8c873ca12bba57cf88d1f6bb7661863f8ca579aa'
DEFAULTS_STAGES = [{'name': 'stage_android_trees_in_viz_default_disabled.py', 'sha256': '4311b42d510703e86a265026ae54ed4ac5e17342f83f574a05901c7fceb2af16', 'pre': {'testing/variations/fieldtrial_testing_config.json': 'f080043883bdaa5aaf5e68a10dc9428c68279d141e59a406163cb29c54cd89b7'}, 'post': {'testing/variations/fieldtrial_testing_config.json': 'dccb44b9625d613eb5c921005246023533f70a6c9b7a0c47ba45ea4783da74c6'}, 'check_args': ['@SRC@', '--check'], 'apply_args': ['@SRC@'], 'verify_args': ['@SRC@', '--verify']}, {'name': 'stage_ubo_fresh_suspension_default_off.py', 'sha256': '1a628acbe4762c75627feced90a909815a33a41704587a60360e3a32796fc887', 'pre': {'extensions/browser/crx_installer.cc': '19d84816f41199895237c6122b5fae731bb628188fd0b664d6639b978d8b4348'}, 'post': {'extensions/browser/crx_installer.cc': 'bb1ba98b23a73c8c9e762b2d3ef9d4a093d28545bb2e32fc0d326e95271c8aab'}, 'check_args': ['@SRC@', '--crx', '@CRX@', '--check'], 'apply_args': ['@SRC@', '--crx', '@CRX@'], 'verify_args': []}]
DEFAULTS_RECEIPT = {'sandium_seven_defaults_exact_previous_checkout': 'db087f0802e76f140f7d1bcbf4b3ec04d4c104e4', 'sandium_seven_defaults_behavior_base': '8c873ca12bba57cf88d1f6bb7661863f8ca579aa', 'sandium_seven_defaults_policy': {'ublock_enabled_suspension': 'off_ublock_still_enabled', 'happy_eyeballs_v3': 'enabled_android_default', 'trees_in_viz': 'disabled_default', 'secure_dns': 'automatic_current_provider', 'http3_no_route': 'conditional_tcp_release', 'startup_1961': 'retained', 'ready_notification_1968': 'retained'}, 'sandium_seven_defaults_stage_sha256': {'stage_android_trees_in_viz_default_disabled.py': '4311b42d510703e86a265026ae54ed4ac5e17342f83f574a05901c7fceb2af16', 'stage_ubo_fresh_suspension_default_off.py': '1a628acbe4762c75627feced90a909815a33a41704587a60360e3a32796fc887'}, 'sandium_seven_defaults_source_pre_sha256': {'testing/variations/fieldtrial_testing_config.json': 'f080043883bdaa5aaf5e68a10dc9428c68279d141e59a406163cb29c54cd89b7', 'extensions/browser/crx_installer.cc': '19d84816f41199895237c6122b5fae731bb628188fd0b664d6639b978d8b4348'}, 'sandium_seven_defaults_source_post_sha256': {'testing/variations/fieldtrial_testing_config.json': 'dccb44b9625d613eb5c921005246023533f70a6c9b7a0c47ba45ea4783da74c6', 'extensions/browser/crx_installer.cc': 'bb1ba98b23a73c8c9e762b2d3ef9d4a093d28545bb2e32fc0d326e95271c8aab'}, 'sandium_seven_defaults_scope': 'fresh_verified_bundled_or_explicit_install_suspension_seed_false_existing_prefs_preserved_trees_in_viz_android_default_only_explicit_flags_preserved', 'sandium_seven_defaults_candidate_runtime_verified': False, 'sandium_seven_defaults_reviewed_test_decision': {'outcome': 'rollback1968', 'rejected_candidate_checkout': 'db087f0802e76f140f7d1bcbf4b3ec04d4c104e4', 'rejected_candidate_ci_run': 1971, 'rejected_candidate_job_id': 'ed245929-e19b-4857-a1dd-c8a4620115a6', 'reason': 'actual_native_machine_frame_regression_before_publication', 'failed_native_phase': 'runtime_arm64 compare machine frames', 'actual_machine_frame_regressions': [{'method': 'ReadOneByteString|', 'baseline': [32], 'candidate': [48]}, {'method': '_ZN2v88internal17ValueDeserializer16ReadDenseJSArrayEv', 'baseline': [96], 'candidate': [128]}], 'exact_failed_artifact_sha256': {'v8-map-key-native-stack-proof.json': 'f44e11c237fb9cc32c9e84f79e8c1dd797dd7699b2df4e1fc25c1485863f3224', 'v8-map-key-native-stack-gate.log': '9917830cd8ca044cc92f42665024cd71ca7a97429c39b2f07d9e6f56d2926b8f', 'v8-map-key-native-graph-preflight.json': '2c406e33551bb025850fa1d11989cc16592d924934b878148bcbe89ccaf632d9', 'full-build.log': 'f300396b7b16d560708aef0001ad2426322f195bea5422d455eff6780c24bb46'}, 'exact_rejected_candidate_source_tree_proof_sha256': 'd72a247354b8dd826f12d9056aff4ad32b037e1f864439e6f68ff2432561b50a', 'preflight_passed': True, 'source_restored_exact': True, 'candidate_apk_released': False, 'candidate_runtime_tested': False, 'safe_behavior_parent': '8c873ca12bba57cf88d1f6bb7661863f8ca579aa', 'safe_behavior_parent_independent_proof_sha256': '29eefdd783aabcd94d8ebc0ab826d0680f58ab5c35239c75997885d5549640a7', 'safe_behavior_parent_apk_sha256': '3ff24c52ef9cb0f0fd8f7fef35be83cb623b15c260a16516cfe9f0c04d284cb7', 'safe_behavior_parent_v8_final_source_sha256': {'v8/src/objects/value-serializer.cc': 'ff0ce50c1bb9b2271115d9198e4475a9d373eb971ba5eb4504ad95ba6c38c10e', 'v8/src/objects/value-serializer.h': 'ba5094e679677962f299096896f53ec5dd403e6a51943e103297c3e71ddb0673'}}, 'sandium_seven_defaults_exact_stage_source_proof_sha256': {'stage_android_trees_in_viz_default_disabled.py': 'c93bf79ce5d23483724b13f808268ba3c6931d583b3ee0baf5da9503ea7c29f3', 'stage_ubo_fresh_suspension_default_off.py': '6f5eafe3ac89fb094f158bbb3985a22e98fddf40f69eb48a2453db053d69b737'}, 'sandium_seven_defaults_v8_upstream_map_key_rejected': True, 'sandium_seven_defaults_fresh_install_runtime_verified': False, 'sandium_seven_defaults_explicit_existing_choices_runtime_verified': False, 'sandium_seven_defaults_ubo_signed_crx_unchanged': True}
LOW_REVEAL_PARENT = '961cc44e993f8f13a0349d91cf64899c4eb977ad'
LOW_REVEAL_FIRST_CANDIDATE = '769e2b0ad94acac7ab1d284b0f18e5ede8094611'
LOW_REVEAL_IDENTICAL_RETRY = '16c22bca727e1ecd78e7d3e4749d65061e01b519'
LOW_REVEAL_IDENTICAL_TREE = 'd3071984471b197a39aeb745cf93523f800ef7fa'
LOW_REVEAL_STAGE = 'stage_low_fast_ready_reveal_60ms.py'
LOW_REVEAL_RECEIPT = {'navigation_blur_low_fast_ready_exact_parent': '961cc44e993f8f13a0349d91cf64899c4eb977ad', 'navigation_blur_low_fast_ready_stage_sha256': '23e051b5d55a5de4008ace68177b64dee8abdb6fd5f2aecdd18f6775687ecdba', 'navigation_blur_low_fast_ready_source_pre_sha256': {'content/browser/navigation_transitions/blur_transition_animation_manager.cc': 'c4ee06e3528c8532e57ece24804b9a12e9268bef51632f5f968d88e3583eb934', 'content/browser/navigation_transitions/blur_transition_animation_manager.h': '070bb8688a67d92eaac00bd2204950ec74f3a9b98d8b53d5948f0890c9a1cf2f', 'content/browser/navigation_transitions/blur_transition_animation_manager_unittest.cc': 'bea9d22555e3dd844e5b682a75f5d2850217bd5f9a40f530e9f8e5c0af70f722'}, 'navigation_blur_low_fast_ready_source_post_sha256': {'content/browser/navigation_transitions/blur_transition_animation_manager.cc': '9d99e9bf7f9f51ac4960a55da8a8cddc8d7879efc45ba138f49cd71114263a27', 'content/browser/navigation_transitions/blur_transition_animation_manager.h': '46fa20db3abca13da4b54a7a0be5e3280d06f8ebfc9a62ce952c312a638a04b3', 'content/browser/navigation_transitions/blur_transition_animation_manager_unittest.cc': 'd69b960676e26804d11bdfaf12844d09701c742d2d9a4ddd6811a37e58710afa'}, 'navigation_blur_low_fast_ready_preset_guards_sha256': {'chrome/android/java/src/org/chromium/chrome/browser/base/RawSNavigationAppearance.java': '86254d729327dfd9ca29a67c47a615836efa69d619155aba0cae21c381f925e1', 'content/public/common/content_features.cc': 'ced3cf16094960d6377f935846104c17c29a593e7280b8191fb2d01728c4dd4a', 'testing/variations/fieldtrial_testing_config.json': 'dccb44b9625d613eb5c921005246023533f70a6c9b7a0c47ba45ea4783da74c6'}, 'navigation_blur_low_fast_ready_source_receipt_sha256': 'c44221103ead55df3df7bb29e88ece7bb201f183ec2e79bc5e4a6d532f2d20b4', 'navigation_blur_low_fast_ready_local_check_proof_sha256': 'c9e001e1802623325002d7dceecf970081b5d3cf6b19d323cbae200c95c88b04', 'navigation_blur_low_fast_ready_duration_ms': 60, 'navigation_blur_low_fast_ready_scope': 'stock_low_350ms_150ms_sigma3_committed_live_held_fast_ready_reveal_60ms_only_fallback_other_presets_input_release_unchanged', 'navigation_blur_low_fast_ready_parent_apk_sha256': '4d65656710dd1575a27f84c1e617116d2009d5121fb65d2b07bd2dd0b28e4cda', 'navigation_blur_low_fast_ready_parent_receipt_sha256': 'f878b37140c561838447d7ffeb0c06fc8be48e22b9f46e969dd1ea35ae7b80a7', 'navigation_blur_low_fast_ready_parent_independent_proof_sha256': '8ba9348c321af5f5545134fae5834bb1c18ce67baf78d2777b0207b340609df6', 'navigation_blur_low_fast_ready_native_compile_target': 'obj/content/browser/browser/blur_transition_animation_manager.o', 'navigation_blur_low_fast_ready_source_post_compile_verified': True, 'navigation_blur_low_fast_ready_production_compile_verified': True, 'navigation_blur_low_fast_ready_runtime_verified': False, 'navigation_blur_low_fast_ready_native_unit_runtime_verified': False}
# Source-only diagnostic: timing attribution, not a verified performance improvement.
UBO_EARLY_STARTUP_NUMERIC_STAGE_SHA256 = 'a9bcbee1014f9afaa389b6a0bee205c03b91dec59375f86bbbd5a121707dec7b'
UBO_EARLY_STARTUP_NUMERIC_SOURCE_SHA256 = {'extensions/renderer/shared_l10n_map.cc': 'ae27aed5e48f831f6a981f0213e4dfd878ef92a849c37306da95a159c409470c', 'extensions/browser/renderer_startup_helper.cc': '1af99f2c421afe2888442f21be72add2b4d111424230c78c2aac64feb4c89f0d', 'third_party/blink/renderer/bindings/core/v8/v8_script_runner.cc': 'd0e071bc0d4a0bb5b340e0654ef14ff2e82c8c4519b0a3752250c19f82c36bfe'}
UBO_EARLY_STARTUP_NUMERIC_SCOPE = 'diagnostic_only_no_behavior_or_speed_claim'
REVIEWED_1934_SOURCE = '6f0c568599017844afacf8c56f8ea4060c8e8803'
REVIEWED_1933_SOURCE = '4e3fc4860c966040b7b26531cb37574f230ad4db'
REVIEWED_1932_SOURCE = '45385aebbf23a366739011a1dd5044594690bf8e'
PINNED_UBO_LATE_RESOURCE_PRELOAD_STAGE_SHA256 = '354b8ca89ee4b069c9d96030d800c93bb5be22e766a0940258b165c70f5d643c'
# Rejected #1960 V8 experiment is removed; retain Git ancestry and exact #1959 runtime-proven recipe before held frontier.
REVIEWED_SAFE_1959_FRONTIER_SOURCE = 'd28be1daecd733c2920cfbc631910a205ac8f8ec'
REVIEWED_1960_UBO_FRONTIER_PARENT = '70642d4d2590149c052702a47a2d933f5cc24584'
PINNED_UBO_FRONTIER_STAGE_SHA256 = '28edcdaf31fcca73289838a54a1b5619e1761e96e71533fb639d3d199aead0c9'
PINNED_UBO_FRONTIER_SOURCE_PRE_SHA256 = '4623d250cfbd7a8e694e297cda3534c21982e0c0275dac5fe6dace8cf1fde10d'
PINNED_UBO_FRONTIER_SOURCE_POST_SHA256 = '870b015a31ef53316189ec581f70978a1d18dc9c3dd0a6ae732196a3fdabb76b'
PINNED_UBO_FRONTIER_BYTES = 73950
# Exact non-force rollback of diagnostic-only #1967 (failed #1966 and #1963 ancestry) and regressed #1962 to runtime-safe #1961, plus Ready notification.
REVIEWED_1967_READY_ROLLBACK_PARENT = '6ce00973aaefbfdf9e71ef6ee02ae7980bf71bba'
REVIEWED_1966_READY_ROLLBACK_PARENT = '51d23e937a7caefff94c337225f8393ffd9160f8'
REVIEWED_1963_READY_ROLLBACK_PARENT = '3e0508e7292da84f7ec335754d894ad40c2fcbce'
REVIEWED_1962_READY_ROLLBACK_PARENT = '34bebbb415083a96a916fee0ba9d37456c6cdeec'
REVIEWED_1961_READY_SAFE_SOURCE = 'ff005ab6c7f1b67c78d2b6313784d945362d7b61'
UBO_READY_NOTIFICATION_STAGE_SHA256 = '1bd352b7029001450a999f4e63d9c9bcab64fe8b804487dbb2e2d636253b0060'
UBO_READY_NOTIFICATION_SOURCE_PRE_SHA256 = {'chrome/browser/chrome_content_browser_client_navigation_throttles.cc': '596f2888bcda718b31dda23a2385225b73e6cea26c45e7602abd37f3f9956ecc', 'extensions/browser/api/web_request/extension_web_request_event_router.cc': 'cb18f7f891c954a3fd0689a1f4f5b576e7f7e986f2b62deddccd464a55e73625', 'extensions/browser/api/web_request/extension_web_request_event_router.h': 'bf81d0726299309b4e2f4abd882def4d95d6904a602e06e283064ff0db509545'}
UBO_READY_NOTIFICATION_SOURCE_POST_SHA256 = {'chrome/browser/chrome_content_browser_client_navigation_throttles.cc': '2276d8a30c29bd41a4603b0f1f12919fed8374b17b39607b5ba7ebf4e65991fb', 'extensions/browser/api/web_request/extension_web_request_event_router.cc': '4c18cf035d42112b2be012f6353356d3a429e251ceb201490a2089da8790d565', 'extensions/browser/api/web_request/extension_web_request_event_router.h': '253a8c86054753c24bf45fdb8b0117c3a8f3db80bba32405c3b06fc8b49a31b0'}
UBO_READY_NOTIFICATION_MARKERS = ['SandiumUbo.ReadyListenerTransition', 'SandiumUboStartupGate.ReadyNotification', 'SandiumUboStartupGate.DeadlineReadyRecheck']
UBO_READY_NOTIFICATION_SCOPE = 'non_nestable_ready_notification_original_poll_deadline_preserved'
REVIEWED_1931_SOURCE = '2e901d50f86e961a640b394c4fba990c0c7e58cd'
REVIEWED_UBO_1782_MIGRATION_STAGE_SHA256 = 'b45e8483ae0aba929dd266ccdd02c38a690fb6a037179fa16ead96c6e964ce9a'
REVIEWED_UBO_1782_CRX_SHA256 = 'c72ff916ad89b734a95c9b958306a2433c70456dacc0665036939904e7815590'
REVIEWED_UBO_1782_MANIFEST_SHA256 = '80b4be9b2a809cee03231baf427e6515b588187d9f0f01f776c8d6020441b89c'
REVIEWED_UBO_1782_SOURCE_COMMIT = '6e0acf8de00de87d8982f14ae58a4fdcab258b19'
REVIEWED_1930_SOURCE = '8c220c0e4e812386aec562f21feb0bbd3d85b3e4'
REVIEWED_1929_SOURCE = '3972788503fb185335b561fe023a01aa1f130883'
REVIEWED_1928_SOURCE = 'a13951ffc4625bda7f89f835440cd02213e3035b'
REVIEWED_1927_SOURCE = 'cd8903db6e0ba11ce7ecdde8b58fb868c33562f3'
REVIEWED_1926_SOURCE = '564e277015f6847e5e0102b94abd9abc0333044d'
REVIEWED_1925_SOURCE = '5bc1e4f312e46eb72979f33098137415e5e792cf'
SPEED_OMNIBOX_STAGE_SHA256 = '77a83ea97aa8b70c2727339bb4feb4c00ba2cd5283b5f8affafbbc55326853bc'
SPEED_OMNIBOX_DIAGNOSTIC_CODE_SHA256 = '54e8f14b89b799aff02520be2564f8944e03fb8c2c42a14a6c8f0f09006900af'
SPEED_OMNIBOX_DIAGNOSTIC_RECEIPT_SHA256 = '799cb4285fd2557a4440e4e57ce403aea8d94738897fb50136c612b136d65d45'
SPEED_OMNIBOX_DIAGNOSTIC_ARGS_SHA256 = 'a65c61d31f74261227820155f090998d36b2364ffb2a9822547281ed4038a31d'
SPEED_OMNIBOX_DIAGNOSTIC_FULL_DEX_SHA256 = {'assets/webapk8.dex': '09a7b738ad6703519cbe98347c1af67d3718cc78c0a8e329d7fee54f971f9260', 'classes.dex': 'e680114425cf81d6ec10aa88783c3611514086d12527054ca9c92b1889a8f492', 'classes2.dex': 'e29c3f49bb1846d761cd090aef90e7bb83251437c62ec41b1d63b16ee7cd060a'}
REVIEWED_1924_SOURCE = '974f130421211aa0fd9e026aa33cc6d89d84508d'
REVIEWED_1922_SOURCE = '9cad78f6df404ebe75ddb710d48a420812c4f1f0'
FAILED_DIAGNOSTIC_SOURCE = '77ed043e4ba00073bc5f1d5c7a816c49a4a548a5'
REVIEWED_1921_SOURCE = '28cbd75ab45936ea465a2367a4a816691e96fa25'
FROSTED_CARD_POLISH_STAGE_SHA256 = 'f16b3a3b085706f63a5a41fbb74ed551a6dd4081ad63b928c309f6d1c0c34532'
PINNED_UBO_CODE_CACHE_FIRST_LOAD_STAGE_SHA256 = '303289d9b76c72729bc8a554af7a129d01c3668d5d81cd62140121a025277041'
REVIEWED_1920_SOURCE = 'dea25c484ddc20c286ff93cf3f5feb8490149998'
REVIEWED_1919_SOURCE = 'd9153a604adb3947d9c5665595331f2cb4bd9e69'
REVIEWED_1916_SOURCE = 'e6005403851e1d6a112fa1fcc2e295d19288c769'
REVIEWED_1914_SOURCE = '03b88665c2fd8262818eb1a5ccae5bb595e47cca'
REVIEWED_1913_SOURCE = '80e99c9222b31e2660541b6675752aa638c4dbf2'
PUBLIC_ARM64_ORDERFILE_STAGE_SHA256 = 'eb37d273d4b8040c47a88a4b4b1e38cb88668c32103d42ec584e2010f187d50d'
PUBLIC_ARM64_ORDERFILE_COMPILER_POST_SHA256 = '3840d64dd8b9c11fbbaa8f625f8ef626db21658cf3f48883e5679d5c92a96a31'
PUBLIC_ARM64_ORDERFILE_CIPD_TOKEN = 'Ar29s0ASMyx2fb1Q8ZPq23Bk-P7wkj_xVf5GzPRq6_AC'
REVIEWED_1912_SOURCE = '4a0490a239b13c24156daa62404be5d4dab0592c'
REVIEWED_1910_SOURCE = '2887a462287f174539c949d5526c1f49001eb002'
DERIVED_ART_ORIGIN = 'derived_static_dex_equivalence_not_runtime_observed_on_candidate'
DERIVED_ART_INPUTS = {'stage_sandium_native_art_profile.py': 'c1ce06b67d8a5d068bf512900d8a2ee26695e233ff9337227e71fab859943558', 'sandium_art_profile.py': 'b14cdede66778821abe3098f7b1be28737fe7cd2c26783767025633bdb760199', 'omnibox-fallback-derived-direct-startup-profile.txt': '002eefb7ed2d4c56e03467f0aed64cbd66ac8d44561e9612c44630df0021e5bf', 'omnibox-fallback-derived-direct-exact-profgen-input.json': 'da2825881457a9d03f8ba751bfcd7c0c5af401926349206c8bc27ac0d5400be1', 'omnibox-fallback-derived-direct-profile-provenance.json': '71cad899ae3f1ff1384c7e1c549c2ba35704371ebe0e7d3997215d606e2b266d'}
DERIVED_ART_TARGET_APK_SHA256 = 'e90c16299188415af1952db85f2bbed14b1f73d30e25afe2a0a9bcb21614cacf'
DERIVED_ART_TARGET_DEX_SHA256 = {'classes.dex': 'e680114425cf81d6ec10aa88783c3611514086d12527054ca9c92b1889a8f492', 'classes2.dex': 'e29c3f49bb1846d761cd090aef90e7bb83251437c62ec41b1d63b16ee7cd060a'}
DERIVED_ART_METHODS = 8434
DERIVED_ART_CLASSES = 3021
UBO_STARTUP_SINGLE_NAVIGATION_STAGE_SHA256 = 'a9d58ff77bff7cb21b27d36565f2577d7a94d82030a726ff574bc252674d27be'
REVIEWED_1909_SOURCE = '7c06f958fdc2a223f21aa7c7640404cedb1a431a'
REVIEWED_1908_SOURCE = 'c850598ee8eaacce34cdb26e027b7e45bc0d62c2'
SAT_LEGACY_HYDRATION_STAGE_SHA256 = '8b96f3b2a2b0b843c28e413253707aa233aa4cb9c464a5db1700421c8b79e3a6'
SAT_SCOPED_SCHEMA_STAGE_SHA256 = '9b4f653f34643507b68ca45577888f553a78a79e549e7392063febae0ce79745'
SAT_SCOPED_PREPAINT_RETRY_STAGE_SHA256 = '26e94afe82356352f5c7c69f0361428953c2a325a8b2c83d4e8c175af7a3774c'
SAT_NEGATIVE_HEAD_GUARD_STAGE_SHA256 = '716463220bb6eb2f63cd20891060600d090288923dcbe8f147c6bdf933edb128'
SAT_UNUSED_EDITORIAL_PATH_GUARD_STAGE_SHA256 = 'b2b0ea8485495c6a1e1e3274ec06c64e809db4be9fdc6b27642175731331aab2'
SAT_NEGATIVE_HEAD_GUARD_FUNCTION_POST_SHA256 = '66ae06a55c731c20c46d4e6b193e4083a412170c235bcffe4b9ed38cb0100e84'
SAT_UNUSED_EDITORIAL_PATH_GUARD_FUNCTION_POST_SHA256 = '15aadf7b5e5981adfa60c0e397461bfc65d6839822d0cab9fc78382812624bfd'
# Only late semantic scope adoption changes; historical SAT fixes stay pinned.
SAT_LATE_SCOPE_PARENT = '4ea7b3924d82891397d51a82762dcfe7ebf1bfff'
SAT_LATE_SCOPE_PARENT_TREE = 'ee54d21eb161148ed356613c84d188d0442abfb4'
SAT_LATE_SCOPE_PARENT_BUILD_BLOB = '927c3afa1bf4fba3c008d13a2042418e5bed8d99'
SAT_LATE_SCOPE_STAGE = 'stage_sat_late_editorial_scope.py'
SAT_LATE_SCOPE_VERIFIER = 'verify_sat_late_editorial_scope_final.py'
SAT_LATE_SCOPE_STAGE_SHA256 = '1f287f419dc693b7507c9ef17093c486c9e50b6a70b626f24aca2e7e307ef6cc'
SAT_LATE_SCOPE_VERIFIER_SHA256 = 'b708c7a1b420606bf346a22838fa5340e30c4ba4efb3eada2e85b0cc63b8b2a0'
SAT_LATE_SCOPE_FUNCTION_POST_SHA256 = '85df3312d0ee697980d47a9e6af5e12cdf2fecf53e2209c63add8bfbcfe46c99'
SAT_LATE_SCOPE_OTHER_FUNCTION_SHA256 = {'bool Document::SandiumScopedBeforeFirstPaint() const {': '3d333853708c340e70f3c4bfde36df9c351bcf06137d30d89dd202fef714a083', 'void Document::MarkFirstPaint() {': '1aed9a28b74d5d0409682239b41ae6eeff5252b12acf84cafd0786895c817c98', 'bool SandiumPreflightEntry(': 'cb8ddb3f3f4c34299808a18d349738e27ea0e68de534133707d924c8bb8e1c06', 'unsigned Document::SandiumTypographyPixels(Element& element) {': '15aadf7b5e5981adfa60c0e397461bfc65d6839822d0cab9fc78382812624bfd', 'bool Document::SandiumKeepDeclaredLiveProseAuthored() {': 'fcac193736c77112e6c884c1423b55dde409fca94534b75768b777e5bae9834c', 'unsigned Document::SandiumLegacyTypographyPixels(Element& element) {': 'b793cb287f2823b2534538ebd8a67304babadf32f47d13edc0d88abd843b948e'}
SAT_LATE_SCOPE_COMPILE_TARGET = 'obj/third_party/blink/renderer/core/core_hot/document.o'
# Only owned Google Search/News badge layout changes, not native De-AMP navigation.
DEAMP_BADGE_STAGE = 'stage_deamp_google_badge_owned_footprint.py'
DEAMP_BADGE_STAGE_SHA256 = 'bb1f32ba931842db9a47e91f81d22b08b87d47a37be663e147340b1e16c088f0'
DEAMP_BADGE_BLOCK_PRE = '33b7302b1062bf8355981ae0a13840c5f3d596d32f68086587710ea79c81d848'
DEAMP_BADGE_BLOCK_POST = '71ab1fd7611f06e4f92bcfed1411f151f7c8a808bcc2a81ec462f65ab377a746'
DEAMP_BADGE_SCRIPT_PRE = 'd163e72b5ce3615921422ae625a22bf53e1cb6e7a1f5d3e87f76cc1efd27359f'
DEAMP_BADGE_SCRIPT_POST = 'f5e9b671edd5b9b131a52dbe8bdcc0e3281c17f8f3d89c336b3635f870b41dee'
DEAMP_BADGE_OBJECT = 'obj/chrome/renderer/renderer/chrome_render_frame_observer.o'
DEAMP_BADGE_NATIVE_SOURCE_PINS = {'chrome/browser/sandium_deamp/amp_head.h': 'd2774a0ac98e71e85688c316c94a36c5388306549cc1223f3c14ea859c8b4b67', 'chrome/browser/sandium_deamp/handler.cc': 'eb99aca63866a09f20b1c8e498853ee36f4fb1f74a8847f4e2553a6c6e90410b', 'chrome/browser/sandium_deamp/handler.h': '010d7a4a52cb583c44ca85813ad811a7515f11bf8057ffeb814c71574a9e1471', 'chrome/browser/sandium_deamp/body_sniffer_url_loader.cc': 'cba1ddfef21556f63add4f8cd65e9f3ceaa0977a3c6ce97b11aa9795f9d9ea70', 'chrome/browser/sandium_deamp/body_sniffer_url_loader.h': '0c5c35367918f6a425f910c0e483e0a04e7bc4df1c4ce8eead3e148c39e3e6e0', 'chrome/browser/sandium_deamp/body_sniffer_throttle.cc': 'f5ca9f2e3bcbde45ca94e45dcdd72eb242fe2cdb1b38e9b7366d04ba263798a1', 'chrome/browser/sandium_deamp/body_sniffer_throttle.h': 'e7f86461b5a5780c54d718173b86d0621fed769b356de715a16f9f2fd616b11c', 'chrome/browser/sandium_deamp/pending_url.h': '745680f3a341e3f3f528599f30772bf10f565e8743848ebcb3db4c6d051edf6e', 'chrome/browser/sandium_deamp/publisher_origin.h': '31236f16513cbd1a6d9e0b557d61c279565ac11e2a0b48a6b008c289d28ed45f'}
DEAMP_BADGE_EVENT_PROOF = {'desktop_exact_stage_fixture_sha256': '4c21131ae0f2311172af3b75b3bfd7e1f97db5e20172d796f503bf212219f032', 'desktop_exact_stage_cases_passed': 15, 'search_and_news_source_shift_px': -92, 'search_and_news_candidate_shift_px': 0, 'controlled_preserved_badge_width_px': 88, 'controlled_accessibility_hidden_and_trusted_click_verified': True, 'controlled_spa_restore_cases_passed': 9, 'baseline_c75_oppo_public_monitor_sha256': '33ce5359b037eaba9917bcdbbb678a47c3207681c2af87adeaae19f2a6d5447c', 'baseline_c75_oppo_scored_visits': 5, 'baseline_c75_oppo_postpaint_amp_handoffs': 0, 'baseline_c75_oppo_deamp_setting_verified': False, 'scope': 'local_exact_script_desktop_proof_not_candidate_android_runtime'}
GUARDED_TAB_PRECONNECT_STAGE_SHA256 = '6f8d3639d23a41d81834492f7c871169fe6c0a0259810c2445fde6733f0169c2'
REVIEWED_1907_SOURCE = '81f496e9e31df802202d7f9265f605a3c402db8f'
SAT_MAIN_HYDRATION_STAGE_SHA256 = 'ebb61c8d9754c55cbafba0fbcb86d49fad26b6005522f0f0ed8b2d1a436f4de2'
REVIEWED_1906_SOURCE = '58c329d1234e4a2daaf92a2e45aa37b546deffc6'
REVIEWED_1905_SOURCE = '548c2b35a730dbc734d5fd30f8f3bf16f8d979ca'
NAV_BLUR_SLOW_PAINT_STAGE_SHA256 = '2409cefa4813336dd38d27ca8adf5677a390d50bbf3f43f02d9457973b929632'
REVIEWED_1904_SOURCE = 'e98a7e6e28c6a4e64278da75d9356b30448f59a5'
HE3_NO_QUIC_ROUTE_STAGE_SHA256 = '5065168b4fc964b26dffce3fa5bd5045eec35d22386c777d6581f0d43d67eeed'
REVIEWED_1903_SOURCE = '5e595020cb03f7a4363b23fd47c3c84bf46329f8'
HE3_FIRST_JOB_STAGE_SHA256 = 'c114c2c4bc8ffb2fe0c923a1ee6b9d46f414de02b39b43e6f89080d8581a583b'
REVIEWED_1902_SOURCE = 'a69184ed3d0da63eabc967a7e46cf6d688da94be'
SECURE_DNS_DEFAULT_STAGE_SHA256 = '616febcb258119209922c3add8042a9d8895403e9b75d822230e313729dc4371'
REVIEWED_1901_SOURCE = '7c0498e262978ae5729e72983259ae4284a21826'
REVIEWED_1898_SOURCE = '76b559ba997024dd2919c27b6495e9563b79322a'
REVIEWED_1897_SOURCE = '67c98f2839bbdaaebd1b27af4958c7784109c077'
NAV_BLUR_PRESET_GATE_SHA256 = 'a6930dc475398eee7ae4256d681cd32ca6fec9514d784b3dfd03731937c61fcd'
REVIEWED_1896_SOURCE = 'e3a3616b4356eb5ef2bcaca2b4fa09a3fcf395ea'
REVIEWED_1893_SOURCE = '7f239650947db4c52926a581fcecdbcdd1c314b2'
REVIEWED_1858_SOURCE = 'a4e66c3dc10f93c7f574cb53861a6ca79c568e61'
PARENT = '3601a037e8092a2cb7091309d4c889d91a7dc375'
REVIEWED_1816_PREVIOUS = '721784b65e6340863ec78de388fe1f0a1bbc9618'
REVIEWED_1800_PARENT = '051f6891bd1e5fee8f5d0e68951a8c59fa6a235f'
REVIEWED_1799_PARENT = '8e82271d54c5ca86217c3cc98a7407b57085fdbc'
REVIEWED_1798_PARENT = '815c972378b4d4b75c92f055a49dff3e75cb6ff1'
REVIEWED_1797_PARENT = 'd1850f448e5c4c15e1d83dd243fb0f231684a506'
REVIEWED_1794_PARENT = 'f7fa11105fd028ecaaf19be9f82e06c7675aafcd'
REVIEWED_1793_PARENT = '23a0e6844661167e446b1b67962a53ff05abd385'
REVIEWED_1792_PARENT = 'a1696291b225900729cf509b3aff388fc3cbf46a'
REVIEWED_1791_PARENT = '6ab2d27fc16d6ae60ddd3bda540fb7e8f33f860f'
REVIEWED_1788_PARENT = 'e30366321f52b1c88bbe2937c4ca3c67b3151a29'
REVIEWED_1787_PARENT = '507c0bc49b0a4dbfc5f3bf515eb154b3599a7207'
REVIEWED_1786_PARENT = '94a09c9a099be00b196a3fa01dc3c9ce6b45b5ef'
REVIEWED_1785_PARENT = 'bf4d80ef6a09d3422f3285a4b44764c2450b9ce4'
REVIEWED_1784_PARENT = 'dd6932a67e8c80d5d90e6f89c6194f912cf424ee'
REVIEWED_1783_PARENT = '310062941697c4461c7e60e872ce72aab0ebf46e'
REVIEWED_1782_PARENT = 'd8668867185cba0b2b47aaee7fbed4554cfdf9a8'
REVIEWED_1781_PARENT = 'cc337d4ab58bb92684456d276253eb73f4c70640'
REVIEWED_1780_PARENT = '3427e648a4dc1996ff0804e267052bac0723705d'
REVIEWED_1779_PARENT = 'd96291032a3356353c8f3476b4731b85e37d9653'
REVIEWED_1778_PARENT = '01bb64d8ba3848a93af233e51fc2b7a2aea8359a'
REVIEWED_1777_PARENT = '6f0d5f1f9d5e42b9c06ed2cf2c6852697c146c51'
REVIEWED_1776_PARENT = 'cee5ab1795d7f90886cad4ce947947566dc9fced'
REVIEWED_PREVIOUS_PARENT = '9e5ba90c14554e0da4593e36e6136176af92985f'
REVIEWED_1774_PARENT = 'fa15fd47dad6b8e24d78b18fa55988cc7e0732ed'
REVIEWED_1771_PARENT = '4f0d81f61abcd16b3818b7f38143ebb7badcc39c'
REVIEWED_1770_PARENT = '620195765bd8489f2ac37f2ed672c5c25f2d7d65'
REVIEWED_1769_PARENT = '537dd4598dd1741b4fd170fdd86a108398fd929d'
REVIEWED_1768_PARENT = '83bebcd053b2990042c1e12ff707697cb58d8420'
REVIEWED_1767_PARENT = '00891981bb9f771ecc83a1f32ee626b02150a839'
REVIEWED_1766_PARENT = '12fc7226db16e59074a1a30ee78f624bcc128394'
REVIEWED_1765_PARENT = '9b2414d80acca2d0ab1d00ef89fd00cd313dc9ee'
REVIEWED_1764_PARENT = '6d523cf9a236b2f20473b8ed0c89a23d844e56ca'
REVIEWED_1763_PARENT = 'aa1564d91211c490f3e0f10cf7e3382786515c9d'
REVIEWED_1762_PARENT = '1892c481b5cab4be3bb6941bdf74ad60fd339608'
REVIEWED_1761_PARENT = '677ad4e2132edf69c4836a144979bf29f44a094f'
REVIEWED_STARTUP_TRACE_PARENT = '283d5534823409a0a0985e30a5e22f3dd9f576a8'
REVIEWED_GOOGLE_RENDERER_PARENT = '33d5a4c775b4bb957871cb60a3861ddf247f593e'
REVIEWED_DARK_TEXT_FIX_PARENT = 'b1af4e1efcc813fa28138a32a8c70f29410d848c'
REVIEWED_BLINK_UTF8_FIX_PARENT = '9bcdf22143dcbb7c6c609a10d4a3cc1fad0580a4'
REVIEWED_APPEARANCE_RETRY_PARENT = 'a457beb9f1770d09c3d46ec9df8aaba1b12623ce'
REVIEWED_COMBINED_RETRY = 'a7dafb2c63fa4d1da9d34599419580c95c197e16'
REVIEWED_SIGNED_1752 = '360c092f23508eb65c1fdb78f5aae5758a6ed140'
REVIEWED_COMBINED_SOURCE = 'b2dd1b42ab4e6726ab1d1833a39162cfbc95e2bb'
RECOVERY_SOURCE = '7def8562ae5ed622c61b48dc0fdbd58e6a2bbade'
RECOVERY_WORKFLOW = '857c49c4-3e39-4010-a2c0-4e76d7463f53'
RECOVERY_RECEIPT = 'bc400c10a82d893dbcd96093b01cac0f6111348e1e4ae1d3bafcdcadfa46bcc3'
RECOVERY_RECEIPT_SHA = '8ececb1c3d428b8c3f53326151840cdf159a1467300c6f955a271bd4746188b0'
RECOVERY_BASE = 'e5afd51287b8e07a684675124b6d17441a20b14d9d2eeeaf22df5bf2a8307038'
RECOVERY_MANIFEST_SHA = '30455bc8892d9744df4d8ee0e4de96772ff63c642d5e3220525078b62d36a06b'
COMPLETED_PRODUCER = 'cee5ab1795d7f90886cad4ce947947566dc9fced'
COMPLETED_PRODUCER_ARGS_SHA256 = 'a65c61d31f74261227820155f090998d36b2364ffb2a9822547281ed4038a31d'
COMPLETED_PRODUCER_ARCHIVE_BYTES = 6476609719
COMPLETED_PRODUCER_ARCHIVE_SHA256 = 'bf7d1633333d8c43bd6358ee99622f7b181cc510ab77c35f03f55938815b3880'
SOURCE_OVERLAY_PRODUCER = 'd98f0dda5f43ea7cb6cf8ab2d8e76c58bc75c9e3'
UI_MANIFEST = '652083df3897d1cb948bbf0032599ea72379d9431d111da063451d4cf8d0147a'
FOLLOWUPS = 'd833730a4c418a14c04cfa5d1c01f7699fa721629162c9889dc66ca66c26af88'
JOB = 'raws-1538-ubo-apk'
RECIPE = 'ba0755150c15aba8ed53278aef717dcace3239235e7f6ae352fd74b768d79774'
PATCH = '98711eb0f37e3111af828ca27bd7779946b3794433c7dcca3325c966c6c3d9b8'
WORK = ROOT/'work/source'
ART = ROOT/'artifacts'
APK_ART = ROOT/'.ubo-apk'
HANDOFF = ROOT/'.ubo-slices'
COMPLETED = ROOT/'.ubo-completed'
# Signed QA artifact only; reuse the established experiment artifact basename.
APK_NAME = 'RawS-Extensions-MV2-test.apk'
ARCHIVES_H2_QA_PATCH_SHA256 = '011faebc98a08cc028a1b4d72046f68794ae293d33820cdd739fa2d933ab6d29'
ARCHIVES_H2_QA_PINS_SHA256 = '09d128fc9eec3df129609fe361abb574fa591928c695c1d4ccfe4a14fed67347'
ARCHIVES_H2_QA_CHROMIUM = '52bdd21723d5db0c9ab11716d38feac74828cf84'
ARCHIVES_H2_QA_SCOPE = 'https://www.archives.gov/founding-docs/declaration-transcript'
ARCHIVES_H2_QA_MODE = 'android-default-on-exact-route'
LAST = 4

def experiment_https_ubuntu_sources(raw):
    # Only replace the two observed Ubuntu package endpoints. Preserve suites,
    # components, architecture, Signed-By, file layout, and all other sources.
    swaps = (
        (b'http://us-east-1.ec2.archive.ubuntu.com/ubuntu',
         b'https://archive.ubuntu.com/ubuntu'),
        (b'http://security.ubuntu.com/ubuntu', b'https://security.ubuntu.com/ubuntu'),
    )
    lines = []
    for line in raw.splitlines(keepends=True):
        if not line.lstrip().startswith((b'URIs:', b'deb ', b'deb-src ')):
            lines.append(line)
            continue
        for before, after in swaps:
            line = re.sub(rb'(?<!\S)' + re.escape(before) + rb'(?=/?(?:\s|$))',
                          after, line)
        lines.append(line)
    return b''.join(lines)


def install_experiment_host_and_hooks(env):
    # Scope transport tuning to this experiment's disposable CircleCI VM.
    # Require the full pinned install and runhooks; never continue after failure.
    file = Path('/etc/apt/apt.conf.d/98sandium-experiment-transport')
    if file.exists() or file.is_symlink():
        raise ValueError('Unexpected pre-existing Sandium runner APT configuration')
    settings = (
        'Acquire::http::Timeout "25";\n'
        'Acquire::https::Timeout "25";\n'
        'Acquire::http::Pipeline-Depth "0";\n'
        'Acquire::Retries "2";\n'
        'Dpkg::Use-Pty "0";\n'
    )
    with tempfile.TemporaryDirectory(prefix='sandium-apt-') as tmp:
        config = Path(tmp) / file.name
        config.write_text(settings, encoding='ascii')
        subprocess.run(['sudo', '-n', 'install', '-m', '0644', str(config), str(file)],
                       check=True, timeout=15)
        restored_sources = []
        try:
            sources_dir = Path('/etc/apt/sources.list.d')
            sources = [Path('/etc/apt/sources.list'),
                       *sorted(sources_dir.glob('*.sources')),
                       *sorted(sources_dir.glob('*.list'))]
            for index, source in enumerate(sources):
                if source.is_symlink() or not source.is_file():
                    continue
                raw = source.read_bytes()
                revised = experiment_https_ubuntu_sources(raw)
                if revised == raw:
                    continue
                mode = oct(source.stat().st_mode & 0o777)[2:].zfill(4)
                original = Path(tmp) / f'{index}.original'
                replacement = Path(tmp) / f'{index}.https'
                original.write_bytes(raw)
                replacement.write_bytes(revised)
                restored_sources.append((source, original, mode))
                subprocess.run(['sudo', '-n', 'install', '-m', mode,
                                str(replacement), str(source)], check=True, timeout=15)
            print('SANDIUM_HTTPS_UBUNTU_SOURCES=' + str(len(restored_sources)), flush=True)
            if not restored_sources:
                raise ValueError('No expected Ubuntu HTTP endpoints were present to replace')
            print('SANDIUM_BOUNDED_APT_TRANSPORT=25s,retries=2,http-pipeline=0', flush=True)
            install_host_and_hooks(1, env, ART)
        finally:
            try:
                for source, original, mode in reversed(restored_sources):
                    subprocess.run(['sudo', '-n', 'install', '-m', mode,
                                    str(original), str(source)], check=True, timeout=15)
            finally:
                subprocess.run(['sudo', '-n', 'rm', '--', str(file)], check=True, timeout=15)


def slice_index():
    n=int(os.environ['RAWS_UBO_SLICE'])
    if n not in range(1,LAST+1):
        raise ValueError('Invalid experiment slice')
    return n

def candidate_remote_command(out, metrics, target, budget, *, fast_test_apk=False):
    if not fast_test_apk:
        return remote_command(out, metrics, target, budget)
    if target != 'chrome_public_apk' or not 1 <= budget <= 2700:
        raise ValueError('Unexpected Fast test APK target or budget')
    cmd = remote_command(out, metrics, target, min(budget, 1500))
    if budget > 1500:
        # Match the existing restore-only approach: only change the outer
        # wall-clock limit, not the fingerprinted strict-remote invocation.
        prefix = ['timeout', '--signal=INT', '--kill-after=60s', '1500s',
                  'autoninja', '-strict_remote']
        if cmd[:len(prefix)] != prefix:
            raise ValueError('Unexpected Fast strict-remote timeout prefix')
        cmd[3] = f'{budget}s'
    return cmd


def single_stage():
    value = os.environ.get('RAWS_UBO_SINGLE_STAGE','false')
    if value not in ('true','false'):
        raise ValueError('Invalid single-stage mode')
    if value == 'true' and slice_index() != 1:
        raise ValueError('Single-stage mode requires stage 1')
    return value == 'true'


def slice_identity(n):
    return dict(schema=3, stage=n, workflow=os.environ['CIRCLE_WORKFLOW_ID'],
                checkout=os.environ['CIRCLE_SHA1'], base=BASE, recipe=RECIPE, patch=PATCH,
                args_fragment=file_sha(KIT/'args.gn.fragment'),
                reseed_exact_baseline=reseed_baseline_identity())


def git(cwd, *args):
    return subprocess.check_output(['git', '-C', str(cwd), *args], text=True).strip()


def apply_no_pause_candidate(src, name, digest, *extra_args):
    path = KIT/'next_no_pause'/name
    if path.is_symlink() or file_sha(path) != digest:
        raise ValueError('Wrong reviewed Sandium candidate input: '+name)
    if name.endswith('.patch'):
        for flags in (['--check'], []):
            subprocess.run(['git', 'apply', '--whitespace=error', *flags, str(path)],
                           cwd=src, check=True)
    else:
        subprocess.run([sys.executable, str(path), str(src), *extra_args], check=True)
    print('SANDIUM_REVIEWED_CANDIDATE_STAGED='+name, flush=True)


def reviewed_public_orderfile_stage():
    path = KIT/'next_no_pause'/'stage_public_arm64_orderfile.py'
    if path.is_symlink() or not path.is_file() or file_sha(path) != PUBLIC_ARM64_ORDERFILE_STAGE_SHA256:
        raise ValueError('Wrong reviewed native orderfile stage')
    return path


def validate_public_orderfile_inputs(inputs):
    expected = {
        'orderfile.arm64.out': (10532506, 'fecb10e5'),
        'pgo_profile.arm64.profdata': (245438472, '7b06eb0e'),
    }
    if not isinstance(inputs, dict) or set(inputs) != set(expected):
        raise ValueError('Invalid pinned native optimization pair')
    for name, (size, crc) in expected.items():
        entry = inputs[name]
        if (not isinstance(entry, dict) or set(entry) != {'bytes','crc32','sha256'}
                or entry['bytes'] != size or entry['crc32'] != crc
                or not isinstance(entry['sha256'], str)
                or not re.fullmatch(r'[0-9a-f]{64}', entry['sha256'])):
            raise ValueError('Invalid verified native optimization input: '+name)
    return inputs


def stage_public_orderfile(src, out, args):
    # The original completed seed is verified and restored before this stage.
    # Hooks have provisioned the public CIPD PGO/orderfile package. Keep args.gn
    # identical; the only change is the admitted compiler GN default.
    if (out/'args.gn').read_bytes() != args:
        raise ValueError('Restored args changed before native orderfile stage')
    path = reviewed_public_orderfile_stage()
    line = subprocess.check_output([sys.executable, str(path), str(src)],
                                   cwd=src, text=True, timeout=120).strip()
    parts = line.split(' ',2)
    if (len(parts) != 3 or parts[0] != 'SANDIUM_ARM64_ORDERFILE_STAGE_READY=1'
            or parts[1] != PUBLIC_ARM64_ORDERFILE_COMPILER_POST_SHA256):
        raise ValueError('Native orderfile stage did not emit reviewed postimage')
    inputs = validate_public_orderfile_inputs(json.loads(parts[2]))
    if (file_sha(src/'build/config/compiler/BUILD.gn') != PUBLIC_ARM64_ORDERFILE_COMPILER_POST_SHA256
            or (out/'args.gn').read_bytes() != args):
        raise ValueError('Native orderfile stage changed unexpected build inputs')
    (ART/'public-arm64-orderfile-inputs.json').write_text(json.dumps({
        'stage_sha256':PUBLIC_ARM64_ORDERFILE_STAGE_SHA256,
        'compiler_gn_post_sha256':PUBLIC_ARM64_ORDERFILE_COMPILER_POST_SHA256,
        'cipd_token':PUBLIC_ARM64_ORDERFILE_CIPD_TOKEN,
        'args_sha256':hashlib.sha256(args).hexdigest(),
        'inputs':inputs,
    },indent=2)+'\n')
    print(line, flush=True)
    return inputs


def reviewed_derived_art_inputs():
    inputs = {name: KIT/'next_no_pause'/name for name in DERIVED_ART_INPUTS}
    for name,path in inputs.items():
        if path.is_symlink() or not path.is_file() or file_sha(path) != DERIVED_ART_INPUTS[name]:
            raise ValueError('Wrong exact reviewed derived ART input: '+name)
    exact = json.loads(inputs['omnibox-fallback-derived-direct-exact-profgen-input.json'].read_text())
    expected = {
        'source_commit':REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE,
        'apk_sha256':DERIVED_ART_TARGET_APK_SHA256,
        'dex_sha256':DERIVED_ART_TARGET_DEX_SHA256,
        'profile_sha256':DERIVED_ART_INPUTS['omnibox-fallback-derived-direct-startup-profile.txt'],
    }
    derived = json.loads(inputs['omnibox-fallback-derived-direct-profile-provenance.json'].read_text())
    observed = derived.get('source_observed_sanitized_startup_profile_receipt',{})
    if (exact != expected or derived.get('target_exact_dex_profile_input') != expected
            or derived.get('profile_origin') != DERIVED_ART_ORIGIN
            or derived.get('selection') != 'direct'
            or derived.get('derived_profile_sha256') != expected['profile_sha256']
            or derived.get('rule_subset_of_source') is not True
            or derived.get('methods') != DERIVED_ART_METHODS
            or derived.get('owner_classes') != DERIVED_ART_CLASSES
            or derived.get('pinned_ubo_code_cache_first_load_rolled_back') is not True
            or derived.get('speed_omnibox_stage_sha256') != SPEED_OMNIBOX_STAGE_SHA256
            or derived.get('optional_omnibox_fallback_stage_sha256') != OMNIBOX_OPTIONAL_FALLBACK_STAGE_SHA256
            or derived.get('optional_omnibox_fallback_source_sha256') != OMNIBOX_OPTIONAL_FALLBACK_SOURCE_SHA256
            or derived.get('diagnostic_receipt_sha256') != SPEED_OMNIBOX_DIAGNOSTIC_RECEIPT_SHA256
            or derived.get('diagnostic_code_archive_sha256') != SPEED_OMNIBOX_DIAGNOSTIC_CODE_SHA256
            or derived.get('diagnostic_full_dex_sha256') != SPEED_OMNIBOX_DIAGNOSTIC_FULL_DEX_SHA256
            or derived.get('diagnostic_args_sha256') != SPEED_OMNIBOX_DIAGNOSTIC_ARGS_SHA256
            or derived.get('diagnostic_dex_markers_verified') is not True
            or derived.get('diagnostic_signer_certificate_sha256') != '32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0'
            or derived.get('inline_cache_annotations') != 0
            or derived.get('private_urls_or_content') is not False
            or observed.get('source_commit') != REVIEWED_1908_SOURCE
            or observed.get('apk_sha256') != 'd89df18b6fe178dac284f4f87f4d780e530d814b6cfcda0792a6ec2deed4eac1'
            or observed.get('profile_sha256') != 'dafa7f242dc55bea545595fb61722ebd4121d1f92abf5c049c9d0fb34c80d32d'
            or observed.get('dex_sha256') != {'classes.dex':'35b28f04f498790adfa60102a0710ab5eddd3240bd6becc2ddb0b483d9d6c108',
                                                'classes2.dex':'116683ba83baecef3dd8a1c853d49e6735aa4088330986ec4a18d80e35be6281'}
            or derived.get('source_public_sanitized_profile_commit') != 'b93e04c1ffa2e38ae7eb341f853a91ea8a7aaa6b'
            or derived.get('source_public_sanitized_profile_sha256') != '9d773b8a155fa03cb95f813b5293c5a460d9a5294db0aaf65f495c5b0dd8caa0'
            or derived.get('source_public_sanitized_profile_rules_equal_to_local') is not True):
        raise ValueError('Derived ART evidence does not match exact reviewed #1908 to optional omnibox DEX diagnostic lineage')
    return inputs


def stage_derived_art_profile(src):
    inputs = reviewed_derived_art_inputs()
    subprocess.run([sys.executable, str(inputs['stage_sandium_native_art_profile.py']),
                    str(src), str(inputs['omnibox-fallback-derived-direct-startup-profile.txt']),
                    str(inputs['omnibox-fallback-derived-direct-exact-profgen-input.json']),
                    '--derivation', str(inputs['omnibox-fallback-derived-direct-profile-provenance.json']),
                    '--helper', str(inputs['sandium_art_profile.py'])], check=True, timeout=120)
    # Copy only the reviewed code-only provenance, never an observed user profile.
    import shutil
    shutil.copyfile(inputs['omnibox-fallback-derived-direct-profile-provenance.json'],
                    ART/'art-profile-derivation.json')
    return inputs


def validate_derived_art_report(report, apk_sha):
    if (not isinstance(report, dict)
            or report.get('apk_sha256') != apk_sha
            or report.get('dex_sha256') != DERIVED_ART_TARGET_DEX_SHA256
            or report.get('source_profile_sha256') != DERIVED_ART_INPUTS['omnibox-fallback-derived-direct-startup-profile.txt']
            or report.get('roundtrip_coverage') != 1.0
            or report.get('flags_lost') != 0
            or report.get('methods') != DERIVED_ART_METHODS
            or report.get('classes') != DERIVED_ART_CLASSES
            or report.get('unique_nonarray_rules') != DERIVED_ART_METHODS + DERIVED_ART_CLASSES
            or report.get('inline_cache_annotations_omitted') != 0
            or report.get('array_class_rules_not_representable') != 0
            or not isinstance(report.get('profile_sha256'),str)
            or not re.fullmatch(r'[0-9a-f]{64}',report['profile_sha256'])):
        raise ValueError('Signed candidate ART profile did not match exact derived DEX proof')
    return report



def verify_frosted_apk_signer(sdk, apk, expected):
    # Use the APK verifier's authenticated signer certificates, not CLI prose.
    import tempfile
    jar = sdk/'lib/apksigner.jar'
    if not jar.is_file():
        raise ValueError('Android SDK apksig verifier library is missing')
    with tempfile.TemporaryDirectory() as work:
        verifier = Path(work)/'VerifyFrostedApkSigner.java'
        verifier.write_text('import com.android.apksig.ApkVerifier;\nimport java.io.File;\nimport java.security.MessageDigest;\nimport java.util.HexFormat;\nimport java.util.List;\nimport java.security.cert.X509Certificate;\n\nclass VerifyFrostedApkSigner {\n  public static void main(String[] args) throws Exception {\n    var result = new ApkVerifier.Builder(new File(args[0])).build().verify();\n    if (!result.isVerified() || result.isVerifiedUsingV31Scheme()) {\n      throw new IllegalArgumentException("APK verification failed or unexpected signing rotation");\n    }\n    List<X509Certificate> certs = result.getSignerCertificates();\n    if (certs.size() != 1) {\n      throw new IllegalArgumentException("Wrong verified APK signer count: " + certs.size());\n    }\n    String actual = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")\n        .digest(certs.get(0).getEncoded()));\n    if (!actual.equals(args[1])) {\n      throw new IllegalArgumentException("Wrong verified APK signer SHA256: " + actual);\n    }\n    System.out.println("SANDIUM_VERIFIED_APK_SIGNER_SHA256=" + actual);\n  }\n}\n', encoding='ascii')
        subprocess.run(['java', '--class-path', str(jar), str(verifier),
                        str(apk), expected], check=True, timeout=120)


def verify_derived_art_profile(src, apk, inputs):
    art_verify = ART/'art-profile-final-verified.json'
    subprocess.run([sys.executable, str(inputs['sandium_art_profile.py']), 'verify',
                    '--apk', str(apk),
                    '--profile', str(inputs['omnibox-fallback-derived-direct-startup-profile.txt']),
                    '--provenance', str(inputs['omnibox-fallback-derived-direct-exact-profgen-input.json']),
                    '--java', str(src/'third_party/jdk/current/bin/java'),
                    '--classpath', str(src/'third_party/android_sdk/public/cmdline-tools/latest/lib/profgen-classpath.jar'),
                    '--report', str(art_verify)], check=True, timeout=300)
    report=validate_derived_art_report(json.loads(art_verify.read_text()),file_sha(apk))
    report.update(profile_origin=DERIVED_ART_ORIGIN,
                  derivation_provenance_sha256=DERIVED_ART_INPUTS['omnibox-fallback-derived-direct-profile-provenance.json'],
                  target_dex_commit=REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE,
                  observed_source_commit=REVIEWED_1908_SOURCE,
                  device_runtime_observed_on_candidate=False)
    art_verify.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    return report,art_verify


def stage_archives_h2_qa(src):
    """Apply a byte-pinned, exact-route Android trial to the disposable source."""
    patch = KIT/'next_no_pause'/'sandium-h2-archives-qa.patch'
    pins = KIT/'next_no_pause'/'sandium-h2-archives-qa-pins.json'
    if (patch.is_symlink() or not patch.is_file()
            or file_sha(patch) != ARCHIVES_H2_QA_PATCH_SHA256
            or pins.is_symlink() or not pins.is_file()
            or file_sha(pins) != ARCHIVES_H2_QA_PINS_SHA256):
        raise ValueError('Wrong reviewed Archives H2 QA patch or source pins')
    receipt = json.loads(pins.read_text())
    if (receipt['schema'] != 1
            or git(src, 'rev-parse', 'HEAD') != ARCHIVES_H2_QA_CHROMIUM
            or receipt['chromium'] != ARCHIVES_H2_QA_CHROMIUM
            or receipt['patch_sha256'] != ARCHIVES_H2_QA_PATCH_SHA256
            or receipt['scope'] != ARCHIVES_H2_QA_SCOPE
            or receipt['mode'] != ARCHIVES_H2_QA_MODE):
        raise ValueError('Archives H2 QA is not on the reviewed source and scope')
    paths = receipt['paths']
    touched = [line.split('\t', 2)[2]
               for line in git(src, 'apply', '--numstat', str(patch)).splitlines()]
    if len(touched) != len(paths) or set(touched) != set(paths):
        raise ValueError('Archives H2 QA changes unexpected native paths')
    for name, hashes in paths.items():
        source = safe_path(src, name)
        if source.is_symlink() or (source.exists() and not source.is_file()):
            raise ValueError('Unexpected Archives H2 QA source kind: '+name)
        current = file_sha(source) if source.is_file() else None
        if current != hashes['before']:
            raise ValueError('Archives H2 QA native preimage drift: '+name+
                             ' actual='+str(current))
    git(src, 'apply', '--check', '--whitespace=error', str(patch))
    git(src, 'apply', '--whitespace=error', str(patch))
    for name, hashes in paths.items():
        source = safe_path(src, name)
        if not source.is_file() or file_sha(source) != hashes['after']:
            raise ValueError('Archives H2 QA native postimage drift: '+name)
    print('SANDIUM_ARCHIVES_H2_QA_STAGED='+ARCHIVES_H2_QA_PATCH_SHA256,
          flush=True)


def stage_sandium_combined_followup(src):
    manifest = json.loads((KIT/'sandium-combined-followup.json').read_text())
    if (manifest.get('base') != REVIEWED_COMBINED_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~106') != REVIEWED_COMBINED_SOURCE
            or manifest.get('tree') != git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~106^{tree}')):
        raise ValueError('Wrong reviewed Sandium combined parent tree')
    patch = KIT/'sandium-combined-followup.patch'
    if file_sha(patch) != manifest.get('sha256'):
        raise ValueError('Wrong reviewed Sandium combined patch')
    drift = []
    for name,pins in manifest['paths'].items():
        path = safe_path(src,name)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('Unexpected Sandium combined input kind: '+name)
        actual = file_sha(path) if path.is_file() else None
        if actual != pins['before']:
            drift.append((name, pins['before'], actual))
    if drift:
        for name, expected, actual in drift:
            print(f'SANDIUM_INPUT_DRIFT {name} expected={expected} actual={actual}', flush=True)
        raise ValueError(f'Sandium combined preimage drift: {len(drift)} paths')
    git(src,'apply','--check','--whitespace=error',str(patch))
    git(src,'apply','--whitespace=error',str(patch))
    for name,pins in manifest['paths'].items():
        if file_sha(safe_path(src,name)) != pins['after']:
            raise ValueError('Sandium combined postimage drift: '+name)


def gate():
    if (os.environ.get('CIRCLE_BRANCH'), os.environ.get('CIRCLE_JOB'),
        os.environ.get('CIRCLE_PROJECT_REPONAME')) not in (
            (BRANCH, JOB, 'Sandium-2'),
            (BRANCH, f'{JOB}-{slice_index()}', 'Sandium-2')):
        raise ValueError('Wrong project, branch, or job')
    if any(k.startswith('RAWS_') and any(t in k for t in ('KEYSTORE','KEY_PASSWORD','SIGNING'))
           for k in os.environ):
        raise ValueError('Experiment must not receive RawS signing credentials')
    if (single_stage() or os.environ.get('RAWS_UBO_RESEED_FROM_1980') != 'true'
            or os.environ.get('RAWS_UBO_COMPLETED_SEED') != ''
            or os.environ.get('RAWS_ALLOW_FRESH_SEED') != 'false'):
        raise ValueError('Exact held #1980 reseed-only mode required; no completed seed substitution')
    actual_head = git(ROOT,'rev-parse','HEAD')
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1',actual_head).split()!=[actual_head,RESEED_ARCHIVE_PARENT]
            or git(ROOT,'rev-parse',RESEED_ARCHIVE_PARENT+'^{tree}')!=RESEED_ARCHIVE_PARENT_TREE
            or git(ROOT,'rev-parse',RESEED_ARCHIVE_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py')!=RESEED_ARCHIVE_PARENT_BUILD
            or git(ROOT,'rev-parse',RESEED_ARCHIVE_PARENT+':.circleci/config.yml')!=RESEED_CONFIG
            or git(ROOT,'rev-list','--parents','-n','1',RESEED_ARCHIVE_PARENT).split()!=[RESEED_ARCHIVE_PARENT,RESEED_PROOF_PARENT]
            or set(git(ROOT,'diff','--no-renames','--name-status',RESEED_ARCHIVE_PARENT,actual_head).splitlines())!={'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or git(ROOT,'rev-parse',RESEED_PROOF_PARENT+'^{tree}')!=RESEED_PROOF_PARENT_TREE
            or git(ROOT,'rev-parse',RESEED_PROOF_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py')!=RESEED_PROOF_PARENT_BUILD
            or git(ROOT,'rev-parse',RESEED_PROOF_PARENT+':.circleci/config.yml')!=RESEED_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',RESEED_PROOF_PARENT,RESEED_ARCHIVE_PARENT).splitlines())!={'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or git(ROOT,'rev-list','--parents','-n','1',RESEED_PROOF_PARENT).split()!=[RESEED_PROOF_PARENT,RESEED_PARENT]
            or git(ROOT,'rev-parse',RESEED_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py')!=RESEED_PARENT_BUILD
            or git(ROOT,'rev-parse',RESEED_PARENT+':.circleci/config.yml')!=RESEED_PARENT_CONFIG
            or git(ROOT,'rev-parse',actual_head+':.circleci/config.yml')!=RESEED_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',RESEED_PARENT,actual_head).splitlines())!={
                'M\t.circleci/config.yml','M\tci/experiments/raws-1538-ubo-apk/build.py'}):
        raise ValueError('Wrong exact CI-only reseed child; no product source delta permitted')
    feature_head = RESEED_PARENT
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1',feature_head).split()!=[feature_head,SUCCESSOR_PARENT]
            or git(ROOT,'rev-parse',SUCCESSOR_PARENT+'^{tree}')!=SUCCESSOR_PARENT_TREE
            or git(ROOT,'rev-parse',SUCCESSOR_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py')!=SUCCESSOR_PARENT_BUILD
            or git(ROOT,'rev-parse',SUCCESSOR_PARENT+':.circleci/config.yml')!=UBO_BETA_CONFIG
            or git(ROOT,'rev-parse',feature_head+':.circleci/config.yml')!=SUCCESSOR_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',SUCCESSOR_PARENT,feature_head).splitlines())!={
                'M\t.circleci/config.yml','M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+SLOW_QUIC_STAGE,
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+COOKIE_NOTICES_STAGE}):
        raise ValueError('Wrong exact #2011 HE3/cookie candidate child')
    successor_stage_paths()
    beta_head=SUCCESSOR_PARENT
    beta_stage=KIT/'next_no_pause'/UBO_BETA_STAGE
    crx_stage=KIT/'next_no_pause'/CRX_PICKER_STAGE
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1',beta_head).split()!=[beta_head,UBO_BETA_PARENT]
            or git(ROOT,'rev-parse',UBO_BETA_PARENT+'^{tree}')!=UBO_BETA_PARENT_TREE
            or git(ROOT,'rev-parse',UBO_BETA_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py')!=UBO_BETA_PARENT_BUILD
            or git(ROOT,'rev-parse',UBO_BETA_PARENT+':.circleci/config.yml')!=FIREFOX_UA_CANDIDATE_CONFIG
            or git(ROOT,'rev-parse',beta_head+':.circleci/config.yml')!=UBO_BETA_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',UBO_BETA_PARENT,beta_head).splitlines()) != {
                'M\t.circleci/config.yml','M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+UBO_BETA_STAGE,
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+CRX_PICKER_STAGE}
            or beta_stage.is_symlink() or not beta_stage.is_file() or file_sha(beta_stage)!=UBO_BETA_STAGE_SHA
            or crx_stage.is_symlink() or not crx_stage.is_file() or file_sha(crx_stage)!=CRX_PICKER_STAGE_SHA):
        raise ValueError('Wrong exact signed uBO beta + CRX picker child')
    # Keep #2004 itself as the exact input to its historical chain. The actual
    # checkout remains separately bound above and by every later CI SHA check.
    ua_head=UBO_BETA_PARENT
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1',ua_head).split() != [ua_head,FIREFOX_UA_CAPABILITY_PARENT]
            or git(ROOT,'rev-parse',FIREFOX_UA_CAPABILITY_PARENT+'^{tree}') != FIREFOX_UA_CAPABILITY_PARENT_TREE
            or git(ROOT,'rev-parse',FIREFOX_UA_CAPABILITY_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != FIREFOX_UA_CAPABILITY_PARENT_BUILD_BLOB
            or git(ROOT,'rev-parse',FIREFOX_UA_CAPABILITY_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/'+FIREFOX_UA_STAGE) != FIREFOX_UA_CAPABILITY_PARENT_STAGE_BLOB
            or git(ROOT,'rev-parse',ua_head+':.circleci/config.yml') != FIREFOX_UA_CANDIDATE_CONFIG
            or git(ROOT,'rev-parse',FIREFOX_UA_CAPABILITY_PARENT+':.circleci/config.yml') != FIREFOX_UA_CANDIDATE_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',FIREFOX_UA_CAPABILITY_PARENT,ua_head).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+FIREFOX_UA_STAGE}):
        raise ValueError('Exact #2003 Android17 truthful-capability child mismatch')
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1',FIREFOX_UA_CAPABILITY_PARENT).split() != [FIREFOX_UA_CAPABILITY_PARENT,FIREFOX_UA_FAILED_STYLE_PARENT]
            or git(ROOT,'rev-parse',FIREFOX_UA_FAILED_STYLE_PARENT+'^{tree}') != FIREFOX_UA_FAILED_STYLE_TREE
            or git(ROOT,'rev-parse',FIREFOX_UA_FAILED_STYLE_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/'+FIREFOX_UA_STAGE) != FIREFOX_UA_FAILED_STYLE_STAGE_BLOB
            or git(ROOT,'rev-parse',FIREFOX_UA_FAILED_STYLE_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != FIREFOX_UA_FAILED_STYLE_BUILD_BLOB
            or git(ROOT,'rev-parse',ua_head+':.circleci/config.yml') != FIREFOX_UA_CANDIDATE_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',FIREFOX_UA_FAILED_STYLE_PARENT,FIREFOX_UA_CAPABILITY_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+FIREFOX_UA_STAGE}):
        raise ValueError('Exact #2002 compiler-style-only retry mismatch')
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1',FIREFOX_UA_FAILED_STYLE_PARENT).split() != [FIREFOX_UA_FAILED_STYLE_PARENT,FIREFOX_UA_FAILED_SOURCE_PARENT]
            or git(ROOT,'rev-parse',FIREFOX_UA_FAILED_SOURCE_PARENT+'^{tree}') != FIREFOX_UA_FAILED_SOURCE_TREE
            or git(ROOT,'rev-parse',FIREFOX_UA_FAILED_SOURCE_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/'+FIREFOX_UA_STAGE) != FIREFOX_UA_FAILED_SOURCE_STAGE_BLOB
            or git(ROOT,'rev-parse',ua_head+':.circleci/config.yml') != FIREFOX_UA_CANDIDATE_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',FIREFOX_UA_FAILED_SOURCE_PARENT,FIREFOX_UA_FAILED_STYLE_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+FIREFOX_UA_STAGE}):
        raise ValueError('Exact #2001 generated-source-pin-only retry mismatch')
    candidate_head=FIREFOX_UA_FAILED_SOURCE_PARENT
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1',candidate_head).split() != [candidate_head,FIREFOX_UA_PARENT]
            or git(ROOT,'rev-parse',FIREFOX_UA_PARENT+'^{tree}') != FIREFOX_UA_PARENT_TREE
            or git(ROOT,'rev-parse',FIREFOX_UA_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != FIREFOX_UA_PARENT_BUILD
            or git(ROOT,'rev-parse',ua_head+':.circleci/config.yml') != FIREFOX_UA_CANDIDATE_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',FIREFOX_UA_PARENT,candidate_head).splitlines()) != {
                'M\t.circleci/config.yml',
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+FIREFOX_UA_STAGE}
            or (KIT/'next_no_pause'/FIREFOX_UA_STAGE).is_symlink()
            or not (KIT/'next_no_pause'/FIREFOX_UA_STAGE).is_file()
            or file_sha(KIT/'next_no_pause'/FIREFOX_UA_STAGE) != FIREFOX_UA_STAGE_SHA):
        raise ValueError('Exact separately reviewed Firefox UA candidate child mismatch')
    numbered_head = FIREFOX_UA_PARENT
    # Independently pin both the config-only numbering commit and this
    # additive native leaf. Re-run the full historical C81 gate below on
    # its exact signed reference; do not relax any older source pin.
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1',numbered_head).split() != [numbered_head,MASTHEAD_SIGNED_LOGO_PARENT]
            or git(ROOT,'rev-list','--parents','-n','1',MASTHEAD_SIGNED_LOGO_PARENT).split() != [MASTHEAD_SIGNED_LOGO_PARENT,MASTHEAD_FAILED_LINK_PARENT]
            or git(ROOT,'rev-parse',MASTHEAD_SIGNED_LOGO_PARENT+'^{tree}') != MASTHEAD_SIGNED_LOGO_TREE
            or set(git(ROOT,'diff','--no-renames','--name-status',MASTHEAD_SIGNED_LOGO_PARENT,numbered_head).splitlines()) != {
                'M\t.circleci/config.yml',
                'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or git(ROOT,'rev-list','--parents','-n','1',MASTHEAD_FAILED_LINK_PARENT).split() != [MASTHEAD_FAILED_LINK_PARENT,MASTHEAD_FAILED_COMPILE_PARENT]
            or git(ROOT,'rev-parse',MASTHEAD_FAILED_LINK_PARENT+'^{tree}') != MASTHEAD_FAILED_LINK_TREE
            or set(git(ROOT,'diff','--no-renames','--name-status',MASTHEAD_FAILED_LINK_PARENT,MASTHEAD_SIGNED_LOGO_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+MASTHEAD_STAGE,
                'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or git(ROOT,'rev-list','--parents','-n','1',MASTHEAD_FAILED_COMPILE_PARENT).split() != [MASTHEAD_FAILED_COMPILE_PARENT,MASTHEAD_NUMBERED_BASE]
            or git(ROOT,'rev-parse',MASTHEAD_FAILED_COMPILE_PARENT+'^{tree}') != MASTHEAD_FAILED_COMPILE_TREE
            or set(git(ROOT,'diff','--no-renames','--name-status',MASTHEAD_FAILED_COMPILE_PARENT,MASTHEAD_SIGNED_LOGO_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+MASTHEAD_STAGE,
                'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or git(ROOT,'rev-list','--parents','-n','1',MASTHEAD_NUMBERED_BASE).split() != [MASTHEAD_NUMBERED_BASE,MASTHEAD_DAILY_BASE]
            or git(ROOT,'rev-parse',MASTHEAD_NUMBERED_BASE+'^{tree}') != MASTHEAD_NUMBERED_TREE
            or git(ROOT,'rev-parse',MASTHEAD_DAILY_BASE+'^{tree}') != '5b776ac11c7213a0591c4263b7c13fc3d9d1fe95'
            or git(ROOT,'rev-parse',MASTHEAD_DAILY_BASE+':ci/experiments/raws-1538-ubo-apk/build.py') != MASTHEAD_DAILY_BUILD
            or git(ROOT,'rev-parse',MASTHEAD_NUMBERED_BASE+':ci/experiments/raws-1538-ubo-apk/build.py') != MASTHEAD_DAILY_BUILD
            or git(ROOT,'rev-parse',MASTHEAD_NUMBERED_BASE+':.circleci/config.yml') != MASTHEAD_NUMBERED_CONFIG
            or git(ROOT,'rev-parse',MASTHEAD_SIGNED_LOGO_PARENT+':.circleci/config.yml') != MASTHEAD_NUMBERED_CONFIG
            or git(ROOT,'rev-parse',numbered_head+':.circleci/config.yml') != MASTHEAD_NUMBERED_PHYSICAL_CONFIG
            or set(git(ROOT,'diff','--no-renames','--name-status',MASTHEAD_DAILY_BASE,MASTHEAD_NUMBERED_BASE).splitlines()) != {'M\t.circleci/config.yml'}
            or set(git(ROOT,'diff','--no-renames','--name-status',MASTHEAD_NUMBERED_BASE,MASTHEAD_SIGNED_LOGO_PARENT).splitlines()) != {
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+MASTHEAD_STAGE,
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+DEAMP_PARTIAL_SELFCLOSE_STAGE,
                'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or (KIT/'next_no_pause'/MASTHEAD_STAGE).is_symlink()
            or not (KIT/'next_no_pause'/MASTHEAD_STAGE).is_file()
            or file_sha(KIT/'next_no_pause'/MASTHEAD_STAGE) != MASTHEAD_STAGE_SHA
            or (KIT/'next_no_pause'/DEAMP_PARTIAL_SELFCLOSE_STAGE).is_symlink()
            or not (KIT/'next_no_pause'/DEAMP_PARTIAL_SELFCLOSE_STAGE).is_file()
            or file_sha(KIT/'next_no_pause'/DEAMP_PARTIAL_SELFCLOSE_STAGE) != DEAMP_PARTIAL_SELFCLOSE_STAGE_SHA256):
        raise ValueError('Exact additive masthead child or numbered artifact base mismatch')
    head = MASTHEAD_DAILY_BASE
    # Daily stable child after exact C80 diagnostic; no QA source stage calls.
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or C81_PARENT_APK is not None or C81_PARENT_PROOF is not None
            or not re.fullmatch(r'[0-9a-f]{64}', C81_FAILED_DIAGNOSTIC_EVIDENCE_SHA256)
            or hashlib.sha256(json.dumps(C81_FAILED_DIAGNOSTIC_PARENT,sort_keys=True,separators=(',',':')).encode()).hexdigest() != C81_FAILED_DIAGNOSTIC_EVIDENCE_SHA256
            or C81_FAILED_DIAGNOSTIC_PARENT.get('checkout') != C81_PARENT or C81_FAILED_DIAGNOSTIC_PARENT.get('tree') != C81_PARENT_TREE
            or C81_FAILED_DIAGNOSTIC_PARENT.get('status') != 'failed' or C81_FAILED_DIAGNOSTIC_PARENT.get('apk_published') is not False
            or C81_FAILED_DIAGNOSTIC_PARENT.get('exact_1980_restore_observed') is not True
            or git(ROOT,'rev-list','--parents','-n','1',head).split() != [head,C81_PARENT]
            or git(ROOT,'rev-parse',C81_PARENT+'^{tree}') != C81_PARENT_TREE
            or git(ROOT,'rev-parse',C81_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != C81_PARENT_BUILD_BLOB
            or git(ROOT,'rev-parse',C81_PARENT+':.circleci/config.yml') != C81_CONFIG_BLOB
            or git(ROOT,'rev-parse',head+':.circleci/config.yml') != C81_CONFIG_BLOB
            or set(git(ROOT,'diff','--no-renames','--name-status',C81_PARENT,head).splitlines()) != {
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+C81_FACET_STAGE,
                'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or (KIT/'next_no_pause'/C81_FACET_STAGE).is_symlink()
            or not (KIT/'next_no_pause'/C81_FACET_STAGE).is_file()
            or file_sha(KIT/'next_no_pause'/C81_FACET_STAGE) != C81_FACET_STAGE_SHA256):
        raise ValueError('Exact C81 stable facet child / terminal failed C80 source identity mismatch')
    # Cache-only retry of exact failed pre-archive C80. No native stage change.
    if (git(ROOT,'rev-list','--parents','-n','1',C81_PARENT).split() != [C81_PARENT,C80_CACHE_RETRY_PARENT]
            or git(ROOT,'rev-parse',C80_CACHE_RETRY_PARENT+'^{tree}') != C80_CACHE_RETRY_PARENT_TREE
            or git(ROOT,'rev-parse',C80_CACHE_RETRY_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != C80_CACHE_RETRY_PARENT_BUILD_BLOB
            or git(ROOT,'rev-parse',C80_CACHE_RETRY_PARENT+':.circleci/config.yml') != C80_CACHE_RETRY_PARENT_CONFIG_BLOB
            or git(ROOT,'rev-parse',C81_PARENT+':.circleci/config.yml') != C80_CACHE_RETRY_CONFIG_BLOB
            or set(git(ROOT,'diff','--no-renames','--name-status',C80_CACHE_RETRY_PARENT,C81_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'M\t.circleci/config.yml'}):
        raise ValueError('Exact C80 cache-key-only retry identity mismatch')
    if (git(ROOT,'rev-list','--parents','-n','1',C80_CACHE_RETRY_PARENT).split() != [C80_CACHE_RETRY_PARENT,C80_MULTITARGET_PARENT]
            or git(ROOT,'rev-parse',C80_MULTITARGET_PARENT+'^{tree}') != C80_MULTITARGET_PARENT_TREE
            or git(ROOT,'rev-parse',C80_MULTITARGET_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != C80_MULTITARGET_PARENT_BUILD_BLOB
            or git(ROOT,'rev-parse',C80_MULTITARGET_PARENT+':.circleci/config.yml') != C80_MULTITARGET_PARENT_CONFIG_BLOB
            or git(ROOT,'rev-parse',C80_CACHE_RETRY_PARENT+':.circleci/config.yml') != C80_MULTITARGET_CONFIG_BLOB
            or set(git(ROOT,'diff','--no-renames','--name-status',C80_MULTITARGET_PARENT,C80_CACHE_RETRY_PARENT).splitlines()) != {
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+C80_MULTITARGET_STAGE,
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'M\t.circleci/config.yml'}
            or (KIT/'next_no_pause'/C80_MULTITARGET_STAGE).is_symlink()
            or not (KIT/'next_no_pause'/C80_MULTITARGET_STAGE).is_file()
            or file_sha(KIT/'next_no_pause'/C80_MULTITARGET_STAGE) != C80_MULTITARGET_STAGE_SHA256):
        raise ValueError('Exact C80 diagnostic child / synchronised #1980 cache pin leaf mismatch')
    if (git(ROOT,'rev-list','--parents','-n','1',C80_MULTITARGET_PARENT).split() != [C80_MULTITARGET_PARENT, OWNED_DNS_QA_PARENT]
            or git(ROOT,'rev-parse',OWNED_DNS_QA_PARENT+'^{tree}') != OWNED_DNS_QA_PARENT_TREE
            or git(ROOT,'rev-parse',OWNED_DNS_QA_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != OWNED_DNS_QA_PARENT_BUILD_BLOB
            or git(ROOT,'rev-parse',OWNED_DNS_QA_PARENT+':.circleci/config.yml') != OWNED_DNS_QA_PARENT_CONFIG_BLOB
            or git(ROOT,'rev-parse',C80_MULTITARGET_PARENT+':.circleci/config.yml') != OWNED_DNS_QA_PARENT_CONFIG_BLOB
            or set(git(ROOT,'diff','--no-renames','--name-status',OWNED_DNS_QA_PARENT,C80_MULTITARGET_PARENT).splitlines()) != {
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+OWNED_DNS_QA_BASE_STAGE,
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+OWNED_DNS_QA_STAGE,
                'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or any((KIT/'next_no_pause'/name).is_symlink() or not (KIT/'next_no_pause'/name).is_file()
                or file_sha(KIT/'next_no_pause'/name) != digest for name,digest in OWNED_DNS_QA_STAGE_PINS.items())):
        raise ValueError('Exact C78 owned DNS QA child identity or staged input mismatch')
    if (git(ROOT,'rev-list','--parents','-n','1',OWNED_DNS_QA_PARENT).split() != [OWNED_DNS_QA_PARENT, SAT_LATE_SCOPE_PARENT]
            or git(ROOT,'rev-list','--parents','-n','1',SAT_LATE_SCOPE_PARENT).split() != [SAT_LATE_SCOPE_PARENT, '71384748a715f4bcbbfcbf4a098ac3e564350aa9']
            or git(ROOT,'rev-parse',SAT_LATE_SCOPE_PARENT+'^{tree}') != SAT_LATE_SCOPE_PARENT_TREE
            or git(ROOT,'rev-parse',SAT_LATE_SCOPE_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != SAT_LATE_SCOPE_PARENT_BUILD_BLOB
            or git(ROOT,'rev-parse',SAT_LATE_SCOPE_PARENT+':.circleci/config.yml') != 'bb1c28b129887afa10f71dc09128e7e49c452fc1'
            or set(git(ROOT,'diff','--no-renames','--name-status',SAT_LATE_SCOPE_PARENT,OWNED_DNS_QA_PARENT).splitlines()) != {
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+SAT_LATE_SCOPE_STAGE,
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+SAT_LATE_SCOPE_VERIFIER,
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/'+DEAMP_BADGE_STAGE,
                'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or any((KIT/'next_no_pause'/name).is_symlink() or not (KIT/'next_no_pause'/name).is_file()
                   or file_sha(KIT/'next_no_pause'/name) != digest for name,digest in
                   {SAT_LATE_SCOPE_STAGE:SAT_LATE_SCOPE_STAGE_SHA256,
                     SAT_LATE_SCOPE_VERIFIER:SAT_LATE_SCOPE_VERIFIER_SHA256,
                     DEAMP_BADGE_STAGE:DEAMP_BADGE_STAGE_SHA256}.items())
            or git(ROOT,'rev-list','--parents','-n','1','71384748a715f4bcbbfcbf4a098ac3e564350aa9').split() != ['71384748a715f4bcbbfcbf4a098ac3e564350aa9', '7bef6ada0cced373c52a158dd24451b163d3f301']
            or git(ROOT,'rev-parse','71384748a715f4bcbbfcbf4a098ac3e564350aa9'+'^{tree}') != 'b1b1bb8763f27615d845f27147bccaff4a71ff9a'
            or git(ROOT,'rev-parse','7bef6ada0cced373c52a158dd24451b163d3f301'+'^{tree}') != 'bcbe6271c95153dfcbfb6bd85277645697f2493a'
            or git(ROOT,'rev-parse','71384748a715f4bcbbfcbf4a098ac3e564350aa9'+':ci/experiments/raws-1538-ubo-apk/build.py') != '17bfada43080c7354c23632d87cf0a31fbffe512'
            or git(ROOT,'rev-parse','7bef6ada0cced373c52a158dd24451b163d3f301'+':ci/experiments/raws-1538-ubo-apk/build.py') != 'c5d850bc2e2ead30e8b45b66a9bd77cb8016029c'
            or set(git(ROOT,'diff','--no-renames','--name-status','7bef6ada0cced373c52a158dd24451b163d3f301',SAT_LATE_SCOPE_PARENT).splitlines()) != set(['A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_about_pipeline_number.py', 'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_android_frame_deadline_qa.py', 'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/verify_about_build_binary_xml.py', 'M\tci/experiments/raws-1538-ubo-apk/build.py'])
            or set(git(ROOT,'diff','--no-renames','--name-status','71384748a715f4bcbbfcbf4a098ac3e564350aa9',SAT_LATE_SCOPE_PARENT).splitlines()) != set(['A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_about_pipeline_number.py', 'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_android_frame_deadline_qa.py', 'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/verify_about_build_binary_xml.py', 'D\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_sandium_owned_ad_async_priority.py', 'M\tci/experiments/raws-1538-ubo-apk/build.py'])
            or (KIT/'next_no_pause'/'stage_sandium_owned_ad_async_priority.py').exists() or (KIT/'next_no_pause'/'stage_sandium_owned_ad_async_priority.py').is_symlink()
            or any((KIT/'next_no_pause'/name).is_symlink() or not (KIT/'next_no_pause'/name).is_file()
                   or file_sha(KIT/'next_no_pause'/name) != digest for name,digest in {'stage_about_pipeline_number.py': 'b17f98405369f3ad9837470c4323e7e892994ea0d5ff95533f5894d5e336fec2', 'verify_about_build_binary_xml.py': 'cb37adcf8d8c13898ce8b3c36b04a24ff3162a47891ae47fb3e565be648c6fa5', 'stage_android_frame_deadline_qa.py': '2fc1e56a305c190769c429432bc94b5635e7b4b036a444acd285d4f772e60938'}.items())):
        raise ValueError('Exact C77 SAT+owned De-AMP badge successor identity, C75/C76 rollback lineage, or candidate inputs mismatch')
    if (actual_head != os.environ.get('CIRCLE_SHA1')
            or git(ROOT,'rev-list','--parents','-n','1','7bef6ada0cced373c52a158dd24451b163d3f301').split() != ['7bef6ada0cced373c52a158dd24451b163d3f301', LOW_REVEAL_IDENTICAL_RETRY]
            or git(ROOT,'rev-list','--parents','-n','1',LOW_REVEAL_IDENTICAL_RETRY).split() != [LOW_REVEAL_IDENTICAL_RETRY, LOW_REVEAL_FIRST_CANDIDATE]
            or git(ROOT,'rev-list','--parents','-n','1',LOW_REVEAL_FIRST_CANDIDATE).split() != [LOW_REVEAL_FIRST_CANDIDATE, LOW_REVEAL_PARENT]
            or any(git(ROOT,'rev-parse',c+'^{tree}') != LOW_REVEAL_IDENTICAL_TREE for c in (LOW_REVEAL_FIRST_CANDIDATE, LOW_REVEAL_IDENTICAL_RETRY))
            or any(git(ROOT,'rev-parse',c+':ci/experiments/raws-1538-ubo-apk/build.py') != '0f77a9a4a8d826d4061c568263536bb860d77ebb' for c in (LOW_REVEAL_FIRST_CANDIDATE, LOW_REVEAL_IDENTICAL_RETRY))
            or any(git(ROOT,'rev-parse',c+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_low_fast_ready_reveal_60ms.py') != 'd17e5a024d29404706ba176123db7b244016fe87' for c in (LOW_REVEAL_FIRST_CANDIDATE, LOW_REVEAL_IDENTICAL_RETRY))
            or set(git(ROOT,'diff','--no-renames','--name-status',LOW_REVEAL_PARENT,LOW_REVEAL_FIRST_CANDIDATE).splitlines()) != {'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_low_fast_ready_reveal_60ms.py', 'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or git(ROOT,'diff','--no-renames','--name-status',LOW_REVEAL_FIRST_CANDIDATE,LOW_REVEAL_IDENTICAL_RETRY)
            or set(git(ROOT,'diff','--no-renames','--name-status',LOW_REVEAL_IDENTICAL_RETRY,'7bef6ada0cced373c52a158dd24451b163d3f301').splitlines()) != {'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or git(ROOT,'rev-list','--parents','-n','1',LOW_REVEAL_PARENT).split() != [LOW_REVEAL_PARENT, DEFAULTS_PREV_1971]
            or git(ROOT,'rev-parse',LOW_REVEAL_PARENT+'^{tree}') != '95fe6b950298e8c12a392fc2c305598222acc2a9'
            or git(ROOT,'rev-parse',LOW_REVEAL_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != 'f9b6534d4e25988c09b1ee2321867b22020b903e'
            or set(git(ROOT,'diff','--no-renames','--name-status',LOW_REVEAL_PARENT,'7bef6ada0cced373c52a158dd24451b163d3f301').splitlines()) != {'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_low_fast_ready_reveal_60ms.py', 'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or (KIT/'next_no_pause'/LOW_REVEAL_STAGE).is_symlink() or not (KIT/'next_no_pause'/LOW_REVEAL_STAGE).is_file()
            or file_sha(KIT/'next_no_pause'/LOW_REVEAL_STAGE) != LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_stage_sha256']
            or git(ROOT,'rev-list','--parents','-n','1',DEFAULTS_PREV_1971).split() != [DEFAULTS_PREV_1971, DEFAULTS_FAILED_1970]
            or git(ROOT,'rev-list','--parents','-n','1',DEFAULTS_FAILED_1970).split() != [DEFAULTS_FAILED_1970, DEFAULTS_FAILED_1969]
            or git(ROOT,'rev-parse',DEFAULTS_PREV_1971+'^{tree}') != 'bdd303a64e8fd37745b8d024a75576ae6ed131b0'
            or git(ROOT,'rev-parse',DEFAULTS_FAILED_1970+'^{tree}') != '3a064970f7ccaaa398137fcc3e4f4d6f2ac597b2'
            or git(ROOT,'rev-parse',DEFAULTS_PREV_1971+':ci/experiments/raws-1538-ubo-apk/build.py') != '8da3dda49de67c9cd224d2be7eb192c4c7f252ed'
            or git(ROOT,'rev-parse',DEFAULTS_FAILED_1970+':ci/experiments/raws-1538-ubo-apk/build.py') != 'a38544fdc37070a84b3330ff6be9ea2d2b7beb77'
            or git(ROOT,'rev-parse',DEFAULTS_PREV_1971+':ci/experiments/raws-1538-ubo-apk/next_no_pause/verify_v8_map_key_native_stack.py') != '39af21aec558cc04f60de4488a15caf22708fd9f'
            or git(ROOT,'rev-parse',DEFAULTS_FAILED_1970+':ci/experiments/raws-1538-ubo-apk/next_no_pause/verify_v8_map_key_native_stack.py') != '68fd6586fc09b9f6c8e9f6ae02958ea0eb0c7341'
            or any(git(ROOT,'rev-parse',c+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_v8_upstream_onebyte_map_key.py') != '2965847f201e8a88eb1beabd391763011a0c22e6' for c in (DEFAULTS_FAILED_1969, DEFAULTS_FAILED_1970, DEFAULTS_PREV_1971))
            or any(git(ROOT,'rev-parse',c+':.circleci/config.yml') != 'bb1c28b129887afa10f71dc09128e7e49c452fc1' for c in (DEFAULTS_FAILED_1970, DEFAULTS_PREV_1971))
            or set(git(ROOT,'diff','--no-renames','--name-status',DEFAULTS_FAILED_1969,DEFAULTS_FAILED_1970).splitlines()) != {'M\tci/experiments/raws-1538-ubo-apk/build.py', 'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/verify_v8_map_key_native_stack.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',DEFAULTS_FAILED_1970,DEFAULTS_PREV_1971).splitlines()) != {'M\tci/experiments/raws-1538-ubo-apk/build.py', 'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/verify_v8_map_key_native_stack.py'}
            or git(ROOT,'rev-list','--parents','-n','1',DEFAULTS_FAILED_1969).split() != [DEFAULTS_FAILED_1969, DEFAULTS_EXACT_1968]
            or git(ROOT,'rev-list','--parents','-n','1',DEFAULTS_EXACT_1968).split() != [DEFAULTS_EXACT_1968, REVIEWED_1967_READY_ROLLBACK_PARENT]
            or git(ROOT,'rev-parse',DEFAULTS_FAILED_1969+'^{tree}') != '294d6d56fc7a73e5b632b3778fe75bbc04c9fde9'
            or git(ROOT,'rev-parse',DEFAULTS_EXACT_1968+'^{tree}') != '8c3b7c088971c230b517ef83e9aaa5d48245b6d4'
            or git(ROOT,'rev-parse',DEFAULTS_FAILED_1969+':ci/experiments/raws-1538-ubo-apk/build.py') != 'a78ec8a5e2dc27374f446336d8ef8b9fa79c095e'
            or git(ROOT,'rev-parse',DEFAULTS_EXACT_1968+':ci/experiments/raws-1538-ubo-apk/build.py') != 'f28311d51715a6cfae8f88a777fc74ecf72eab29'
            or git(ROOT,'rev-parse',DEFAULTS_FAILED_1969+':.circleci/config.yml') != 'bb1c28b129887afa10f71dc09128e7e49c452fc1'
            or git(ROOT,'rev-parse',DEFAULTS_EXACT_1968+':.circleci/config.yml') != 'bb1c28b129887afa10f71dc09128e7e49c452fc1'
            or set(git(ROOT,'diff','--no-renames','--name-status',DEFAULTS_EXACT_1968,DEFAULTS_FAILED_1969).splitlines()) != {'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_v8_upstream_onebyte_map_key.py', 'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/verify_v8_map_key_native_stack.py', 'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',DEFAULTS_PREV_1971,LOW_REVEAL_PARENT).splitlines()) != {'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_android_trees_in_viz_default_disabled.py', 'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_fresh_suspension_default_off.py', 'D\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_v8_upstream_onebyte_map_key.py', 'D\tci/experiments/raws-1538-ubo-apk/next_no_pause/verify_v8_map_key_native_stack.py', 'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',DEFAULTS_EXACT_1968,LOW_REVEAL_PARENT).splitlines()) != {'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_android_trees_in_viz_default_disabled.py', 'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_fresh_suspension_default_off.py', 'M\tci/experiments/raws-1538-ubo-apk/build.py'}
            or any((KIT/'next_no_pause'/x['name']).is_symlink() or not (KIT/'next_no_pause'/x['name']).is_file() or file_sha(KIT/'next_no_pause'/x['name']) != x['sha256'] for x in DEFAULTS_STAGES)
            or any((KIT/'next_no_pause'/n).exists() or (KIT/'next_no_pause'/n).is_symlink() for n in ('stage_v8_upstream_onebyte_map_key.py','verify_v8_map_key_native_stack.py'))
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1967_READY_ROLLBACK_PARENT).split() != [REVIEWED_1967_READY_ROLLBACK_PARENT, REVIEWED_1966_READY_ROLLBACK_PARENT]
            or git(ROOT,'rev-parse',REVIEWED_1967_READY_ROLLBACK_PARENT+'^{tree}') != '9368685e168b5e8584e32f0cd16c70a9f4395c50'
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1966_READY_ROLLBACK_PARENT,REVIEWED_1967_READY_ROLLBACK_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py'}
            or git(ROOT,'rev-parse',REVIEWED_1967_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != '94f4a49d2450de75ca2595986786aa557ec065ea'
            or git(ROOT,'rev-parse',REVIEWED_1967_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_hub_leaves.py') != '2df39b9d47312c1f1f15b9b32bfebb1210599f0e'
            or git(ROOT,'rev-parse',REVIEWED_1967_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py') != '4d65f8b63da2f51763d08fa796720d9ad16418b0'
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1966_READY_ROLLBACK_PARENT).split() != [REVIEWED_1966_READY_ROLLBACK_PARENT, REVIEWED_1963_READY_ROLLBACK_PARENT]
            or git(ROOT,'rev-parse',REVIEWED_1966_READY_ROLLBACK_PARENT+'^{tree}') != 'a466a61878f64153746b7b5e17711d5483efe1be'
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1963_READY_ROLLBACK_PARENT).split() != [REVIEWED_1963_READY_ROLLBACK_PARENT, REVIEWED_1962_READY_ROLLBACK_PARENT]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1962_READY_ROLLBACK_PARENT).split() != [REVIEWED_1962_READY_ROLLBACK_PARENT, REVIEWED_1961_READY_SAFE_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1961_READY_SAFE_SOURCE).split() != [REVIEWED_1961_READY_SAFE_SOURCE, REVIEWED_1960_UBO_FRONTIER_PARENT]
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1967_READY_ROLLBACK_PARENT,DEFAULTS_EXACT_1968).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'D\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_hub_leaves.py',
                'D\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_ready_notification_v4.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1963_READY_ROLLBACK_PARENT,REVIEWED_1966_READY_ROLLBACK_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'M\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py',
                'D\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_warm_precommit_owned_numeric.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1961_READY_SAFE_SOURCE,REVIEWED_1966_READY_ROLLBACK_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_hub_leaves.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1961_READY_SAFE_SOURCE,REVIEWED_1967_READY_ROLLBACK_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_hub_leaves.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1961_READY_SAFE_SOURCE,DEFAULTS_EXACT_1968).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_ready_notification_v4.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1962_READY_ROLLBACK_PARENT,REVIEWED_1963_READY_ROLLBACK_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_warm_precommit_owned_numeric.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1961_READY_SAFE_SOURCE,REVIEWED_1962_READY_ROLLBACK_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_hub_leaves.py'}
            or git(ROOT,'rev-parse',REVIEWED_1966_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != '2d34a6c00b874f35b83f2eb7b3e4b8162c18ee06'
            or git(ROOT,'rev-parse',REVIEWED_1966_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_hub_leaves.py') != '2df39b9d47312c1f1f15b9b32bfebb1210599f0e'
            or git(ROOT,'rev-parse',REVIEWED_1966_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py') != '53d06edc56857c32b9b5718fac5f59417c4de93d'
            or git(ROOT,'rev-parse',REVIEWED_1963_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != '10b3aa3799148005bd55638c84f9b26f54622ed2'
            or git(ROOT,'rev-parse',REVIEWED_1962_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != '7d26101a04cfe6b9595d59bdbb8899204d9a94fb'
            or git(ROOT,'rev-parse',REVIEWED_1961_READY_SAFE_SOURCE+':ci/experiments/raws-1538-ubo-apk/build.py') != '6c85b22a04c810960843dd902cfad82dd4fe2eaa'
            or git(ROOT,'rev-parse',REVIEWED_1963_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_hub_leaves.py') != '2df39b9d47312c1f1f15b9b32bfebb1210599f0e'
            or git(ROOT,'rev-parse',REVIEWED_1963_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_scoped_file_pipeline_diagnostic.py') != '2c223f8eb8ccd02f8794617d853c01770221afa5'
            or git(ROOT,'rev-parse',REVIEWED_1963_READY_ROLLBACK_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_warm_precommit_owned_numeric.py') != 'aeb89dc62b61f5226b19b7f7b51f4378ad8e7466'
            or any((KIT/'next_no_pause'/name).exists() or (KIT/'next_no_pause'/name).is_symlink() for name in ('stage_ubo_critical_hub_leaves.py', 'stage_ubo_scoped_file_pipeline_diagnostic.py', 'stage_warm_precommit_owned_numeric.py'))
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1960_UBO_FRONTIER_PARENT).split() != [REVIEWED_1960_UBO_FRONTIER_PARENT, REVIEWED_SAFE_1959_FRONTIER_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_SAFE_1959_FRONTIER_SOURCE).split() != [REVIEWED_SAFE_1959_FRONTIER_SOURCE, REVIEWED_1958_V8_SINGLE_LOOKUP_PARENT]
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_1960_UBO_FRONTIER_PARENT,REVIEWED_1961_READY_SAFE_SOURCE).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'D\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_v8_short_latin1_map_key.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_two_parent.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_SAFE_1959_FRONTIER_SOURCE,REVIEWED_1961_READY_SAFE_SOURCE).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_ubo_critical_two_parent.py'}
            or set(git(ROOT,'diff','--no-renames','--name-status',REVIEWED_SAFE_1959_FRONTIER_SOURCE,REVIEWED_1960_UBO_FRONTIER_PARENT).splitlines()) != {
                'M\tci/experiments/raws-1538-ubo-apk/build.py',
                'A\tci/experiments/raws-1538-ubo-apk/next_no_pause/stage_v8_short_latin1_map_key.py'}
            or git(ROOT,'rev-parse',REVIEWED_SAFE_1959_FRONTIER_SOURCE+':ci/experiments/raws-1538-ubo-apk/build.py') != '3a090715db038c6ee786661280accc58c6b5fdc2'
            or git(ROOT,'rev-parse',REVIEWED_1960_UBO_FRONTIER_PARENT+':ci/experiments/raws-1538-ubo-apk/build.py') != 'f95b6eaa4fcb7092d20405f8a5d61028959efe57'
            or git(ROOT,'rev-parse',REVIEWED_1960_UBO_FRONTIER_PARENT+':ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_v8_short_latin1_map_key.py') != '622ca032a7824c451765862631fb4e14fb02ae23'
            or (KIT/'next_no_pause'/'stage_v8_short_latin1_map_key.py').exists()
            or (KIT/'next_no_pause'/'stage_v8_short_latin1_map_key.py').is_symlink()
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1958_V8_SINGLE_LOOKUP_PARENT).split() != [REVIEWED_1958_V8_SINGLE_LOOKUP_PARENT, REVIEWED_1957_SAT_FAST_PATH_PARENT]
            or set(git(ROOT,'diff','--name-only',REVIEWED_1958_V8_SINGLE_LOOKUP_PARENT,REVIEWED_SAFE_1959_FRONTIER_SOURCE).splitlines()) != {
                'ci/experiments/raws-1538-ubo-apk/build.py',
                'ci/experiments/raws-1538-ubo-apk/next_no_pause/stage_v8_collection_single_lookup.py'}
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1957_SAT_FAST_PATH_PARENT).split() != [REVIEWED_1957_SAT_FAST_PATH_PARENT, REVIEWED_1956_MANUAL_FRAME_QA_PARENT]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1956_MANUAL_FRAME_QA_PARENT).split() != [REVIEWED_1956_MANUAL_FRAME_QA_PARENT, REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE).split() != [REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE, REVIEWED_1954_RUNTIME_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1954_RUNTIME_SOURCE).split() != [REVIEWED_1954_RUNTIME_SOURCE, REVIEWED_1953_RUNTIME_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1953_RUNTIME_SOURCE).split() != [REVIEWED_1953_RUNTIME_SOURCE, REVIEWED_1952_RUNTIME_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1952_RUNTIME_SOURCE).split() != [REVIEWED_1952_RUNTIME_SOURCE, REVIEWED_1951_QA_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1951_QA_SOURCE).split() != [REVIEWED_1951_QA_SOURCE, REVIEWED_1949_QA_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1949_QA_SOURCE).split() != [REVIEWED_1949_QA_SOURCE, REVIEWED_1947_RUNTIME_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1947_RUNTIME_SOURCE).split() != [REVIEWED_1947_RUNTIME_SOURCE, REVIEWED_1946_RUNTIME_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1946_RUNTIME_SOURCE).split() != [REVIEWED_1946_RUNTIME_SOURCE, REVIEWED_1945_RUNTIME_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1945_RUNTIME_SOURCE).split() != [REVIEWED_1945_RUNTIME_SOURCE, REVIEWED_1944_RUNTIME_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1944_RUNTIME_SOURCE).split() != [REVIEWED_1944_RUNTIME_SOURCE, REVIEWED_LATEST_MAP_PROOF_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_LATEST_MAP_PROOF_SOURCE).split() != [REVIEWED_LATEST_MAP_PROOF_SOURCE, REVIEWED_POPUP_MAP_PROOF_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_POPUP_MAP_PROOF_SOURCE).split() != [REVIEWED_POPUP_MAP_PROOF_SOURCE, REVIEWED_SPEED_MAP_PROOF_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_SPEED_MAP_PROOF_SOURCE).split() != [REVIEWED_SPEED_MAP_PROOF_SOURCE, REVIEWED_1940_RUNTIME_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1940_RUNTIME_SOURCE).split() != [REVIEWED_1940_RUNTIME_SOURCE, REVIEWED_1939_PROOF_ONLY_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1939_PROOF_ONLY_SOURCE).split() != [REVIEWED_1939_PROOF_ONLY_SOURCE, REVIEWED_1938_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1938_SOURCE).split() != [REVIEWED_1938_SOURCE, REVIEWED_QA_ONLY_SUCCESSOR_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_QA_ONLY_SUCCESSOR_SOURCE).split() != [REVIEWED_QA_ONLY_SUCCESSOR_SOURCE, REVIEWED_1936_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1936_SOURCE).split() != [REVIEWED_1936_SOURCE, REVIEWED_1935_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1935_SOURCE).split() != [REVIEWED_1935_SOURCE, REVIEWED_1934_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1934_SOURCE).split() != [REVIEWED_1934_SOURCE, REVIEWED_1933_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1933_SOURCE).split() != [REVIEWED_1933_SOURCE, REVIEWED_1932_SOURCE]
            or git(ROOT,'rev-list','--parents','-n','1',REVIEWED_1932_SOURCE).split() != [REVIEWED_1932_SOURCE, REVIEWED_1931_SOURCE]
            or git(ROOT,'rev-parse',C80_MULTITARGET_PARENT+':.circleci/config.yml') != 'bb1c28b129887afa10f71dc09128e7e49c452fc1'
            or git(ROOT,'rev-parse',REVIEWED_1931_SOURCE+'^') != REVIEWED_1930_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1930_SOURCE+'^') != REVIEWED_1929_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1929_SOURCE+'^') != REVIEWED_1928_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1928_SOURCE+'^') != REVIEWED_1927_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1927_SOURCE+'^') != REVIEWED_1926_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1926_SOURCE+'^') != REVIEWED_1925_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1925_SOURCE+'^') != REVIEWED_1924_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1924_SOURCE+'^') != REVIEWED_1922_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1922_SOURCE+'^') != FAILED_DIAGNOSTIC_SOURCE
            or git(ROOT,'rev-parse',FAILED_DIAGNOSTIC_SOURCE+'^') != REVIEWED_1921_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1921_SOURCE+'^') != REVIEWED_1920_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1920_SOURCE+'^') != REVIEWED_1919_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1919_SOURCE+'^') != REVIEWED_1916_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1916_SOURCE+'^') != REVIEWED_1914_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1914_SOURCE+'^') != REVIEWED_1913_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1913_SOURCE+'^') != REVIEWED_1912_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1912_SOURCE+'^') != REVIEWED_1910_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1910_SOURCE+'^') != REVIEWED_1909_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1909_SOURCE+'^') != REVIEWED_1908_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1908_SOURCE+'^') != REVIEWED_1907_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1907_SOURCE+'^') != REVIEWED_1906_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1906_SOURCE+'^') != REVIEWED_1905_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1905_SOURCE+'^') != REVIEWED_1904_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1904_SOURCE+'^') != REVIEWED_1903_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1903_SOURCE+'^') != REVIEWED_1902_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1902_SOURCE+'^') != REVIEWED_1901_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1901_SOURCE+'^') != REVIEWED_1898_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1898_SOURCE+'^') != REVIEWED_1897_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1897_SOURCE+'^') != REVIEWED_1896_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1896_SOURCE+'^') != REVIEWED_1893_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1893_SOURCE+'^') != REVIEWED_1858_SOURCE
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'^') != PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~2') != REVIEWED_1816_PREVIOUS
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~3') != REVIEWED_1800_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~4') != REVIEWED_1799_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~5') != REVIEWED_1798_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~6') != REVIEWED_1797_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~7') != REVIEWED_1794_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~8') != REVIEWED_1793_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~9') != REVIEWED_1792_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~10') != REVIEWED_1791_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~11') != REVIEWED_1788_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~12') != REVIEWED_1787_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~13') != REVIEWED_1786_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~14') != REVIEWED_1785_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~15') != REVIEWED_1784_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~16') != REVIEWED_1783_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~17') != REVIEWED_1782_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~18') != REVIEWED_1781_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~19') != REVIEWED_1780_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~20') != REVIEWED_1779_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~21') != REVIEWED_1778_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~22') != REVIEWED_1777_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~23') != REVIEWED_1776_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~24') != REVIEWED_PREVIOUS_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~25') != REVIEWED_1774_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~26') != REVIEWED_1771_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~27') != REVIEWED_1770_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~28') != REVIEWED_1769_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~29') != REVIEWED_1768_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~30') != REVIEWED_1767_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~31') != REVIEWED_1766_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~32') != REVIEWED_1765_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~33') != REVIEWED_1764_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~34') != REVIEWED_1763_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~35') != REVIEWED_1762_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~36') != REVIEWED_1761_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~37') != REVIEWED_STARTUP_TRACE_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~38') != REVIEWED_GOOGLE_RENDERER_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~39') != REVIEWED_DARK_TEXT_FIX_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~40') != REVIEWED_BLINK_UTF8_FIX_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~41') != REVIEWED_APPEARANCE_RETRY_PARENT
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~42') != REVIEWED_COMBINED_RETRY
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~43') != REVIEWED_SIGNED_1752
            or git(ROOT,'rev-parse',REVIEWED_1858_SOURCE+'~214') != BASE):
        raise ValueError('Expected exact #1959 safe source with rejected #1960 experiment removed and only reviewed frontier')
    if fingerprint() != ro.FINGERPRINT or ro.full.fresh():
        raise ValueError('Unexpected baseline fingerprint or fresh seed')
    if ro.active_feature().identity != RECIPE:
        raise ValueError('Corrected #1538 recipe required')
    if file_sha(KIT/'pinned-ubo.patch') != PATCH:
        raise ValueError('Wrong reviewed package-admission patch')
    if file_sha(KIT/'next-ui-pins.json') != UI_MANIFEST:
        raise ValueError('Wrong reviewed extension and blur patch manifest')
    ro.full.D.gate()


def completed_identity(checkout, args):
    return dict(schema=1, checkout=checkout, base=BASE,
                target='chrome_public_apk', output=OUTPUT.parent.name,
                args_sha256=hashlib.sha256(args).hexdigest())


def verify_completed_seed():
    producer = os.environ.get('RAWS_UBO_COMPLETED_SEED','')
    if (producer != COMPLETED_PRODUCER
            or producer == os.environ['CIRCLE_SHA1']
            or subprocess.run(['git','-C',str(ROOT),'merge-base','--is-ancestor',
                               producer,os.environ['CIRCLE_SHA1']],check=False).returncode):
        raise ValueError('Completed seed must be an exact ancestor commit')
    return producer



def preflight_completed_seed():
    """Fail before fetching the larger baseline, without replacing the restore checks."""
    producer = verify_completed_seed()
    identity = dict(schema=1, checkout=producer, base=BASE,
                    target='chrome_public_apk', output=OUTPUT.parent.name,
                    args_sha256=COMPLETED_PRODUCER_ARGS_SHA256)
    proof = slice_state.receipt_at(COMPLETED,identity)
    archive = COMPLETED/'output.tar.zst'
    if (proof['status'] != 'compiled_apk'
            or proof.get('bytes') != COMPLETED_PRODUCER_ARCHIVE_BYTES
            or proof.get('sha256') != COMPLETED_PRODUCER_ARCHIVE_SHA256
            or archive.is_symlink() or not archive.is_file()
            or archive.stat().st_size != COMPLETED_PRODUCER_ARCHIVE_BYTES):
        raise ValueError('Exact completed compile seed is unavailable or has changed')
    print(f'RAWS_COMPLETED_SEED_PRESENT={producer}',flush=True)

def valid_sat_late_scope_proof(proof, *, native=False):
    if not isinstance(proof, dict) or (proof.get('stage_sha256') != SAT_LATE_SCOPE_STAGE_SHA256
            or proof.get('function_pre_sha256') != SAT_NEGATIVE_HEAD_GUARD_FUNCTION_POST_SHA256
            or proof.get('function_post_sha256') != SAT_LATE_SCOPE_FUNCTION_POST_SHA256
            or proof.get('function_other_sha256') != SAT_LATE_SCOPE_OTHER_FUNCTION_SHA256
            or proof.get('inverse_exact') is not True or proof.get('runtime_verified') is not False):
        return False
    ishex = lambda x: isinstance(x, str) and re.fullmatch(r'[0-9a-f]{64}', x) is not None
    if not all(ishex(proof.get(k)) for k in ('document_pre_sha256','document_post_sha256','header_sha256')) or proof['document_pre_sha256'] == proof['document_post_sha256']:
        return False
    n = proof.get('native_source_object')
    if not native:
        return n is None
    return (isinstance(n, dict) and n.get('compile_target') == SAT_LATE_SCOPE_COMPILE_TARGET
            and n.get('source_edge_verified') is True
            and isinstance(n.get('object_bytes'), int) and n['object_bytes'] >= 16
            and isinstance(n.get('ninja_graph'), str)
            and re.fullmatch(r'obj/third_party/blink/renderer/core/[A-Za-z0-9_.-]+[.]ninja', n['ninja_graph']) is not None
            and all(ishex(n.get(k)) for k in ('ninja_graph_sha256','ninja_edge_sha256','object_sha256')))


def c81_facet_inputs():
    import runpy
    stage=KIT/'next_no_pause'/C81_FACET_STAGE
    if stage.is_symlink() or not stage.is_file() or file_sha(stage)!=C81_FACET_STAGE_SHA256:
        raise ValueError('Exact C81 facet stage input drift')
    m=runpy.run_path(str(stage))
    if str(m['TARGET'].as_posix())!=C81_FACET_SOURCE or m['PRE']!=C81_FACET_PRE or m['POST']!=C81_FACET_POST:
        raise ValueError('Exact C81 facet stage/source pins drift')
    return stage,m


def deamp_partial_selfclose_inputs():
    import runpy
    stage=KIT/'next_no_pause'/DEAMP_PARTIAL_SELFCLOSE_STAGE
    if stage.is_symlink() or not stage.is_file() or file_sha(stage)!=DEAMP_PARTIAL_SELFCLOSE_STAGE_SHA256:
        raise ValueError('Exact De-AMP partial self-close stage input drift')
    m=runpy.run_path(str(stage))
    if (m['TARGET'].as_posix()!=DEAMP_PARTIAL_SELFCLOSE_SOURCE or
            m['PRE']!=DEAMP_PARTIAL_SELFCLOSE_PRE or m['POST']!=DEAMP_PARTIAL_SELFCLOSE_POST or
            DEAMP_BADGE_NATIVE_SOURCE_PINS[DEAMP_PARTIAL_SELFCLOSE_SOURCE]!=DEAMP_PARTIAL_SELFCLOSE_PRE):
        raise ValueError('Exact De-AMP partial self-close stage/source pins drift')
    return stage,m


def deamp_partial_selfclose_inverse(raw):
    _,m=deamp_partial_selfclose_inputs()
    prior=m['undo'](raw)
    if (hashlib.sha256(raw).hexdigest()!=DEAMP_PARTIAL_SELFCLOSE_POST or
            hashlib.sha256(prior).hexdigest()!=DEAMP_PARTIAL_SELFCLOSE_PRE or m['rewrite'](prior)!=raw):
        raise ValueError('Exact De-AMP partial self-close source inverse mismatch')
    return prior


def deamp_apply_partial_selfclose(src):
    stage,m=deamp_partial_selfclose_inputs()
    target=safe_path(src,DEAMP_PARTIAL_SELFCLOSE_SOURCE)
    prior=target.read_bytes()
    if hashlib.sha256(prior).hexdigest()!=DEAMP_PARTIAL_SELFCLOSE_PRE:
        raise ValueError('Wrong exact C81 AMP parser source')
    subprocess.run([sys.executable,'-B',str(stage),str(src),'--check'],check=True)
    if target.read_bytes()!=prior:
        raise ValueError('Read-only De-AMP partial self-close check wrote source')
    subprocess.run([sys.executable,'-B',str(stage),str(src)],check=True)
    if deamp_partial_selfclose_inverse(target.read_bytes())!=prior:
        raise ValueError('Exact staged De-AMP partial self-close source mismatch')
    print('SANDIUM_DEAMP_PARTIAL_SELFCLOSE_STAGED',flush=True)


def deamp_partial_selfclose_receipt(facet_native):
    # The exact C81 handler directly includes and calls ScanHead in this
    # header; its normal compiled target and source edge are checked by
    # c81_facet_native_proof. This is not device-runtime evidence.
    native=facet_native['native_source_object']
    return {'stage_sha256':DEAMP_PARTIAL_SELFCLOSE_STAGE_SHA256,
        'source':DEAMP_PARTIAL_SELFCLOSE_SOURCE,'pre_sha256':DEAMP_PARTIAL_SELFCLOSE_PRE,
        'post_sha256':DEAMP_PARTIAL_SELFCLOSE_POST,'source_inverse_exact':True,
        'scope':DEAMP_PARTIAL_SELFCLOSE_SCOPE,
        'owning_source':C81_FACET_SOURCE,'owning_source_sha256':C81_FACET_POST,
        'owning_compile_target':C81_FACET_OBJECT,'owning_object_sha256':native['object_sha256'],
        'owning_ninja_edge_sha256':native['ninja_edge_sha256'],'runtime_verified':False}


def deamp_partial_selfclose_final_proof(src,facet_native):
    stage,_=deamp_partial_selfclose_inputs()
    target=safe_path(src,DEAMP_PARTIAL_SELFCLOSE_SOURCE)
    raw=target.read_bytes()
    deamp_partial_selfclose_inverse(raw)
    subprocess.run([sys.executable,'-B',str(stage),str(src),'--verify'],check=True)
    if target.read_bytes()!=raw:
        raise ValueError('Read-only final De-AMP partial self-close verification wrote source')
    handler=safe_path(src,C81_FACET_SOURCE).read_bytes()
    if (hashlib.sha256(handler).hexdigest()!=C81_FACET_POST or
            handler.count(b'#include "chrome/browser/sandium_deamp/amp_head.h"')!=1 or
            handler.count(b'ScanHead(')!=2):
        raise ValueError('Exact De-AMP partial self-close owning handler drift')
    return deamp_partial_selfclose_receipt(facet_native)


def c81_badge_native_source_hash(src,name,facet_applied):
    raw=safe_path(src,name).read_bytes()
    if facet_applied and name==C81_FACET_SOURCE:
        _,m=c81_facet_inputs()
        prior=m['undo'](raw)
        if hashlib.sha256(raw).hexdigest()!=C81_FACET_POST or hashlib.sha256(prior).hexdigest()!=C81_FACET_PRE or m['rewrite'](prior)!=raw:
            raise ValueError('Exact C78 badge source could not be reconstructed from facet handler')
        raw=prior
    if facet_applied and name==DEAMP_PARTIAL_SELFCLOSE_SOURCE:
        raw=deamp_partial_selfclose_inverse(raw)
    return hashlib.sha256(raw).hexdigest()


def ubo_beta_stage_path():
    path=KIT/'next_no_pause'/UBO_BETA_STAGE
    if path.is_symlink() or not path.is_file() or file_sha(path)!=UBO_BETA_STAGE_SHA:
        raise ValueError('Exact uBO beta stage integrity drift')
    return path


def ubo_beta_run(src,stable,beta,action):
    p=ubo_beta_stage_path()
    out=json.loads(subprocess.check_output([
        sys.executable,'-B',str(p),'--kit',str(KIT),'--stable-crx',str(stable),
        '--beta-crx',str(beta),'--src',str(src),'--action',action],text=True,timeout=180))
    if (out.get('experimental_signed_beta_only') is not True or out.get('runtime_verified') is not False
            or out.get('publisher_version')!=UBO_BETA_VERSION or out.get('version_name')!=UBO_BETA_TAG
            or out.get('crx_sha256')!=UBO_BETA_CRX or out.get('source_commit')!=UBO_BETA_SOURCE
            or out.get('manifest_sha256')!=UBO_BETA_MANIFEST or out.get('graph_sha256')!=UBO_BETA_GRAPH
            or out.get('graph_bytes')!=UBO_BETA_GRAPH_BYTES or out.get('frontier_bytes')!=UBO_BETA_FRONTIER_BYTES
            or out.get('previous_package_preserved_until_explicit_approved_update') is not True
            or out.get('development_update_channel_present') is not True):
        raise ValueError('Invalid exact uBO beta source receipt')
    sources=out.get('native_sources',{})
    expected={
        'extensions/browser/raws_pinned_ubo.h':'b3a286d2e47716a0420daeafa051f37b3eb33f42533734552b49cf226ddba5cc',
        'chrome/browser/resources/extensions/manager.ts':'75564e7cd8f6ef949783e43622e8c2d234bbbf9b86ce637bdebd2a6f5d604221',
        'chrome/browser/resources/extensions/item_list.ts':'dfadde5a18bf3dddd1255f21dd0c2b65fa1723ce041cbbc99adcd0ac6388eaae',
        'chrome/browser/ui/android/extensions/extension_util_bridge.cc':'7532f48b7557a6b8b9ec04a39046c09d8938d1f4d3a4f4d45e54f30101b2bf27'}
    exact_post={'chrome/browser/resources/extensions/item_list.ts': 'c50065b939abb69ea121e9720245c42fb5d1f8ad023ceebaf659097ccf19f291', 'chrome/browser/resources/extensions/manager.ts': 'f42e7956655c79bfcef3ea001111e9ff6f9b3e3629de890ec6bb04506c6ecaca', 'chrome/browser/ui/android/extensions/extension_util_bridge.cc': '0a99d0a1e67255357933f2eb6d22291d2c3ef415936b0b63a610b04ca97107ee', 'extensions/browser/raws_pinned_ubo.h': 'c6dc4c59971c7bdd42204cd1f39a277add7d52070787c51731e297727e42cc2a'}
    if set(sources)!=set(expected) or any(
        set(v)!={'pre','post'} or v['pre']!=expected[k] or v['post']!=exact_post[k]
        or v['post']==v['pre'] for k,v in sources.items()):
        raise ValueError('Wrong exact uBO beta source transformation')
    return out


def ubo_beta_identity_proof(src,out,apk,stable,beta,source_receipt):
    final=ubo_beta_run(src,stable,beta,'verify')
    if final!=source_receipt:
        raise ValueError('uBO beta source deterministic inverse receipt changed')
    p=ubo_beta_stage_path()
    subprocess.run([sys.executable,'-B',str(p),'--kit',str(KIT),'--stable-crx',str(stable),
        '--beta-crx',str(beta),'--verify-apk',str(apk)],check=True,timeout=180)
    # Exact production native owner from Android extension group. Retain the
    # existing explicit developer_private_functions.o and TypeScript lint targets.
    source='chrome/browser/ui/android/extensions/extension_util_bridge.cc'
    owner_root=out/'obj/chrome/browser/ui/android/extensions'
    owners=list(owner_root.rglob('extension_util_bridge.o'))
    if len(owners)!=1 or owners[0].is_symlink():
        raise ValueError('Missing unique production uBO Welcome bridge object')
    obj=owners[0]
    target=obj.relative_to(out).as_posix()
    data=obj.read_bytes()
    if len(data)<16 or not data.startswith((b'\x7fELF',b'BC\xc0\xde',b'\xde\xc0\x17\x0b')):
        raise ValueError('Invalid production bridge object format')
    hits=[]
    path=obj.parent
    expected=safe_path(src,source).resolve()
    while path!=out and path.resolve().is_relative_to(out.resolve()):
        for graph in sorted(path.glob('*.ninja')):
            if graph.is_symlink() or graph.stat().st_size>32*1024*1024:
                raise ValueError('Unexpected uBO beta bridge Ninja graph')
            raw=graph.read_bytes()
            for line in re.sub(rb'\$\r?\n[ \t]*',b'',raw).splitlines():
                if not line.startswith(b'build '+target.encode('ascii')+b':'):continue
                parts=line.split()
                if len(parts)<4 or not re.fullmatch(rb'[A-Za-z_0-9]*cxx[A-Za-z_0-9]*',parts[2]) or (out/parts[3].decode('utf-8')).resolve()!=expected:
                    raise ValueError('Wrong uBO beta bridge native compile edge')
                hits.append((graph,hashlib.sha256(raw).hexdigest(),hashlib.sha256(line).hexdigest()))
        if path==out/'obj':break
        path=path.parent
    if len(hits)!=1:raise ValueError('uBO beta exact bridge compile edge not unique')
    graph,graph_sha,edge_sha=hits[0]
    final.update(stage_sha256=UBO_BETA_STAGE_SHA,apk_publisher_signature_verified=True,
        production_compile_verified=True,linked_markers=list(UBO_BETA_NATIVE_MARKERS),
        bridge_native_object={'target':target,'source':source,'source_sha256':file_sha(expected),
            'object_sha256':hashlib.sha256(data).hexdigest(),'object_bytes':len(data),
            'ninja_graph':graph.relative_to(out).as_posix(),'ninja_graph_sha256':graph_sha,'ninja_edge_sha256':edge_sha})
    return final


def firefox_ua_stage_path():
    stage=KIT/'next_no_pause'/FIREFOX_UA_STAGE
    if stage.is_symlink() or not stage.is_file() or file_sha(stage)!=FIREFOX_UA_STAGE_SHA:
        raise ValueError('Exact Firefox UA stage input drift')
    return stage


def firefox_ua_hashes(src,pins):
    result={}
    for name,digest in pins.items():
        path=safe_path(src,name)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('Unexpected Firefox UA source kind: '+name)
        actual=file_sha(path) if path.is_file() else None
        if actual!=digest:
            raise ValueError('Exact Firefox UA source drift: '+name+' '+str(actual)+' expected '+str(digest))
        result[name]=actual
    return result


def firefox_ua_apply(src):
    stage=firefox_ua_stage_path()
    firefox_ua_hashes(src,FIREFOX_UA_PRE)
    if FIREFOX_UA_DYNAMIC_POST:
        checked=json.loads(subprocess.check_output([sys.executable,'-B',str(stage),str(src),'--check'],text=True))
        if set(checked)!=set(FIREFOX_UA_PRE) or any(
                set(v)!={'pre_sha256','post_sha256'} or v['pre_sha256']!=FIREFOX_UA_PRE[k]
                or not re.fullmatch(r'[a-f0-9]{64}',v['post_sha256'])
                or (k in FIREFOX_UA_POST and v['post_sha256']!=FIREFOX_UA_POST[k])
                for k,v in checked.items()):
            raise ValueError('Exact pinned Firefox UA stage predicted postimage mismatch')
        FIREFOX_UA_POST.update({k:v['post_sha256'] for k,v in checked.items()})
    else:
        subprocess.run([sys.executable,'-B',str(stage),str(src),'--check'],check=True)
    firefox_ua_hashes(src,FIREFOX_UA_PRE)
    subprocess.run([sys.executable,'-B',str(stage),str(src)],check=True)
    firefox_ua_hashes(src,FIREFOX_UA_POST)
    print('SANDIUM_FIREFOX_UA_REVIEWED_SOURCE_STAGED='+FIREFOX_UA_SCOPE,flush=True)


def firefox_ua_prior_bytes(src,name,expected):
    # The old receipt can refer to an unmodified ancestor during cache checks.
    # For the new signed source, exact post pin/inverse/reapply is mandatory.
    target=safe_path(src,name)
    raw=target.read_bytes()
    if hashlib.sha256(raw).hexdigest()==expected:
        return raw
    if name not in FIREFOX_UA_POST or FIREFOX_UA_PRE.get(name)!=expected or hashlib.sha256(raw).hexdigest()!=FIREFOX_UA_POST[name]:
        raise ValueError('Firefox UA cannot reconstruct historic preimage '+name)
    import runpy
    m=runpy.run_path(str(firefox_ua_stage_path()))
    if FIREFOX_UA_INVERSE_MODE=='path_raw':
        prior=m['undo'](name,raw); again=m['rewrite'](name,prior)
    elif FIREFOX_UA_INVERSE_MODE=='raw':
        prior=m['undo'](raw); again=m['rewrite'](prior)
    else:
        raise ValueError('Unreviewed source inverse API')
    if hashlib.sha256(prior).hexdigest()!=expected or again!=raw:
        raise ValueError('Firefox UA exact inverse/reapply failed: '+name)
    return prior


def firefox_ua_prior_hash(src,name,expected):
    return hashlib.sha256(firefox_ua_prior_bytes(src,name,expected)).hexdigest()


def firefox_ua_final_proof(src,out,apk):
    stage=firefox_ua_stage_path()
    firefox_ua_hashes(src,FIREFOX_UA_POST)
    if FIREFOX_UA_DYNAMIC_POST:
        verified=json.loads(subprocess.check_output([sys.executable,'-B',str(stage),str(src),'--verify'],text=True))
        if verified!={k:{'pre_sha256':FIREFOX_UA_PRE[k],'post_sha256':FIREFOX_UA_POST[k]} for k in FIREFOX_UA_PRE}:
            raise ValueError('Final Firefox UA deterministic inverse receipt mismatch')
    else:
        subprocess.run([sys.executable,'-B',str(stage),str(src),'--verify'],check=True)
    firefox_ua_hashes(src,FIREFOX_UA_POST)
    firefox_ua_hashes(src,FIREFOX_UA_OWNER_SOURCE_PINS)
    sh=lambda data:hashlib.sha256(data).hexdigest()
    records={}
    for target,name in FIREFOX_UA_OWNERS.items():
        obj=safe_path(out,target)
        data=obj.read_bytes()
        if len(data)<16 or not data.startswith((b'\x7fELF',b'BC\xc0\xde',b'\xde\xc0\x17\x0b')):
            raise ValueError('Firefox UA production object format absent: '+target)
        # Objects may be placed in a subdirectory of the owning Ninja file.
        # Search object parent and ancestor graph files only; verify exact edge.
        graph_dirs=[]
        p=obj.parent
        while p!=out and p.resolve().is_relative_to(out.resolve()):
            graph_dirs.append(p)
            if p==out/'obj': break
            p=p.parent
        hits=[]
        expected=safe_path(src,name).resolve()
        for gd in graph_dirs:
            for graph in sorted(gd.glob('*.ninja')):
                if graph.is_symlink() or graph.stat().st_size>32*1024*1024:
                    raise ValueError('Unexpected Firefox UA Ninja graph')
                raw=graph.read_bytes()
                for line in re.sub(rb'\$\r?\n[ \t]*',b'',raw).splitlines():
                    if not line.startswith(b'build '+target.encode('ascii')+b':'): continue
                    parts=line.split()
                    if len(parts)<4 or not re.fullmatch(rb'[A-Za-z_0-9]*cxx[A-Za-z_0-9]*',parts[2]) or (out/parts[3].decode('utf-8')).resolve()!=expected:
                        raise ValueError('Wrong Firefox UA source/native edge: '+target)
                    hits.append((graph,sh(raw),sh(line)))
        if len(hits)!=1: raise ValueError('Firefox UA exact compile edge not unique: '+target)
        graph,graph_sha,edge_sha=hits[0]
        records[target]={'source':name,'source_sha256':file_sha(expected),'object_sha256':sh(data),'object_bytes':len(data),'ninja_graph':graph.relative_to(out).as_posix(),'ninja_graph_sha256':graph_sha,'ninja_edge_sha256':edge_sha}
    import zipfile
    markers={s.encode('ascii') for s in FIREFOX_UA_MARKERS}
    if not markers: raise ValueError('Missing reviewed UA marker list')
    overlap=max(map(len,markers))-1;tail=b'';missing=set(markers)
    with zipfile.ZipFile(apk) as z,z.open('lib/arm64-v8a/libchrome.so') as stream:
        while chunk:=stream.read(1024*1024):
            buf=tail+chunk;missing={x for x in missing if x not in buf};tail=buf[-overlap:] if overlap else b''
    if missing: raise ValueError('Firefox UA exact linked markers absent: '+repr(sorted(missing)))
    print('SANDIUM_FIREFOX_UA_PRODUCTION_NATIVE_PROOF='+FIREFOX_UA_SCOPE,flush=True)
    return {'stage_sha256':FIREFOX_UA_STAGE_SHA,'scope':FIREFOX_UA_SCOPE,'global_experimental':FIREFOX_UA_EXPERIMENTAL_GLOBAL,'pre_sha256':FIREFOX_UA_PRE,'post_sha256':FIREFOX_UA_POST,'native_owners':records,'linked_markers':list(FIREFOX_UA_MARKERS),'production_compile_verified':True,'runtime_verified':False}


def crx_picker_stage_path():
    stage=KIT/'next_no_pause'/CRX_PICKER_STAGE
    if stage.is_symlink() or not stage.is_file() or file_sha(stage)!=CRX_PICKER_STAGE_SHA:
        raise ValueError('Exact CRX picker input drift')
    return stage


def crx_picker_apply(src):
    stage=crx_picker_stage_path()
    expected={k:{'pre_sha256':CRX_PICKER_PRE[k],'post_sha256':CRX_PICKER_POST[k]} for k in CRX_PICKER_PRE}
    checked=json.loads(subprocess.check_output([sys.executable,'-B',str(stage),str(src),'--check'],text=True))
    if checked!=expected:
        raise ValueError('CRX picker source preflight mismatch')
    subprocess.run([sys.executable,'-B',str(stage),str(src)],check=True)
    verified=json.loads(subprocess.check_output([sys.executable,'-B',str(stage),str(src),'--verify'],text=True))
    if verified!=expected:
        raise ValueError('CRX picker source apply mismatch')
    print('SANDIUM_CRX_PICKER_REVIEWED_SOURCE_STAGED',flush=True)


def crx_picker_final_proof(src,out,apk):
    stage=crx_picker_stage_path()
    expected={k:{'pre_sha256':CRX_PICKER_PRE[k],'post_sha256':CRX_PICKER_POST[k]} for k in CRX_PICKER_PRE}
    verified=json.loads(subprocess.check_output([sys.executable,'-B',str(stage),str(src),'--verify'],text=True))
    if verified!=expected:
        raise ValueError('Final exact CRX picker source mismatch')
    target=CRX_PICKER_NATIVE_OBJECT
    obj=safe_path(out,target)
    data=obj.read_bytes()
    if len(data)<16 or not data.startswith((b'\x7fELF',b'BC\xc0\xde',b'\xde\xc0\x17\x0b')):
        raise ValueError('CRX picker native object format absent')
    hits=[]
    source=safe_path(src,CRX_PICKER_NATIVE_SOURCE).resolve()
    for graphdir in (obj.parent,obj.parent.parent):
        for graph in sorted(graphdir.glob('*.ninja')):
            if graph.is_symlink() or graph.stat().st_size>32*1024*1024:
                raise ValueError('Unexpected CRX picker Ninja graph')
            raw=graph.read_bytes()
            for line in re.sub(rb'\$\r?\n[ \t]*',b'',raw).splitlines():
                if not line.startswith(b'build '+target.encode('ascii')+b':'): continue
                parts=line.split()
                if len(parts)<4 or not re.fullmatch(rb'[A-Za-z_0-9]*cxx[A-Za-z_0-9]*',parts[2]) or (out/parts[3].decode('utf-8')).resolve()!=source:
                    raise ValueError('Wrong CRX picker source/native edge')
                hits.append((graph,hashlib.sha256(raw).hexdigest(),hashlib.sha256(line).hexdigest()))
    if len(hits)!=1:
        raise ValueError('CRX picker exact compile edge not unique')
    graph,graph_sha,edge_sha=hits[0]
    import zipfile
    markers={x.encode('ascii') for x in CRX_PICKER_NATIVE_MARKERS}
    missing=set(markers);overlap=max(map(len,markers))-1;tail=b''
    with zipfile.ZipFile(apk) as z,z.open('lib/arm64-v8a/libchrome.so') as stream:
        while chunk:=stream.read(1024*1024):
            buf=tail+chunk;missing={x for x in missing if x not in buf};tail=buf[-overlap:]
    if missing:raise ValueError('CRX picker native markers absent: '+repr(sorted(missing)))
    # The exact generated WebUI resources must contain both user-visible
    # status markers. They may be in separate compiled modules or one bundle.
    webui_root=safe_path(out,'gen/chrome/browser/resources/extensions')
    webui_markers={x.encode('ascii') for x in CRX_PICKER_WEBUI_MARKERS}
    webui_seen=set();webui_records={}
    if webui_root.is_dir():
        for path in sorted(webui_root.rglob('*.js')):
            if path.is_symlink() or path.stat().st_size>32*1024*1024:
                continue
            raw=path.read_bytes()
            found={marker for marker in webui_markers if marker in raw}
            if found:
                webui_seen.update(found)
                webui_records[path.relative_to(out).as_posix()]=hashlib.sha256(raw).hexdigest()
    if webui_seen!=webui_markers:
        raise ValueError('CRX picker generated WebUI markers absent: '+repr(sorted(webui_markers-webui_seen)))
    print('SANDIUM_CRX_PICKER_SOURCE_NATIVE_WEBUI_PRODUCTION_COMPILE_VERIFIED',flush=True)
    return {'stage_sha256':CRX_PICKER_STAGE_SHA,'pre_sha256':CRX_PICKER_PRE,'post_sha256':CRX_PICKER_POST,
        'native_source':CRX_PICKER_NATIVE_SOURCE,'native_object':target,'object_sha256':hashlib.sha256(data).hexdigest(),
        'object_bytes':len(data),'ninja_graph':graph.relative_to(out).as_posix(),'ninja_graph_sha256':graph_sha,
        'ninja_edge_sha256':edge_sha,'linked_native_markers':list(CRX_PICKER_NATIVE_MARKERS),
        'generated_webui_markers':list(CRX_PICKER_WEBUI_MARKERS),'generated_webui_sha256':webui_records,
        'production_compile_verified':True,'runtime_verified':False}


def successor_stage_paths():
    paths={name:KIT/'next_no_pause'/name for name in (SLOW_QUIC_STAGE,COOKIE_NOTICES_STAGE)}
    for name,digest in ((SLOW_QUIC_STAGE,SLOW_QUIC_STAGE_SHA),(COOKIE_NOTICES_STAGE,COOKIE_NOTICES_STAGE_SHA)):
        p=paths[name]
        if p.is_symlink() or not p.is_file() or file_sha(p)!=digest:
            raise ValueError('Exact successor source stage drift: '+name)
    return paths

def successor_cookie_run(src,beta,mode):
    if beta.is_symlink() or not beta.is_file() or file_sha(beta)!=UBO_BETA_CRX:
        raise ValueError('Wrong exact signed beta for fresh-install cookie stage')
    path=successor_stage_paths()[COOKIE_NOTICES_STAGE]
    source=safe_path(src,COOKIE_NOTICES_TARGET)
    old=file_sha(source)
    args=[sys.executable,'-B',str(path),str(src),'--crx',str(beta)]
    if mode not in ('check','apply','verify'):
        raise ValueError('Invalid cookie stage mode')
    if mode!='apply':
        args.append('--'+mode)
    out=subprocess.check_output(args,text=True,timeout=120).strip()
    prefix=('SANDIUM_COOKIE_NOTICES_DEFAULT_VERIFIED=' if mode=='verify' else 'SANDIUM_COOKIE_NOTICES_DEFAULT_POST_SHA256=')
    if not re.fullmatch(re.escape(prefix)+r'[0-9a-f]{64}',out):
        raise ValueError('Missing exact cookie source proof output')
    post=out[len(prefix):]
    if post==COOKIE_NOTICES_PRE or file_sha(beta)!=UBO_BETA_CRX:
        raise ValueError('Cookie postimage or publisher package drift')
    actual=file_sha(source)
    if ((mode=='check' and (old!=COOKIE_NOTICES_PRE or actual!=old))
            or (mode=='apply' and (old!=COOKIE_NOTICES_PRE or actual!=post))
            or (mode=='verify' and (actual!=old or actual!=post))):
        raise ValueError('Exact cookie source mode/postimage mismatch')
    return post

def successor_he3_run(src,mode):
    path=successor_stage_paths()[SLOW_QUIC_STAGE]
    if mode not in ('check','apply','verify'):
        raise ValueError('Invalid slow QUIC stage mode')
    before={SLOW_QUIC_TARGET:file_sha(safe_path(src,SLOW_QUIC_TARGET)),SLOW_QUIC_TEST_TARGET:file_sha(safe_path(src,SLOW_QUIC_TEST_TARGET))}
    pre={SLOW_QUIC_TARGET:SLOW_QUIC_PRE,SLOW_QUIC_TEST_TARGET:SLOW_QUIC_TEST_PRE}
    post={SLOW_QUIC_TARGET:SLOW_QUIC_POST,SLOW_QUIC_TEST_TARGET:SLOW_QUIC_TEST_POST}
    if before!=(post if mode=='verify' else pre):
        raise ValueError('Exact slow QUIC production/test source preimage drift')
    subprocess.run([sys.executable,'-B',str(path),str(src),'--with-tests','--'+mode],check=True,timeout=120)
    if any(file_sha(safe_path(src,n))!=h for n,h in (pre if mode=='check' else post).items()):
        raise ValueError('Exact slow QUIC stage mode/postimage mismatch')

def successor_source_record(cookie_post):
    if not re.fullmatch(r'[0-9a-f]{64}',cookie_post) or cookie_post==COOKIE_NOTICES_PRE:
        raise ValueError('Invalid exact cookie source postimage')
    return {'slow_quic_stage_sha256':SLOW_QUIC_STAGE_SHA,
        'cookie_stage_sha256':COOKIE_NOTICES_STAGE_SHA,
        'production_pre_sha256':{SLOW_QUIC_TARGET:SLOW_QUIC_PRE,COOKIE_NOTICES_TARGET:COOKIE_NOTICES_PRE},
        'production_post_sha256':{SLOW_QUIC_TARGET:SLOW_QUIC_POST,COOKIE_NOTICES_TARGET:cookie_post},
        'native_test_source_pre_sha256':SLOW_QUIC_TEST_PRE,
        'native_test_source_post_sha256':SLOW_QUIC_TEST_POST,
        'native_tests_run':False, 'publisher_crx_sha256':UBO_BETA_CRX,
        'cookie_scope':'fresh_install_pinned_empty_store_only',
        'transport_scope':'actual_slow_quic_first_job_existing_tcp_grace_only'}

def successor_apply(src,beta):
    predicted=successor_cookie_run(src,beta,'check')
    successor_he3_run(src,'check')
    if successor_cookie_run(src,beta,'apply')!=predicted or successor_cookie_run(src,beta,'verify')!=predicted:
        raise ValueError('Cookie source predicted postimage/inverse mismatch')
    successor_he3_run(src,'apply')
    successor_he3_run(src,'verify')
    return successor_source_record(predicted)

def successor_verify_source(src,beta,record):
    successor_he3_run(src,'verify')
    cookie_post=successor_cookie_run(src,beta,'verify')
    if successor_source_record(cookie_post)!=record:
        raise ValueError('Final successor exact source receipt drift')
    return cookie_post


def successor_graph_edge(src,out,source,target,graph_rel):
    expected=safe_path(src,source).resolve()
    gd=(out/graph_rel).parent
    if gd.is_symlink() or not gd.is_dir() or not gd.resolve().is_relative_to(out.resolve()):
        raise ValueError('Wrong successor graph directory: '+source)
    paths=sorted(gd.glob('*.ninja'))
    if not paths or len(paths)>256:
        raise ValueError('Wrong successor graph file count: '+source)
    hits=[]
    for graph in paths:
        if graph.is_symlink() or not graph.is_file() or graph.stat().st_size>32*1024*1024:
            raise ValueError('Wrong successor graph file: '+graph.name)
        raw=graph.read_bytes()
        lines=re.sub(rb'\$\r?\n[ \t]*',b'',raw).splitlines()
        for i,line in enumerate(lines):
            if not line.startswith(b'build '+target.encode('ascii')+b':'):
                continue
            fields=line.split()
            if len(fields)<4 or not re.fullmatch(rb'[A-Za-z_0-9]*cxx[A-Za-z_0-9]*',fields[2]):
                raise ValueError('Wrong exact successor compile rule: '+source)
            if (out/fields[3].decode('utf-8')).resolve()!=expected:
                raise ValueError('Wrong exact successor owning compile input: '+source)
            # GN emits per-edge or per-file flags. Prefer the flags on the
            # exact matched edge; otherwise require one unambiguous file flag.
            edge_flags=[]
            for following in lines[i+1:]:
                if not following.startswith((b' ',b'\t')):
                    break
                edge_flags.append(following)
            pattern=rb'(?:--target=|-target[ =])([A-Za-z0-9_-]+)'
            triples=set(re.findall(pattern,b'\n'.join(edge_flags))) or set(re.findall(pattern,raw))
            if len(triples)!=1:
                raise ValueError('Missing/ambiguous exact successor target flag: '+source)
            triple=next(iter(triples)).decode('ascii')
            if not re.fullmatch(r'aarch64-(?:[a-z0-9_]+-)*linux-android[0-9]*',triple):
                raise ValueError('Wrong successor Android ARM64 graph target: '+source)
            hits.append((graph,raw,line,triple))
    if len(hits)!=1:
        raise ValueError('Exact successor C++ edge count '+str(len(hits))+': '+source)
    return hits[0]


def successor_ir_payload(ir,source,marker):
    triples=re.findall(rb'(?m)^target triple = "([^"\r\n]+)"$',ir)
    if len(triples)!=1 or not re.fullmatch(rb'aarch64-(?:[a-z0-9_]+-)*linux-android[0-9]*',triples[0]):
        raise ValueError('Missing/wrong decoded Android ARM64 triple: '+source)
    names=re.findall(rb'(?m)^source_filename = "([^"\r\n]+)"$',ir)
    if len(names)!=1 or not (names[0]==source.encode('ascii') or names[0].endswith(b'/'+source.encode('ascii'))):
        raise ValueError('Wrong decoded successor module source filename: '+source)
    # Count only LLVM IR c-string constants, not a debug line/source name or
    # arbitrary symbol. The proof marker is literal printable ASCII.
    constants=re.findall(rb'c"((?:[^"\\\r\n]|\\[0-9A-Fa-f]{2})*)"',ir)
    def unescape(value):
        return re.sub(rb'\\([0-9A-Fa-f]{2})',lambda m:bytes([int(m[1],16)]),value)
    if not any(marker in unescape(value) for value in constants):
        raise ValueError('Exact successor decoded object marker missing: '+source)
    return triples[0].decode('ascii')


def successor_clang_decoder_selftest(src,target_triple):
    import tempfile
    clang=src/'third_party/llvm-build/Release+Asserts/bin/clang'
    if not clang.is_file() or not clang.resolve().is_relative_to(src.resolve()):
        raise ValueError('Missing exact Chromium compiler for successor decoder selftest')
    with tempfile.TemporaryDirectory(prefix='sandium-ir-proof-') as folder:
        work=Path(folder)
        source=work/'decoder_selftest.c'
        obj=work/'decoder_selftest.bc'
        source.write_bytes(b'__attribute__((used)) const char sandium_fixture[] = "SANDIUM_IR_DECODER_SELFTEST";\n')
        result=subprocess.run([str(clang),'--target='+target_triple,'-O2',
            '-emit-llvm','-c',str(source),'-o',str(obj)],
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
        if result.returncode!=0 or not obj.is_file():
            raise ValueError('Exact Chromium ARM64 bitcode decoder selftest compile failed')
        ir=successor_clang_ir(src,obj,target_triple)
        successor_ir_payload(ir,source.name,b'SANDIUM_IR_DECODER_SELFTEST')
        wrong=subprocess.run([str(clang),'--target=x86_64-linux-gnu',
            '-Werror=override-module','-S','-emit-llvm','-x','ir',str(obj),'-o','-'],
            stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=90)
        if wrong.returncode==0 or b'override-module' not in wrong.stderr:
            raise ValueError('Exact Chromium decoder wrong-target negative control failed')
        bad=work/'malformed.bc'
        bad.write_bytes(b'BC\xc0\xde' + bytes(32))
        invalid=subprocess.run([str(clang),'--target='+target_triple,
            '-Werror=override-module','-S','-emit-llvm','-x','ir',str(bad),'-o','-'],
            stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=90)
        if invalid.returncode==0:
            raise ValueError('Exact Chromium decoder malformed-bitcode negative control failed')
        print('SUCCESSOR_PINNED_CLANG_DECODER_SELFTEST_PASS '+target_triple,flush=True)


def successor_clang_ir(src,obj,target_triple):
    import tempfile
    clang=src/'third_party/llvm-build/Release+Asserts/bin/clang'
    if not clang.is_file() or not clang.resolve().is_relative_to(src.resolve()):
        raise ValueError('Missing exact Chromium compiler for successor IR verification')
    with tempfile.TemporaryFile() as stream:
        result=subprocess.run([str(clang),'--target='+target_triple,
            '-Werror=override-module','-S','-emit-llvm','-x','ir',str(obj),'-o','-'],
            stdout=stream,stderr=subprocess.PIPE,timeout=90)
        if result.returncode!=0:
            # Do not dump IR/compiler paths or arbitrary diagnostics.
            raise ValueError('Exact Chromium IR decoder rejected bitcode or target: exit='+str(result.returncode))
        size=stream.tell()
        if not 16<=size<=128*1024*1024:
            raise ValueError('Invalid decoded successor IR size: '+str(size))
        stream.seek(0)
        return stream.read()


def successor_native_owner(src,out,source,target,graph_rel,marker,post_sha):
    obj=out/target;expected=safe_path(src,source).resolve()
    if obj.is_symlink() or not obj.is_file() or not obj.resolve().is_relative_to(out.resolve()):
        raise ValueError('Missing exact successor production object: '+source)
    if file_sha(expected)!=post_sha:
        raise ValueError('Wrong exact successor production source hash: '+source)
    graph,raw,line,triple=successor_graph_edge(src,out,source,target,graph_rel)
    data=obj.read_bytes()
    print('SUCCESSOR_NATIVE_OWNER_INPUT '+source+' bytes='+str(len(data))+
          ' magic='+data[:4].hex()+' raw_marker='+str(marker in data)+
          ' graph='+graph.relative_to(out).as_posix()+' graph_target='+triple,flush=True)
    if len(data)<20:
        raise ValueError('Short successor native object: '+source)
    if data.startswith(b'\x7fELF'):
        if data[4:6]!=b'\x02\x01' or int.from_bytes(data[18:20],'little')!=183:
            raise ValueError('Wrong successor ELF ARM64 object: '+source)
        if marker not in data:
            raise ValueError('Exact successor ELF object marker missing: '+source)
        kind='elf'; ir_sha=None; decoded_triple=None
    elif data.startswith((b'BC\xc0\xde',b'\xde\xc0\x17\x0b')):
        successor_clang_decoder_selftest(src,triple)
        ir=successor_clang_ir(src,obj,triple)
        decoded_triple=successor_ir_payload(ir,source,marker)
        kind='llvm_bitcode'; ir_sha=hashlib.sha256(ir).hexdigest()
    else:
        raise ValueError('Unknown successor native object format: '+source)
    return {'target':target,'ninja_graph':graph.relative_to(out).as_posix(),
        'ninja_graph_sha256':hashlib.sha256(raw).hexdigest(),
        'ninja_edge_sha256':hashlib.sha256(line).hexdigest(),
        'source_sha256':file_sha(expected),'object_sha256':hashlib.sha256(data).hexdigest(),
        'object_bytes':len(data),'marker':marker.decode('ascii'),'object_format':kind,
        'object_raw_marker_present':marker in data,'decoded_ir_sha256':ir_sha,
        'decoded_target_triple':decoded_triple,'graph_target':triple}


def successor_native_owners(src,out,record):
    owners={}
    for source,(target,graph_rel,marker) in SUCCESSOR_NATIVE_OWNERS.items():
        owners[source]=successor_native_owner(src,out,source,target,graph_rel,marker,
                                                record['production_post_sha256'][source])
    return owners


def successor_final_proof(src,out,apk,beta,record,checkout):
    import zipfile
    successor_verify_source(src,beta,record)
    if checkout!=os.environ.get('CIRCLE_SHA1') or git(ROOT,'rev-parse','HEAD')!=checkout:
        raise ValueError('Wrong successor build identity')
    if git(src,'rev-parse','HEAD')!='52bdd21723d5db0c9ab11716d38feac74828cf84':
        raise ValueError('Wrong exact Chromium source identity')
    owners=successor_native_owners(src,out,record)
    required={m for _,_,m in SUCCESSOR_NATIVE_OWNERS.values()}
    overlap=max(map(len,required))-1;tail=b''
    with zipfile.ZipFile(apk) as z, z.open('lib/arm64-v8a/libchrome.so') as lib:
        for chunk in iter(lambda:lib.read(1024*1024),b''):
            buf=tail+chunk
            required={m for m in required if m not in buf}
            if not required:break
            tail=buf[-overlap:]
    if required:
        raise ValueError('Missing linked successor native markers: '+repr(sorted(required)))
    return {'schema':'sandium-2011-he3-cookie-native-v1','parent_checkout':SUCCESSOR_PARENT,
        'candidate_checkout':checkout,'apk_sha256':file_sha(apk),'sources':record,'owners':owners,
        'production_compile_verified':True,'runtime_verified':False}

def successor_raw_proof(data):
    return (json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode('utf-8')

def successor_receipt(data,raw):
    return {'sources':data['sources'],'native_proof_sha256':hashlib.sha256(raw).hexdigest(),
        'production_compile_verified':True,'runtime_verified':False}

def c81_no_diagnostics_source(src,firefox_applied=False,successor_applied=False):
    pins={**OWNED_DNS_QA_PRE, 'content/browser/renderer_host/navigation_request.cc':C80_MULTITARGET_PRE['content/browser/renderer_host/navigation_request.cc']}
    if successor_applied:
        successor_he3_run(src,'verify')
    def prior(name,digest):
        if successor_applied and name==SLOW_QUIC_TARGET and digest==SLOW_QUIC_PRE:
            if file_sha(safe_path(src,name))!=SLOW_QUIC_POST:
                raise ValueError('Wrong exact slow QUIC postimage')
            return digest  # exact stage verification above reconstructed the historical preimage
        return firefox_ua_prior_hash(src,name,digest) if firefox_applied else file_sha(safe_path(src,name))
    if any(prior(name,digest)!=digest for name,digest in pins.items()):
        raise ValueError('Stable original C79/C80 pre-diagnostic transport/navigation source pin mismatch')
    header=src/'net/http/sandium_owned_connection_qa.h'
    if header.is_symlink() or header.exists():
        raise ValueError('C79/C80 diagnostic header must be absent in stable source')
    return {'original_source_sha256':pins,'diagnostic_header_absent':True}


def c81_apply_facet(src):
    stage,m=c81_facet_inputs()
    target=safe_path(src,C81_FACET_SOURCE)
    old=target.read_bytes()
    if hashlib.sha256(old).hexdigest()!=C81_FACET_PRE or DEAMP_BADGE_NATIVE_SOURCE_PINS[C81_FACET_SOURCE]!=C81_FACET_PRE:
        raise ValueError('Wrong exact prior C78 native handler')
    subprocess.run([sys.executable,'-B',str(stage),str(src),'--check'],check=True)
    if target.read_bytes()!=old:
        raise ValueError('Read-only facet check wrote source')
    subprocess.run([sys.executable,'-B',str(stage),str(src)],check=True)
    if file_sha(target)!=C81_FACET_POST or m['undo'](target.read_bytes())!=old:
        raise ValueError('C81 exact handler source inverse mismatch')
    print('SANDIUM_C81_STABLE_DEAMP_FACET_SOURCE_VERIFIED',flush=True)


def c81_forbidden_diagnostics():
    return set(OWNED_DNS_QA_MARKERS)|set(C80_MULTITARGET_MARKERS)|{OWNED_DNS_QA_URL.encode('ascii'),*(u.encode('ascii') for u in C80_MULTITARGET_EXACT_SLOTS)}


def c81_facet_native_proof(src,out,apk):
    import zipfile
    stage,m=c81_facet_inputs()
    target=safe_path(src,C81_FACET_SOURCE)
    raw=target.read_bytes();prior=m['undo'](raw)
    sh=lambda raw:hashlib.sha256(raw).hexdigest()
    if sh(raw)!=C81_FACET_POST or sh(prior)!=C81_FACET_PRE or m['rewrite'](prior)!=raw:
        raise ValueError('Final exact facet source inverse failed')
    subprocess.run([sys.executable,'-B',str(stage),str(src),'--verify'],check=True)
    if target.read_bytes()!=raw:
        raise ValueError('Read-only final facet verifier wrote source')
    obj=safe_path(out,C81_FACET_OBJECT);data=obj.read_bytes()
    if len(data)<16:
        raise ValueError('Missing facet handler production object')
    if data.startswith(b'\x7fELF'):
        kind='elf'
        if C81_FACET_MARKER not in data:
            raise ValueError('Exact facet marker missing from ELF handler object')
    elif data.startswith((b'BC\xc0\xde',b'\xde\xc0\x17\x0b')):
        kind='llvm_bitcode'
    else:
        raise ValueError('Unknown facet handler object format')
    gd=out/'obj/chrome/browser'
    if gd.is_symlink() or not gd.is_dir() or not gd.resolve().is_relative_to(out.resolve()):
        raise ValueError('Exact facet handler Ninja graph directory absent')
    hits=[]
    for path in sorted(gd.glob('*.ninja')):
        graph=safe_path(out,path.relative_to(out))
        if graph.stat().st_size>32*1024*1024:
            raise ValueError('Unexpected facet handler Ninja graph size')
        graph_data=graph.read_bytes()
        for line in re.sub(rb'\$\r?\n[ \t]*',b'',graph_data).splitlines():
            if not line.startswith(b'build '+C81_FACET_OBJECT.encode('ascii')+b':'):
                continue
            parts=line.split()
            if len(parts)<4 or not re.fullmatch(rb'[A-Za-z_0-9]*cxx[A-Za-z_0-9]*',parts[2]) or (out/parts[3].decode('utf-8')).resolve()!=target.resolve():
                raise ValueError('Unexpected exact facet handler native source edge')
            hits.append((graph,sh(graph_data),sh(line)))
    if len(hits)!=1:
        raise ValueError('Exact facet handler production source edge was not unique')
    graph,graph_sha,edge_sha=hits[0]
    absent=c81_forbidden_diagnostics();needles=absent|{C81_FACET_MARKER};tail=b'';linked=False;overlap=max(map(len,needles))-1
    with zipfile.ZipFile(apk) as z,z.open('lib/arm64-v8a/libchrome.so') as stream:
        while chunk:=stream.read(1024*1024):
            buf=tail+chunk
            if any(mark in buf for mark in absent):
                raise ValueError('Stable APK unexpectedly retains C79/C80 linked diagnostics')
            linked|=C81_FACET_MARKER in buf
            tail=buf[-overlap:]
    if not linked:
        raise ValueError('Exact linked native De-AMP facet marker absent')
    return {
      'stage_sha256':C81_FACET_STAGE_SHA256,'handler_pre_sha256':C81_FACET_PRE,'handler_post_sha256':C81_FACET_POST,
      'source_inverse_exact':True,'prior_badge_handler_pin_reconstructed':True,'other_native_badge_pins_unchanged_except_exact_partial_selfclose_inverse':True,
      'scope':C81_FACET_SCOPE,'runtime_verified':False,
      'native_source_object':{'compile_target':C81_FACET_OBJECT,'source':C81_FACET_SOURCE,'source_edge_verified':True,
        'ninja_graph':graph.relative_to(out).as_posix(),'ninja_graph_sha256':graph_sha,'ninja_edge_sha256':edge_sha,
        'object_sha256':sh(data),'object_bytes':len(data),'object_format':kind,'object_marker_present':C81_FACET_MARKER in data,
        'linked_marker_exact':True,'linked_c79_c80_markers_and_urls_absent':True}
    }


def c81_receipt_fields(source,native):
    return {'sandium_c81_exact_git_parent':C81_PARENT,'sandium_c81_parent_apk_sha256':C81_PARENT_APK,'sandium_c81_parent_proof_sha256':C81_PARENT_PROOF,'sandium_c81_failed_diagnostic_parent_evidence_sha256':C81_FAILED_DIAGNOSTIC_EVIDENCE_SHA256,'sandium_c81_failed_diagnostic_parent':C81_FAILED_DIAGNOSTIC_PARENT,
      'sandium_c81_stable_behavior_parent':C81_STABLE_BEHAVIOR_PARENT,'sandium_c81_stable_behavior_parent_apk_sha256':C81_STABLE_BEHAVIOR_PARENT_APK,
      'sandium_c81_stable_behavior_parent_proof_sha256':C81_STABLE_BEHAVIOR_PARENT_PROOF,'sandium_c81_c79_c80_diagnostic_source_removed':source,
      'sandium_c81_c79_c80_linked_diagnostic_markers_and_urls_absent':True,'sandium_c81_deamp_exact_facet_stage_sha256':C81_FACET_STAGE_SHA256,
      'sandium_c81_deamp_exact_facet_source_native_proof':native,'sandium_c81_deamp_exact_facet_production_compile_verified':True,
      'sandium_c81_deamp_exact_facet_runtime_verified':False,'sandium_c81_recovery_receipt_id':RECOVERY_RECEIPT,
      'sandium_c81_recovery_receipt_sha256':RECOVERY_RECEIPT_SHA,'sandium_c81_recovery_pipeline':1980}


def c81_valid_receipt(r):
    src=r.get('sandium_c81_c79_c80_diagnostic_source_removed');native=r.get('sandium_c81_deamp_exact_facet_source_native_proof')
    pins={**OWNED_DNS_QA_PRE,'content/browser/renderer_host/navigation_request.cc':C80_MULTITARGET_PRE['content/browser/renderer_host/navigation_request.cc']}
    if src!={'original_source_sha256':pins,'diagnostic_header_absent':True} or not isinstance(native,dict):
        return False
    static={'stage_sha256':C81_FACET_STAGE_SHA256,'handler_pre_sha256':C81_FACET_PRE,'handler_post_sha256':C81_FACET_POST,
      'source_inverse_exact':True,'prior_badge_handler_pin_reconstructed':True,'other_native_badge_pins_unchanged_except_exact_partial_selfclose_inverse':True,'scope':C81_FACET_SCOPE,'runtime_verified':False}
    if {k:v for k,v in native.items() if k!='native_source_object'}!=static or not isinstance(native.get('native_source_object'),dict):
        return False
    n=native['native_source_object'];st={'compile_target':C81_FACET_OBJECT,'source':C81_FACET_SOURCE,'source_edge_verified':True,
      'linked_marker_exact':True,'linked_c79_c80_markers_and_urls_absent':True}
    if any(n.get(k)!=v for k,v in st.items()) or set(n)!=set(st)|{'ninja_graph','ninja_graph_sha256','ninja_edge_sha256','object_sha256','object_bytes','object_format','object_marker_present'}:
        return False
    if type(n.get('object_bytes')) is not int or n['object_bytes']<16 or n.get('object_format') not in ('elf','llvm_bitcode') or type(n.get('object_marker_present')) is not bool or (n['object_format']=='elf' and not n['object_marker_present']):
        return False
    if not isinstance(n.get('ninja_graph'),str) or not re.fullmatch(r'obj/chrome/browser/[A-Za-z0-9_.-]+[.]ninja',n['ninja_graph']):
        return False
    if not all(isinstance(n.get(k),str) and re.fullmatch(r'[0-9a-f]{64}',n[k]) for k in ('ninja_graph_sha256','ninja_edge_sha256','object_sha256')):
        return False
    return C81_PARENT_APK is None and C81_PARENT_PROOF is None and C81_FAILED_DIAGNOSTIC_PARENT.get('apk_published') is False and C81_FAILED_DIAGNOSTIC_PARENT.get('status')=='failed' and all(k in r and r[k]==v for k,v in c81_receipt_fields(src,native).items()) and not any(k.startswith(('sandium_owned_dns_qa_','sandium_c80_multitarget_')) for k in r)



def deamp_badge_source_proof(src, stage, expected_pre, expected_post, expected_browser, *, facet_applied=False):
    import runpy
    if (stage.is_symlink() or not stage.is_file()
            or file_sha(stage) != DEAMP_BADGE_STAGE_SHA256):
        raise ValueError('Exact De-AMP badge stage input drift')
    m = runpy.run_path(str(stage))
    rr = safe_path(src, 'chrome/renderer/chrome_render_frame_observer.cc')
    bb = safe_path(src, 'chrome/browser/chrome_content_browser_client.cc')
    raw = rr.read_bytes()
    browser = firefox_ua_prior_bytes(src,'chrome/browser/chrome_content_browser_client.cc',expected_browser) if facet_applied else bb.read_bytes()
    m['verify'](raw, browser)
    a, b, post = m['enclosing_block'](raw)
    pre = post.replace(m['NEW'], m['OLD'], 1).replace(m['HELPER'], b'', 1)
    prior = raw[:a] + pre + raw[b:]
    if m['transform'](prior, browser) != raw:
        raise ValueError('De-AMP exact source inverse mismatch')
    def payload(block):
        if block.count(b'R"DISABLEAMP(') != 1 or not block.endswith(b')DISABLEAMP";'):
            raise ValueError('Unexpected isolated script delimiter')
        return block.split(b'R"DISABLEAMP(', 1)[1][:-len(b')DISABLEAMP";')]
    old, new = payload(pre), payload(post)
    sha = lambda x: hashlib.sha256(x).hexdigest()
    if (sha(pre) != DEAMP_BADGE_BLOCK_PRE or sha(post) != DEAMP_BADGE_BLOCK_POST
            or sha(old) != DEAMP_BADGE_SCRIPT_PRE or sha(new) != DEAMP_BADGE_SCRIPT_POST
            or sha(prior) != expected_pre or sha(raw) != expected_post
            or sha(browser) != expected_browser or expected_browser != PINNED_UBO_FRONTIER_SOURCE_POST_SHA256):
        raise ValueError('De-AMP exact renderer or browser source receipt drift')
    for name,h in DEAMP_BADGE_NATIVE_SOURCE_PINS.items():
        if c81_badge_native_source_hash(src,name,facet_applied) != h:
            raise ValueError('Native precommit De-AMP source pins changed: '+name)
    proof = {
        'stage_sha256': DEAMP_BADGE_STAGE_SHA256,
        'block_pre_sha256': DEAMP_BADGE_BLOCK_PRE,
        'block_post_sha256': DEAMP_BADGE_BLOCK_POST,
        'script_pre_sha256': DEAMP_BADGE_SCRIPT_PRE,
        'script_post_sha256': DEAMP_BADGE_SCRIPT_POST,
        'renderer_pre_sha256': sha(prior),
        'renderer_post_sha256': sha(raw),
        'browser_sha256': sha(browser),
        'native_deamp_source_pins': DEAMP_BADGE_NATIVE_SOURCE_PINS,
        'source_inverse_exact': True,
        'controlled_local_event_fixture': DEAMP_BADGE_EVENT_PROOF,
        'runtime_verified': False,
    }
    if not valid_deamp_badge_proof(proof):
        raise ValueError('De-AMP badge exact source proof invalid')
    return proof, old, new


def deamp_badge_native_proof(src, out, apk, old, new):
    import zipfile
    sha = lambda x: hashlib.sha256(x).hexdigest()
    if sha(old) != DEAMP_BADGE_SCRIPT_PRE or sha(new) != DEAMP_BADGE_SCRIPT_POST:
        raise ValueError('Exact isolated script bytes drift')
    obj = safe_path(out, DEAMP_BADGE_OBJECT)
    data = obj.read_bytes()
    if len(data) < 16 or old in data:
        raise ValueError('Empty or stale raw De-AMP renderer object')
    if data.startswith(b'\x7fELF'):
        kind = 'elf'
        if new not in data:
            raise ValueError('Exact isolated script absent in compiled ELF renderer object')
    elif data.startswith((b'BC\xc0\xde', b'\xde\xc0\x17\x0b')):
        kind = 'llvm_bitcode'
    else:
        raise ValueError('Unexpected compiled renderer object format')
    graph_dir = out / 'obj/chrome/renderer'
    if graph_dir.is_symlink() or not graph_dir.is_dir() or not graph_dir.resolve().is_relative_to(out.resolve()):
        raise ValueError('Exact renderer GN Ninja directory absent')
    hits = []
    for path in sorted(graph_dir.glob('*.ninja')):
        graph = safe_path(out,path.relative_to(out))
        if graph.stat().st_size > 32*1024*1024:
            raise ValueError('Unexpected renderer Ninja graph size')
        graph_data = graph.read_bytes()
        for line in re.sub(rb'\$\r?\n[ \t]*', b'', graph_data).splitlines():
            if not line.startswith(b'build ' + DEAMP_BADGE_OBJECT.encode('ascii') + b':'):
                continue
            parts = line.split()
            if len(parts) < 4 or not re.fullmatch(rb'[A-Za-z_0-9]*cxx[A-Za-z_0-9]*', parts[2]):
                raise ValueError('Not the expected direct renderer C++ compile edge')
            if (out / parts[3].decode('utf-8')).resolve() != (src/'chrome/renderer/chrome_render_frame_observer.cc').resolve():
                raise ValueError('Compiled renderer TU does not match reviewed source')
            hits.append((graph,sha(graph_data),sha(line)))
    if len(hits) != 1:
        raise ValueError('Exact renderer production source edge was not unique')
    graph, graph_hash, edge_hash = hits[0]
    linked_new = False
    linked_old = False
    overlap = max(len(old),len(new)) - 1
    tail = b''
    with zipfile.ZipFile(apk) as z, z.open('lib/arm64-v8a/libchrome.so') as stream:
        while chunk := stream.read(1024*1024):
            buf = tail+chunk
            linked_new |= new in buf
            linked_old |= old in buf
            tail = buf[-overlap:]
    if not linked_new or linked_old:
        raise ValueError('Linked APK does not contain exactly the revised De-AMP script')
    return {
        'compile_target': DEAMP_BADGE_OBJECT,
        'source_edge_verified': True,
        'ninja_graph': graph.relative_to(out).as_posix(),
        'ninja_graph_sha256': graph_hash,
        'ninja_edge_sha256': edge_hash,
        'object_sha256': sha(data),
        'object_bytes': len(data),
        'object_format': kind,
        'object_payload_exact': new in data,
        'object_old_payload_absent': True,
        'linked_payload_sha256': DEAMP_BADGE_SCRIPT_POST,
        'linked_payload_exact': True,
        'linked_old_payload_absent': True,
    }


def valid_deamp_badge_proof(proof, *, native=False):
    if not isinstance(proof, dict) or (proof.get('stage_sha256') != DEAMP_BADGE_STAGE_SHA256
            or proof.get('block_pre_sha256') != DEAMP_BADGE_BLOCK_PRE
            or proof.get('block_post_sha256') != DEAMP_BADGE_BLOCK_POST
            or proof.get('script_pre_sha256') != DEAMP_BADGE_SCRIPT_PRE
            or proof.get('script_post_sha256') != DEAMP_BADGE_SCRIPT_POST
            or proof.get('browser_sha256') != PINNED_UBO_FRONTIER_SOURCE_POST_SHA256
            or proof.get('native_deamp_source_pins') != DEAMP_BADGE_NATIVE_SOURCE_PINS
            or proof.get('source_inverse_exact') is not True
            or proof.get('controlled_local_event_fixture') != DEAMP_BADGE_EVENT_PROOF
            or proof.get('runtime_verified') is not False):
        return False
    ishex = lambda x: isinstance(x,str) and re.fullmatch(r'[0-9a-f]{64}',x) is not None
    if (not all(ishex(proof.get(k)) for k in ('renderer_pre_sha256','renderer_post_sha256'))
            or proof['renderer_pre_sha256'] == proof['renderer_post_sha256']):
        return False
    n = proof.get('native_source_object')
    if not native:
        return n is None
    return (isinstance(n,dict) and n.get('compile_target') == DEAMP_BADGE_OBJECT
            and n.get('source_edge_verified') is True
            and isinstance(n.get('object_bytes'),int) and n['object_bytes'] >= 16
            and n.get('object_format') in ('elf','llvm_bitcode')
            and isinstance(n.get('object_payload_exact'),bool)
            and (n['object_format'] != 'elf' or n['object_payload_exact'] is True)
            and n.get('object_old_payload_absent') is True
            and n.get('linked_payload_sha256') == DEAMP_BADGE_SCRIPT_POST
            and n.get('linked_payload_exact') is True and n.get('linked_old_payload_absent') is True
            and isinstance(n.get('ninja_graph'),str)
            and re.fullmatch(r'obj/chrome/renderer/[A-Za-z0-9_.-]+[.]ninja', n['ninja_graph']) is not None
            and all(ishex(n.get(k)) for k in ('ninja_graph_sha256','ninja_edge_sha256','object_sha256')))














def reseed_baseline_identity():
    return {'pipeline':1980,'source':RECOVERY_SOURCE,'receipt':RECOVERY_RECEIPT,
            'receipt_sha256':RECOVERY_RECEIPT_SHA,'archive_manifest_sha256':RECOVERY_MANIFEST_SHA,
            'base':RECOVERY_BASE,'completed_input':None,'dedicated_output_fresh':True}


def save_completed():
    n = slice_index()
    proof = slice_state.receipt_at(HANDOFF/f'stage-{n}',slice_identity(n))
    if proof['status'] == 'slice_expired':
        # Its partial output has already been persisted to this workflow.
        subprocess.run(['circleci-agent','step','halt'],check=True)
        return
    if proof['status'] != 'done':
        raise ValueError('Refusing a completed archive without a finished compile')
    apk = APK_ART/APK_NAME
    apk_receipt = APK_ART/'apk-receipt.json'
    if apk_receipt.is_symlink() or not apk_receipt.is_file():
        raise ValueError('Missing verified APK receipt')
    receipt = json.loads(apk_receipt.read_text())
    if receipt.get('reseed_exact_baseline') != reseed_baseline_identity():
        raise ValueError('Completed reseed baseline proof mismatch')
    successor_saved=receipt.get('sandium_he3_cookie_candidate_proof')
    successor_path=APK_ART/'he3-cookie-native-proof.json'
    if (not isinstance(successor_saved,dict) or successor_saved.get('production_compile_verified') is not True
            or successor_saved.get('runtime_verified') is not False or successor_path.is_symlink()
            or not successor_path.is_file() or file_sha(successor_path)!=successor_saved.get('native_proof_sha256')):
        raise ValueError('Missing exact successor completion native proof')
    crx_picker_receipt=receipt.get('sandium_crx_picker_source_native_webui_proof')
    if (not isinstance(crx_picker_receipt,dict)
            or crx_picker_receipt.get('stage_sha256')!=CRX_PICKER_STAGE_SHA
            or crx_picker_receipt.get('pre_sha256')!=CRX_PICKER_PRE
            or crx_picker_receipt.get('post_sha256')!=CRX_PICKER_POST
            or COMBINED_EXTENSIONS_WEBUI_SHA not in crx_picker_receipt.get('generated_webui_sha256',{}).values()
            or crx_picker_receipt.get('production_compile_verified') is not True
            or crx_picker_receipt.get('runtime_verified') is not False):
        raise ValueError('Missing exact CRX picker production receipt')
    validate_public_orderfile_inputs(receipt.get('public_arm64_orderfile_inputs'))
    art_report = validate_derived_art_report(receipt.get('native_art_profile_verification'),receipt.get('apk_sha256'))
    if (art_report.get('profile_origin') != DERIVED_ART_ORIGIN
            or art_report.get('derivation_provenance_sha256') != DERIVED_ART_INPUTS['omnibox-fallback-derived-direct-profile-provenance.json']
            or art_report.get('target_dex_commit') != REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE
            or art_report.get('observed_source_commit') != REVIEWED_1908_SOURCE
            or art_report.get('device_runtime_observed_on_candidate') is not False):
        raise ValueError('Missing exact derived ART report lineage')
    if (apk.is_symlink() or not apk.is_file() or
            receipt.get('apk_signature_verified') is not True or
            receipt.get('ubo_1782_migration_stage_sha256') != REVIEWED_UBO_1782_MIGRATION_STAGE_SHA256 or
            receipt.get('ubo_1782_native_migration_marker_verified') is not True or
            receipt.get('ubo_publisher_version') != UBO_BETA_VERSION or
            receipt.get('ubo_publisher_version_name') != UBO_BETA_TAG or
            receipt.get('ubo_publisher_crx_sha256') != UBO_BETA_CRX or
            receipt.get('ubo_publisher_manifest_sha256') != UBO_BETA_MANIFEST or
            receipt.get('ubo_publisher_source_commit') != UBO_BETA_SOURCE or
            receipt.get('ubo_historical_1782_stage_crx_sha256') != REVIEWED_UBO_1782_CRX_SHA256 or
            receipt.get('ubo_historical_1782_stage_manifest_sha256') != REVIEWED_UBO_1782_MANIFEST_SHA256 or
            receipt.get('ubo_historical_1782_stage_source_commit') != REVIEWED_UBO_1782_SOURCE_COMMIT or
            receipt.get('sandium_beta_experiment_only') is not True or
            receipt.get('sandium_ubo_beta_source_native_proof',{}).get('stage_sha256') != UBO_BETA_STAGE_SHA or
            receipt.get('sandium_ubo_beta_source_native_proof',{}).get('crx_sha256') != UBO_BETA_CRX or
            receipt.get('sandium_ubo_beta_source_native_proof',{}).get('apk_publisher_signature_verified') is not True or
            receipt.get('sandium_ubo_beta_source_native_proof',{}).get('production_compile_verified') is not True or
            receipt.get('sandium_ubo_beta_source_native_proof',{}).get('runtime_verified') is not False or
            receipt.get('ubo_1782_native_only_dex_unchanged') is not False or
            receipt.get('ubo_startup_single_navigation_gate_stage_sha256') != UBO_STARTUP_SINGLE_NAVIGATION_STAGE_SHA256 or
            receipt.get('ubo_startup_single_navigation_gate_native_markers_verified') is not True or
            receipt.get('sat_scoped_prepaint_retry_stage_sha256') != SAT_SCOPED_PREPAINT_RETRY_STAGE_SHA256 or
            receipt.get('sat_scoped_prepaint_retry_native_markers_verified') is not True or
            receipt.get('sat_fast_path_exact_parent') != REVIEWED_1957_SAT_FAST_PATH_PARENT or
            receipt.get('sat_negative_head_guard_stage_sha256') != SAT_NEGATIVE_HEAD_GUARD_STAGE_SHA256 or
            receipt.get('sat_unused_editorial_path_guard_stage_sha256') != SAT_UNUSED_EDITORIAL_PATH_GUARD_STAGE_SHA256 or
            receipt.get('sat_negative_head_guard_function_post_sha256') != SAT_NEGATIVE_HEAD_GUARD_FUNCTION_POST_SHA256 or
            receipt.get('sat_unused_editorial_path_guard_function_post_sha256') != SAT_UNUSED_EDITORIAL_PATH_GUARD_FUNCTION_POST_SHA256 or
            receipt.get('sat_late_editorial_scope_stage_sha256') != SAT_LATE_SCOPE_STAGE_SHA256 or
            receipt.get('sat_late_editorial_scope_verifier_sha256') != SAT_LATE_SCOPE_VERIFIER_SHA256 or
            receipt.get('sat_late_editorial_scope_exact_parent') != SAT_LATE_SCOPE_PARENT or
            receipt.get('sat_late_editorial_scope_production_compile_verified') is not True or
            receipt.get('sat_late_editorial_scope_runtime_verified') is not False or
            not valid_sat_late_scope_proof(receipt.get('sat_late_editorial_scope_source_native_proof'), native=True) or
            receipt.get('sandium_deamp_google_badge_exact_parent') != SAT_LATE_SCOPE_PARENT or
            receipt.get('sandium_deamp_google_badge_stage_sha256') != DEAMP_BADGE_STAGE_SHA256 or
            receipt.get('sandium_deamp_google_badge_production_compile_verified') is not True or
            receipt.get('sandium_deamp_google_badge_runtime_verified') is not False or
            not valid_deamp_badge_proof(receipt.get('sandium_deamp_google_badge_source_native_proof'), native=True) or
            not c81_valid_receipt(receipt) or
            receipt.get('sandium_deamp_partial_selfclose_source_proof') != deamp_partial_selfclose_receipt(
                receipt['sandium_c81_deamp_exact_facet_source_native_proof']) or
            receipt.get('sat_fast_path_runtime_verified') is not False or
            receipt.get('public_arm64_orderfile_stage_sha256') != PUBLIC_ARM64_ORDERFILE_STAGE_SHA256 or
            receipt.get('public_arm64_orderfile_compiler_gn_post_sha256') != PUBLIC_ARM64_ORDERFILE_COMPILER_POST_SHA256 or
            receipt.get('public_arm64_orderfile_cipd_token') != PUBLIC_ARM64_ORDERFILE_CIPD_TOKEN or
            receipt.get('public_arm64_orderfile_link_flags_verified') is not True or
            receipt.get('public_arm64_orderfile_inputs_not_packaged') is not True or
            receipt.get('pinned_ubo_code_cache_first_load_rolled_back') is not True or
            receipt.get('speed_omnibox_stage_sha256') != SPEED_OMNIBOX_STAGE_SHA256 or
            receipt.get('manual_begin_frame_qa_stage_sha256') != MANUAL_BEGIN_FRAME_QA_STAGE_SHA256 or
            receipt.get('manual_begin_frame_qa_default_enabled') is not False or
            receipt.get('manual_begin_frame_qa_native_marker_verified') is not True or
            receipt.get('manual_begin_frame_qa_runtime_verified') is not False or
            receipt.get('manual_begin_frame_qa_exact_parent') != REVIEWED_1956_MANUAL_FRAME_QA_PARENT or
            receipt.get('optional_omnibox_fallback_stage_sha256') != OMNIBOX_OPTIONAL_FALLBACK_STAGE_SHA256 or
            receipt.get('optional_omnibox_fallback_source_sha256') != OMNIBOX_OPTIONAL_FALLBACK_SOURCE_SHA256 or
            receipt.get('speed_omnibox_diagnostic_code_sha256') != SPEED_OMNIBOX_DIAGNOSTIC_CODE_SHA256 or
            receipt.get('speed_omnibox_diagnostic_receipt_sha256') != SPEED_OMNIBOX_DIAGNOSTIC_RECEIPT_SHA256 or
            receipt.get('speed_omnibox_diagnostic_full_dex_sha256') != SPEED_OMNIBOX_DIAGNOSTIC_FULL_DEX_SHA256 or
            receipt.get('speed_omnibox_diagnostic_args_sha256') != SPEED_OMNIBOX_DIAGNOSTIC_ARGS_SHA256 or
            receipt.get('speed_omnibox_dex_markers_verified') is not True or
            receipt.get('post_1925_native_experiments_rolled_back') is not True or
            receipt.get('ubo_defer_unlimited_dict_accounting_stage_sha256') != UBO_DEFER_UNLIMITED_DICT_ACCOUNTING_STAGE_SHA256 or
            receipt.get('ubo_defer_unlimited_dict_accounting_native_marker_verified') is not True or
            receipt.get('ubo_storage_operation_kind_stage_sha256') != UBO_STORAGE_OPERATION_KIND_STAGE_SHA256 or
            receipt.get('ubo_storage_operation_kind_native_marker_verified') is not True or
            receipt.get('pinned_ubo_modulepreload_stage_sha256') != PINNED_UBO_MODULEPRELOAD_STAGE_SHA256 or
            receipt.get('pinned_ubo_modulepreload_native_marker_verified') is not True or
            receipt.get('pinned_ubo_late_resource_preload_stage_sha256') != PINNED_UBO_LATE_RESOURCE_PRELOAD_STAGE_SHA256 or
            receipt.get('pinned_ubo_late_resource_preload_native_markers_verified') is not True or
            receipt.get('pinned_ubo_frontier_exact_parent') != REVIEWED_1960_UBO_FRONTIER_PARENT or
            receipt.get('pinned_ubo_frontier_stage_sha256') != PINNED_UBO_FRONTIER_STAGE_SHA256 or
            receipt.get('pinned_ubo_frontier_source_pre_sha256') != PINNED_UBO_FRONTIER_SOURCE_PRE_SHA256 or
            receipt.get('pinned_ubo_frontier_source_post_sha256') != PINNED_UBO_FRONTIER_SOURCE_POST_SHA256 or
            receipt.get('pinned_ubo_frontier_bytes') != PINNED_UBO_FRONTIER_BYTES or
            receipt.get('pinned_ubo_frontier_native_marker_verified') is not True or
            receipt.get('pinned_ubo_frontier_runtime_verified') is not False or
            receipt.get('ubo_ready_notification_exact_parent') != REVIEWED_1967_READY_ROLLBACK_PARENT or
            receipt.get('ubo_ready_notification_safe_source') != REVIEWED_1961_READY_SAFE_SOURCE or
            receipt.get('rejected_1962_hub_expansion_absent') is not True or
            receipt.get('diagnostic_1963_stages_absent') is not True or
            receipt.get('diagnostic_1966_cold_stage_absent') is not True or
            receipt.get('diagnostic_1967_cold_stage_absent') is not True or
            receipt.get('ubo_ready_notification_stage_sha256') != UBO_READY_NOTIFICATION_STAGE_SHA256 or
            any(receipt.get(k)!=v for k,v in DEFAULTS_RECEIPT.items()) or
            any(receipt.get(k)!=v for k,v in LOW_REVEAL_RECEIPT.items()) or
            receipt.get('ubo_ready_notification_source_pre_sha256') != UBO_READY_NOTIFICATION_SOURCE_PRE_SHA256 or
            receipt.get('ubo_ready_notification_source_post_sha256') != UBO_READY_NOTIFICATION_SOURCE_POST_SHA256 or
            receipt.get('ubo_ready_notification_scope') != UBO_READY_NOTIFICATION_SCOPE or
            receipt.get('ubo_ready_notification_native_markers_verified') is not True or
            receipt.get('ubo_ready_notification_runtime_verified') is not False or
            receipt.get('pinned_ubo_frontier_safe_source') != REVIEWED_SAFE_1959_FRONTIER_SOURCE or
            receipt.get('rejected_1960_latin1_stage_absent') is not True or
            receipt.get('ubo_numeric_owner_trace_stage_sha256') != UBO_NUMERIC_OWNER_TRACE_STAGE_SHA256 or
            receipt.get('ubo_numeric_host_owner_trace_stage_sha256') != UBO_NUMERIC_HOST_OWNER_TRACE_STAGE_SHA256 or
            receipt.get('ubo_numeric_owner_trace_native_markers_verified') is not True or
            receipt.get('ubo_exact_asset_idb_trace_stage_sha256') != UBO_EXACT_ASSET_IDB_TRACE_STAGE_SHA256 or
            receipt.get('ubo_exact_asset_idb_txn_finish_stage_sha256') != UBO_EXACT_ASSET_IDB_TXN_FINISH_STAGE_SHA256 or
            receipt.get('ubo_exact_asset_idb_native_markers_verified') is not True or
            receipt.get('ubo_private_idb_traceevent_stage_sha256') != UBO_PRIVATE_IDB_TRACEEVENT_STAGE_SHA256 or
            receipt.get('ubo_module_cache_produce_trace_stage_sha256') != UBO_MODULE_CACHE_PRODUCE_TRACE_STAGE_SHA256 or
            receipt.get('ubo_cache_response_fence_trace_stage_sha256') != UBO_CACHE_RESPONSE_FENCE_TRACE_STAGE_SHA256 or
            receipt.get('ubo_private_track_event_native_markers_verified') is not True or
            receipt.get('v8_collection_deserialization_stage_sha256') != V8_COLLECTION_DESERIALIZATION_STAGE_SHA256 or
            receipt.get('v8_collection_deserialization_source_sha256') != V8_COLLECTION_DESERIALIZATION_SOURCE_SHA256 or
            receipt.get('v8_collection_single_lookup_exact_parent') != REVIEWED_1958_V8_SINGLE_LOOKUP_PARENT or
            receipt.get('v8_collection_single_lookup_stage_sha256') != V8_COLLECTION_SINGLE_LOOKUP_STAGE_SHA256 or
            receipt.get('v8_collection_single_lookup_source_pre_sha256') != V8_COLLECTION_DESERIALIZATION_SOURCE_SHA256 or
            receipt.get('v8_collection_single_lookup_source_sha256') != V8_COLLECTION_SINGLE_LOOKUP_SOURCE_SHA256 or
            receipt.get('v8_collection_single_lookup_runtime_verified') is not False or
            receipt.get('ubo_early_startup_numeric_stage_sha256') != UBO_EARLY_STARTUP_NUMERIC_STAGE_SHA256 or
            receipt.get('ubo_early_startup_numeric_source_sha256') != UBO_EARLY_STARTUP_NUMERIC_SOURCE_SHA256 or
            receipt.get('ubo_early_startup_numeric_scope') != UBO_EARLY_STARTUP_NUMERIC_SCOPE or
            receipt.get('ubo_early_startup_numeric_native_markers_verified') is not True or
            receipt.get('native_art_profile_verified') is not True or
            receipt.get('native_art_profile_origin') != DERIVED_ART_ORIGIN or
            receipt.get('native_art_profile_target_dex_commit') != REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE or
            receipt.get('native_art_profile_observed_source_commit') != REVIEWED_1908_SOURCE or
            receipt.get('native_art_profile_input_sha256') != DERIVED_ART_INPUTS or
            receipt.get('native_art_profile_target_apk_sha256') != DERIVED_ART_TARGET_APK_SHA256 or
            receipt.get('native_art_profile_derivation_sha256') != DERIVED_ART_INPUTS['omnibox-fallback-derived-direct-profile-provenance.json'] or
            receipt.get('native_art_profile_dex_unchanged') is not True or
            receipt.get('native_art_profile_runtime_observed_on_candidate') is not False or
            receipt.get('official_release') is not False or
            receipt.get('checkout') != os.environ['CIRCLE_SHA1'] or
            receipt.get('base') != BASE or receipt.get('recipe_sha256') != RECIPE or
            receipt.get('experimental_patch_sha256') != PATCH or
            receipt.get('next_ui_manifest_sha256') != UI_MANIFEST or
            receipt.get('navigation_blur_gate_sha256') != NAV_BLUR_PRESET_GATE_SHA256 or
            receipt.get('archives_h2_qa_patch_sha256') != ARCHIVES_H2_QA_PATCH_SHA256 or
            receipt.get('archives_h2_qa_mode') != ARCHIVES_H2_QA_MODE or
            receipt.get('archives_h2_qa_scope') != ARCHIVES_H2_QA_SCOPE or
            receipt.get('apk_sha256') != file_sha(apk)):
        raise ValueError('Completed checkpoint APK provenance mismatch')
    out = (WORK/'src'/OUTPUT).parent
    # The verified slice wrote the effective GN-args digest and same output
    # path as the APK. Required before publishing cross-workflow cache.
    if out.as_posix() != proof.get('output_dir'):
        raise ValueError('Completed checkpoint output path mismatch')
    built = out/'apks/ChromePublic.apk'
    if built.is_symlink() or not built.is_file() or file_sha(built) != receipt['apk_sha256']:
        raise ValueError('Compile output diverged from published APK')
    sat_native = receipt['sat_late_editorial_scope_source_native_proof']['native_source_object']
    sat_obj = out / SAT_LATE_SCOPE_COMPILE_TARGET
    sat_graph = out / sat_native['ninja_graph']
    if (sat_obj.is_symlink() or not sat_obj.is_file() or sat_obj.stat().st_size != sat_native['object_bytes']
            or file_sha(sat_obj) != sat_native['object_sha256']
            or sat_graph.is_symlink() or not sat_graph.is_file()
            or file_sha(sat_graph) != sat_native['ninja_graph_sha256']):
        raise ValueError('Final SAT completion native source/object proof mismatch')
    badge_record = receipt['sandium_deamp_google_badge_source_native_proof']
    badge_src=WORK/'src'
    badge_stage=KIT/'next_no_pause'/DEAMP_BADGE_STAGE
    badge_completed, badge_old, badge_new = deamp_badge_source_proof(
        badge_src,badge_stage,badge_record['renderer_pre_sha256'],
        badge_record['renderer_post_sha256'],badge_record['browser_sha256'],facet_applied=True)
    badge_completed['native_source_object'] = deamp_badge_native_proof(
        badge_src,out,built,badge_old,badge_new)
    if badge_completed != badge_record:
        raise ValueError('Final De-AMP badge completion source/object/linked script proof mismatch')
    c81_completed_native=c81_facet_native_proof(badge_src,out,built)
    successor_completed=successor_final_proof(badge_src,out,built,safe_path(badge_src,'chrome/browser/resources/sandium_ublock/ublock_origin.crx'),successor_saved['sources'],os.environ['CIRCLE_SHA1'])
    successor_completed_raw=successor_raw_proof(successor_completed)
    if successor_completed_raw!=successor_path.read_bytes() or successor_receipt(successor_completed,successor_completed_raw)!=successor_saved:
        raise ValueError('Exact successor native checkpoint proof drift')
    if c81_receipt_fields(c81_no_diagnostics_source(badge_src,firefox_applied=True,successor_applied=True),c81_completed_native) != {k:v for k,v in receipt.items() if k.startswith('sandium_c81_')}:
        raise ValueError('Final exact C81 source/native/QA-removal proof mismatch')
    if deamp_partial_selfclose_final_proof(badge_src,c81_completed_native)!=receipt['sandium_deamp_partial_selfclose_source_proof']:
        raise ValueError('Final exact De-AMP partial self-close completion proof mismatch')
    args = (out/'args.gn').read_bytes()
    if hashlib.sha256(args).hexdigest() != proof.get('args_sha256'):
        raise ValueError('Completed checkpoint arguments mismatch')
    if COMPLETED.exists() or COMPLETED.is_symlink():
        # Slice 1 may have restored a previous archive into this location.
        if not os.environ.get('RAWS_UBO_COMPLETED_SEED') or n != 1 or COMPLETED.is_symlink():
            raise ValueError('Unexpected existing completed archive')
        import shutil
        shutil.rmtree(COMPLETED)
    identity = completed_identity(os.environ['CIRCLE_SHA1'], args)
    identity.update(recipe=RECIPE, patch=PATCH, apk_sha256=receipt['apk_sha256'],
                    reseed_exact_baseline=reseed_baseline_identity())
    with checkpoint('Archiving the completed build for future runs.'):
        slice_state.save(out,COMPLETED,identity,'compiled_apk',WORK)
    print('RAWS_COMPLETED_CHECKPOINT_ARCHIVED='+os.environ['CIRCLE_SHA1'],flush=True)


def already_done():
    n=slice_index()
    if n == 1:
        return False
    # A preceding job may have halted because an even earlier job built the APK.
    for i in range(n-1,0,-1):
        folder=HANDOFF/f'stage-{i}'
        if (folder/'receipt.json').is_file():
            receipt=slice_state.receipt_at(folder,slice_identity(i))
            if receipt['status']=='done':
                return True
            if i != n-1:
                raise ValueError('Immediate prior slice lost its handoff')
            return False
    raise ValueError('No prior slice receipt')


def check_recovery_receipt(receipt):
    payload = ro.full.D.valid(receipt)
    plan = payload['plan']
    base = plan['base']
    if (receipt['id'] != RECOVERY_RECEIPT
            or payload['source'] != RECOVERY_SOURCE
            or payload['workflow'] != RECOVERY_WORKFLOW or payload['pipeline'] != 1980
            or payload.get('apk_verified') is not True or payload.get('apk_sha256') != ro.OLD_APK
            or plan['layers'] or plan['head'] != RECOVERY_BASE or base['id'] != RECOVERY_BASE
            or base['manifest_sha256'] != RECOVERY_MANIFEST_SHA):
        raise ValueError('Only the exact, verified #1980 final archive is admitted')


def select():
    receipt = ro.FINAL/'receipt.json'
    if receipt.is_symlink() or not receipt.is_file() or file_sha(receipt) != RECOVERY_RECEIPT_SHA:
        raise ValueError('Exact verified RawS #1980 receipt is unavailable')
    d = ro.full.D
    check_recovery_receipt(d.c.read(receipt))
    raw_proof = d.c.read(ro.FINAL/'archived-apk-proof.json')
    if raw_proof.get('sha256') != ro.OLD_APK or not raw_proof.get('bytes', 0):
        raise ValueError('Archived APK receipt missing or not valid')
    d.HEAD = receipt
    d.select(precheck=True)


def check_pins(src, field):
    for name, entry in json.loads((KIT/'pins.json').read_text()).items():
        p=safe_path(src,name)
        actual=file_sha(p) if p.is_file() else None
        if actual != entry[field]:
            raise ValueError(f'uBlock patch {field} mismatch: {name}')


def apply_next_ui(src):
    manifest = json.loads((KIT/'next-ui-pins.json').read_text())
    if manifest['producer'] != SOURCE_OVERLAY_PRODUCER:
        raise ValueError('Invalid UI producer')
    for name, pins in manifest['paths'].items():
        preimage = safe_path(src, name)
        actual = file_sha(preimage) if preimage.is_file() else None
        if preimage.is_symlink() or (actual is None and preimage.exists()):
            raise ValueError('Invalid UI patch preimage kind: '+name)
        if actual != pins['before']:
            raise ValueError('UI patch preimage mismatch: '+name)
    for patch in manifest['patches']:
        source = KIT/patch['name']
        if file_sha(source) != patch['sha256']:
            raise ValueError('UI patch digest mismatch: '+patch['name'])
        git(src,'apply','--check',str(source))
        git(src,'apply','--whitespace=error',str(source))
    for name, pins in manifest['paths'].items():
        if file_sha(safe_path(src, name)) != pins['after']:
            raise ValueError('UI patch postimage mismatch: '+name)


def apply_phone_ui_followups(src):
    source = KIT/'phone-ui-followups.json'
    if file_sha(source) != FOLLOWUPS:
        raise ValueError('Wrong reviewed phone UI follow-up manifest')
    manifest = json.loads(source.read_text())
    for name, pins in manifest['paths'].items():
        path = safe_path(src, name)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('Phone UI follow-up unexpected source kind: '+name)
        actual = file_sha(path) if path.is_file() else None
        if actual not in pins['before']:
            raise ValueError('Phone UI follow-up source mismatch: '+name)
    for entry in manifest['patches']:
        patch = KIT/entry['name']
        if file_sha(patch) != entry['sha256']:
            raise ValueError('Phone UI follow-up patch mismatch: '+entry['name'])
        git(src,'apply','--check','--whitespace=error',str(patch))
        git(src,'apply','--whitespace=error',str(patch))
    for name, pins in manifest['paths'].items():
        if 'after' in pins and file_sha(safe_path(src, name)) not in pins['after']:
            raise ValueError('Phone UI follow-up result mismatch: '+name)


def is_single_remote_compile_interruption(returncode, log):
    """Qualify only the isolated remote transport or missing-input failures."""
    if returncode != 1 or len(re.findall(r'^FAILED: ', log, re.M)) != 1:
        return False
    if re.search(r'^.*(?:fatal error:|(?<!rpc )error:|^stderr:)', log, re.M):
        return False
    signature = (
        r'(?P<action>[a-f0-9]{64}/[0-9]+) no-fallback: rpc error: code = NotFound '
        r'desc = receive execution update: rpc error: code = Unavailable desc = '
        r'PubSub channel "monitoredPubSub/taskStatusStream/[^"\n]+" disappeared$'
    )
    action = re.findall(r'^err: remote-exec ' + signature, log, re.M)
    summary = re.findall(r'^\S+ Infra failure: ' + signature, log, re.M)
    if len(action) == 1 and action == summary:
        return True
    missing_input = (
        r'([a-f0-9]{64}/[0-9]+ failed: rpc error: code = FailedPrecondition '
        r'desc = download inputs: (?:could not fetch inputs|could not get input tree): Digest hash:"[a-f0-9]{64}"'
        r' +size_bytes:[0-9]+ not found)$'
    )
    action = re.findall(r'^err: remote-exec ' + missing_input, log, re.M)
    summary = re.findall(r'^ 1 steps failed: remote-exec ' + missing_input, log, re.M)
    return len(action) == 1 and action == summary


def checkpoint_compile_slice(out, target, n, log_name):
    if single_stage():
        raise ValueError('Single-stage budget expired before a verified APK: '+log_name)
    if n == LAST:
        raise ValueError('Final isolated slice expired before a verified APK')
    log = (ART/log_name).read_text()
    summaries = re.findall(r'Build Failure: \d+ done, (\d+) failed, (\d+) remaining', log)
    if not summaries or summaries[-1][0] != '0' or int(summaries[-1][1]) <= 0:
        raise ValueError('Cannot prove a clean time limit interruption: '+log_name)
    with checkpoint('The time slice ended cleanly; the next job will resume. No APK yet.'):
        slice_state.save(out,target,slice_identity(n),'slice_expired',WORK)
    print(f'SAVED_EXPERIMENT_SLICE={n} phase={log_name}',flush=True)


def compile_apk():
    d=ro.full.D
    from ci_restore_probe import validate_restore
    selected=d.c.read(d.STATE/'selected.json')
    check_recovery_receipt(selected)
    validate_restore(selected,d.c.read(d.STATE/'restored-proof.json'))
    if file_sha(WORK/'src/out/RawSandium/apks/ChromePublic.apk') != ro.OLD_APK:
        raise ValueError('Wrong baseline APK')
    ready=d.c.read(WORK/'source-ready.json')
    if not ready.get('ready') or ready.get('lock_sha256') != file_sha(ROOT/'upstream.lock.json'):
        raise ValueError('Wrong baseline source receipt')
    src=WORK/'src'
    depot=WORK/'depot_tools'
    ART.mkdir(exist_ok=True)
    if file_sha(KIT/'sandium_bundle/apply_reviewed_patch.py') != 'cdd18a9a95478e0551101d182f9975a05dec5f071bb6e9712b36fa60041d763b':
        raise ValueError('Wrong reviewed bundle input: apply_reviewed_patch.py')
    if file_sha(KIT/'sandium_bundle/bundled-ubo.patch') != 'acea2c56f6927d373aa58eba5dbf0e74891ffdfb1ff5852067f90e0cb1d8c4c5':
        raise ValueError('Wrong reviewed bundle input: bundled-ubo.patch')
    if file_sha(KIT/'sandium_bundle/check_bundle.py') != 'cc8323f35bc7f4e42bb44ba568b5ff1e382fe4cc0bceb13bbd6cef3db468c9ff':
        raise ValueError('Wrong reviewed bundle input: check_bundle.py')
    if file_sha(KIT/'sandium_bundle/fetch_reviewed_ubo.py') != '09e367623e57b80aab41875d052f57e8ac33309644980a1e00f6ba9741a44ac8':
        raise ValueError('Wrong reviewed bundle input: fetch_reviewed_ubo.py')
    if file_sha(KIT/'sandium_bundle/manifest.json') != '4ae3f8df1190a6d82485d3cf978422297ed6301890e8499936e72bb2014c2293':
        raise ValueError('Wrong reviewed bundle input: manifest.json')
    if file_sha(KIT/'sandium_bundle/payload/LICENSE-uBlock-Origin.txt') != 'e73d33841f942fa73aa5a63d4a6399cc39a29564db1dbca0915485842fcb236d':
        raise ValueError('Wrong reviewed bundle input: payload/LICENSE-uBlock-Origin.txt')
    if file_sha(KIT/'sandium_bundle/payload/NOTICE-uBlock-Origin.txt') != '0ad7d999b0443d963c783d2df54aa428fdf217336b5d325ad296d17d017fe843':
        raise ValueError('Wrong reviewed bundle input: payload/NOTICE-uBlock-Origin.txt')
    if file_sha(KIT/'sandium_bundle/prepare_asset.py') != '1b184ef3a183d9218ead2ca40fd14ea0d03a1be3288a3d78240cdb5a3eafdd22':
        raise ValueError('Wrong reviewed bundle input: prepare_asset.py')
    if file_sha(KIT/'sandium_bundle/reviewed-release.json') != '0ecabb70a7772ee8367ccdbd6c0be32dc0017e6eb0a7dff3911e7f6288ef067d':
        raise ValueError('Wrong reviewed bundle input: reviewed-release.json')
    if file_sha(KIT/'sandium_bundle/verify_bundled_apk.py') != '2103d5be615b6a9528c5c17a1a90e8f05c1d6ff7c8eb5b369a5f9884d716c987':
        raise ValueError('Wrong reviewed bundle input: verify_bundled_apk.py')
    bundle_kit = KIT/'sandium_bundle'
    bundle_cache = ROOT/'.sandium-bundle-staging'
    bundle_cache.mkdir(exist_ok=True)
    resolved_crx = Path(subprocess.check_output(
        [sys.executable, str(bundle_kit/'fetch_reviewed_ubo.py'), str(bundle_cache)],
        text=True, timeout=180).strip())
    if (resolved_crx.parent != bundle_cache.resolve()
            or not resolved_crx.is_file() or resolved_crx.is_symlink()):
        raise ValueError('Unexpected bundled uBlock input path')
    resolved_beta=Path(subprocess.check_output([
        sys.executable,'-B',str(ubo_beta_stage_path()),'--kit',str(KIT),
        '--stable-crx',str(resolved_crx),'--beta-crx',
        str(bundle_cache.resolve()/'uBlock0_1.78.3b2.chromium.crx'),'--fetch-beta'],
        text=True,timeout=180).strip())
    if (resolved_beta.parent!=bundle_cache.resolve() or resolved_beta.is_symlink()
            or not resolved_beta.is_file() or file_sha(resolved_beta)!=UBO_BETA_CRX):
        raise ValueError('Unexpected exact beta input path')
    feature=ro.active_feature()
    data=lock()
    if git(depot,'rev-parse','HEAD') != data['depot_tools']['revision']:
        raise ValueError('Wrong depot_tools revision')
    stage_engine()
    from restore_only_port1442 import prepare_stage
    prepare_stage(ROOT/'.raws-staged-engine',feature)
    fast_verify = ROOT/'tools/ci_baseline_parallel.py'
    if fast_verify.is_symlink() or file_sha(fast_verify) != 'bca6ac2f5463facf344580a812c6d977c468d4066168330f19ecc534bf6f5423':
        raise ValueError('Wrong reviewed RawS cold-restore verifier')
    from ci_baseline_parallel import verify as verify_cold_restore
    feature.apply(src, data, baseline_verifier=verify_cold_restore)
    check_pins(src,'before')
    git(src,'apply','--check',str(KIT/'pinned-ubo.patch'))
    # #1980 is independently verified above; never consume an old candidate output.
    dedicated_out=src/OUTPUT.parent
    if dedicated_out.exists() or dedicated_out.is_symlink():
        raise ValueError('Fresh reseed requires absent dedicated candidate output before preparation')
    args=desktop_prepare(src,(ROOT/'ci/args.gn').read_bytes(),apply=True)
    git(src,'apply','--whitespace=error',str(KIT/'pinned-ubo.patch'))
    check_pins(src,'after')
    feature_pins=json.loads((KIT/'inputs.json').read_text())['paths']
    for name,pins in feature_pins.items():
        if file_sha(safe_path(src,name)) != pins['after']:
            raise ValueError('Wrong Afterbird postimage: '+name)
    apply_next_ui(src)
    apply_phone_ui_followups(src)
    # Match the reviewed phone UI preimage before the full-row extension tap patch.
    apply_no_pause_candidate(src, 'stage_lazy_extension_permissions_page.py',
                             'b37ab381d0e785668e5200cdd3ac11daa578f458e16fb837166eefa28a81b494')
    # Exact, ordered successor patch set; fail before compile if anything is missing.
    for name, digest in (
        ('raws-welcome-ublock-one-row.patch', 'deac9e5ef2095e308a1682f31441f661b17f6f233f76c9dd7ec8f023c8b9bf74'),
        ('raws-blank-home-native-paste.patch', '9c8805965583015783dd7023e60d54207f911e2a22c581ff177fa05e5fc57c1e'),
        ('raws-fullscreen-skip-quiet-native-controls.patch', 'e42afef92222ea19710d924631b0f0e52bc62b4e2738edda32340d762edb27dd'),
        ('raws-top-toolbar-glide-and-home-shortcuts.patch', '4b528be042b888b2cdaec61d2168617b09ebe601268b3a3ef63f1324d87cd46a'),
        ('raws-home-wallpaper-light-mode.patch', '8c1c8bf3ef2e000c375bd10d95413d1b1bf165c7a258451d0dfdd2e3b38b5c4c'),
        ('raws-pinned-shortcut-icon-after-history-delete.patch', 'a90460db72f8e0645a222dcad92c2ab880e6115bf5e8821d579f8ed9ec2653bf'),
        ('raws-fullscreen-center-tap-toggle.patch', '9caa89aafc845716b3a338cdf8dad6280a95bedd06e1f0c7b0ecf87366424732'),
        ('raws-paused-fullscreen-video-exit-tip.patch', '8659f2b3a54dc76a0f6aed8bc56c4e83bd7824f40d34ef332f02f25b28896095'),
        ('raws-fullscreen-event-driven-exit-tip.patch', 'eca7b008d9c2d8c0024ec21669f0c655e214683942edb4c346e9131cb8e315a5'),
        ('raws-drag-seek-position-and-duration.patch', 'b6c16afad08898b179aecea7deb14d2f8fab158c27fde47cbc5de323469ce5ab'),
        ('raws-frosted-blue-video-chrome.patch', '871e824f9eb8a2b66694bf1deca1f95a330e6b598aab0fa5d1d395a999509300'),
        ('raws-thumb-only-level-indicators.patch', '3ffbe6fa0fe02ba941fec4842657f40d4c2ba79ee2d9f29a7156ad7c1c82e9a3'),
        ('raws-home-grid-remeasure.patch', '4869a22fe630792856dbb476dd0f1f6c028ae5d530ec3f792c02512253dd6ff1'),
        ('raws-lens-four-section-sheet.patch', 'c64d45122d47b64246e1d08d9164356813ab60180d473404f89b2c41ea9bb6c5'),
        ('raws-fullscreen-tap-controls-and-level-icons.patch', '4450d57f5cd2dcb18e017d2104910b8d8d56d611797011faf7688cac67963bdb'),
        ('raws-lens-unobtrusive-color-picker.patch', 'ecf764c5913ef2a690156fd6bcc1bc2a093fdd90e7118fe3f40a131215321f78'),
        ('raws-hide-accessibility-zoom-duplicate.patch', 'bca9f8183f4b2d1f77a7abfaddcb36cf712d7f29a9be6b449dd5f7b7789733e0'),
        ('raws-lens-compact-expand.patch', 'c1b3cf9bad9527c8f07e8ff8390e857155c97c1d0f4f1e18f28491ca14a3192c'),
        ('raws-welcome-background-filter-refresh.patch', 'e3490a2367b806c07563635024b7254ef5ed5dedd86ef7781397cde3591188a4'),
        ('raws-native-ad-block-off-default.patch', '36550c170794da8f28b586098100e247f273e4c9a3bf0f28e89f42496f828a4c'),
        ('raws-menu-lens-swipe.patch', 'e4d35d2d0ebf228827723638a6db107e7c90d6f44ace4f2ef5fb7a7065efd813'),
        ('raws-lens-save-label.patch', 'f424021e63062d832e3f1af18a92a3a834c088e9a96b3101852079443fbab871'),
        ('raws-all-menu-reorder.patch', 'abdaf0e164f82b49272763f4bdadc4dbcc622f9c0a0e95bf3f5314d662ee08ef'),
        ('raws-menu-lens-swipe-down.patch', 'fde6fdd4bb901e51b7ca13fbf25983c1ef01e8e85798de808ccaf8962bc90f45'),
        ('raws-menu-edit-vertical.patch', 'b6922b7afd7d1b694e4bb3f8e4216d0ddd13e680c071ad3baf4a610b4bc1ee43'),
        ('raws-steady-webpage-back.patch', 'f67f3e894811bd12b53ddd6e1dbaf258ea86525db3a6686629526db418cdd6d7'),
        ('raws-pinned-shortcut-read-saved-icon-first.patch', '4af9349dc81f600826398af81c87274cfdc954583c47adf05fc375459c0cbf88'),
    ):
        patch = KIT/name
        if file_sha(patch) != digest:
            raise ValueError('Mismatched reviewed successor patch: '+name)
        git(src,'apply','--check','--whitespace=error',str(patch))
        git(src,'apply','--whitespace=error',str(patch))
    for filename, digest in (
        ('organize_settings_and_menu.py', '622e53a4e1e7e5ab3d585e1622a573d247998c14069696a97fbec8b7ffcdf9bf'),
        ('wallpaper_preview_home.py', 'd0c8b55e5b7f767c4aaeb09954cb205598a2668e4627d8ff507e3149c980866a'),
    ):
        if file_sha(KIT/filename) != digest:
            raise ValueError('Mismatched reviewed UI staging source: '+filename)
    from organize_settings_and_menu import stage as stage_reviewed_settings
    from wallpaper_preview_home import FEED, PREVIEW, feed, preview
    stage_reviewed_settings(src)
    for name, transform in [(FEED, feed), (PREVIEW, preview)]:
        target = safe_path(src,name)
        target.write_text(transform(target.read_text()))
    for name, digest in (
        ('raws-extension-full-row-tap.patch', 'b72eddbecdd73069c950a0a23e2586519959d209dea5807f02b66da5b754e915'),
        ('raws-android-google-autofill.patch', '6402df397a9764c79bf6bf0a378de1363257ae1a4e1c04a17e2d5a798abca750'),
        ('raws-home-default-shortcuts-and-desktop.patch', '807de31a41b186e75d665989cbeb0c76d0ee3d423e277251b2c410575136ce77'),
    ):
        patch = KIT/name
        if file_sha(patch) != digest:
            raise ValueError('Mismatched reviewed combined patch: '+name)
        git(src,'apply','--check','--whitespace=error',str(patch))
        git(src,'apply','--whitespace=error',str(patch))
    for name, digest in (
        ('stage_home_icon_durability.py', '2853de62038eab937c34adb639d8913ac441ce02efd4ebbac6583b6a3aa87461'),
        ('stage_permanent_web_store_home.py', '3568a52f4abb828e4f69bfe84b5209d6c645457d851ad2d32d0a8b263fb2f198'),
        ('stage_1627_live_ui.py', '3a773812829b15baffb4a1804a6e95984815881ced267deaa9b142de4a6406bf'),
        ('stage_home_shortcut_gn.py', '035b85ea25b2f8ba725c7ca822330acc2629c7a20f1c741a8f0b2bad87aa4dc4'),
        ('stage_open_links.py', '4ac9390347ac5717185dd104bc90f52872c26fd4c13e9fedaaf34137f5d5dd82'),
        ('stage_autofill_settings.py', '945110b243f4ca77bd4f543b1ab2217df52fbc5c945f8bc02d29af5b5ec24f6d'),
        ('stage_lens_header.py', '64ded2171df4a50e6a3ccc58db09b5dfbf47060354091900c15e810c834f2f0e'),
        ('stage_movable_element_picker.py', '9986c9a6f64fb1a818e740a5c396c61b7a3e282aaf0705dd6825977ed0941249'),
        ('stage_compact_sheet_dismiss.py', '050b08181b8df8136cda2e3817cc49bfce4010937b346c11f096cdc5e3454df6'),
        ('stage_menu_lens_boxes.py', 'b9ca99dbeeb5fe3dfb52d1b65c5aba3ab30205e3a3229d7f6035bea3953b28e2'),
        ('stage_ubo_filter_preset.py', '58ea3119c4159331bee66599490d5fb5dd3278b3eac295df6353f908af8bd004'),
        ('stage_autofill_display.py', '85ac4325f44e2a7636f1e495153b7eff568973bd83bd6c3aa71881b00db38b21'),
        ('stage_autofill_provider_activation.py', '3b8cb3ecc61ee9077e102d54364d47ec984385d98bed3c4573ece041787d1cf4'),
        ('stage_autofill_fresh_profile_default.py', 'a819d5682fc0a966d116aff4335443fa66a7bc9be04da431816d7e7aa9a94836'),
        ('stage_extension_control_swap.py', '84f7ae72443e0278501d0f6301eadb678257219725a86ca79feb4699cbddc39c'),
        ('stage_native_home_hub_toolbar.py', 'faf6e6a9999820d6c8849185982b259466048fc2bd5d6f6669d77358c54e2749'),
        ('stage_home_favicon_render_handoff.py', '66d416fd13206c87bf8e477778c41995f05140468a44a7d53dfb1caa8c13d39a'),
        ('stage_home_shortcut_tiles.py', 'd7d449fe5ffff0f1a5e566961fb289b8adac96d6bdcc2bd8e658d1d304cfa21a'),
        ('stage_home_search_backing.py', '732598ede05a05d9fff15a1279f7763f1dbc37ba0afa1038df99b4a85cc7170d'),
        ('stage_home_search_cover.py', '6f026ef0c9f11a32222b332e96d148a044d454f215f8943e04821b125d1480dc'),
        ('stage_native_home_hub_scene.py', '1ccabf262ca61959ae7660332e16d11bbb237bcbd145ac71a3da5ed3ac019b66'),
        ('stage_fast_lane.py', '23e1fe70d7817940a2d4a4af52b0a83d8593e3e374d25260607b77d87055f5c5'),
        ('stage_home_default_grid.py', '0dd6479ab9b40062002a0a7ab2edf36ea295972837cd45c6fc0b3d565ac24683'),
        ('sandium-ubo-filter-preset.json', 'be6f2243c4bf97a0e15b073ce0064a95b3b7a4db642b4ab1be433ec89a15a683'),
        ('stage_welcome_ublock_recommended.py', '0c5d9dc6202b1ded2fc98ed1619c67f9394fea9a778205c144354c4e5ed8769f'),
        ('stage_welcome_start_browsing.py', 'd3936a2bf39e042abd833d75f067bdb33fc842fb6f6afa10beaad2faefe86d07'),
        ('stage_welcome_lens_cards.py', 'd39721313494e38b5f0fb37a78db947d73554c9d9a7538222f0c77d92f345ea8'),
        ('stage_welcome_live_theme.py', 'a92b3742ce1247d2569c8ee3645fe6213a7a745c2232c353153eeae0de7786ab'),
        ('stage_fullscreen_sound.py', '01c2cee230c618c9ba1407dd8f6e6db868f42ec07714d025791ac98358feaeaf'),
        ('stage_fullscreen_live_levels.py', '0de0ebd40f59379bcd49f3c7fd4992cf49224ab1a17317fe480f566a9f17b15f'),
        ('stage_video_seek_sensitivity.py', 'e10b55b5bd2ef3f4f65614a0a5370a2a7a3e0901e71265e5dfab653f7648a245'),
        ('stage_home_status_wallpaper.py', 'f35fa75c2cf45a584de1412dd09db1b97b927d7c13bb37532acf1aae6875d858'),
        ('stage_flat_sandium_autofill.py', '46916a3fd94e249f1dbed634251ebb324fb4478ac3f6282ded91890cb06c85bb'),
        ('flat-sandium-autofill-pins.json', '026476fc421d2709484bb28d9ddb7f7952f1e8a27c3d2bf0f175fc1cd6023c3a'),
        ('stage_bare78_adapted.py', '872761ed79e3bd2c9d777e7626e8da5833efa2c458e9c494494567c6444aea55'),
        ('stage_bare78_external.py', '4d4e12bad18d844c30a2089720417cfaa8ddbf6df8bb11402c4fe7587f8a5407'),
        ('stage_bare78_first_tier.py', 'e2aad9218b33300656436c81f44ddd7f01c769c2bdd204105a67b7fa8aa4ff12'),
        ('stage_bare_phone_fling_default.py', '70d37e414ce395982da740f09eb714cb4f75853886c54974a8c5c9929ce3838d'),
        ('stage_interactive_android_deadline.py', 'e66b6dc1c354325ace133431ca6fb483e1d12747ca98ddbaf837807c8576c34f'),
        ('stage_home_tab_bar_continuity.py', 'facd0f071331143ea065913d87acac279fb30d9f96d500de8d8fd0188ee1fbab'),
        ('stage_native_home_hub_flat_owner.py', 'b6e520d0c924edd5793a1e0049edd3c5cdc85ed7677806c7f7d136eeaa45699f'),
        ('stage_ui_interruptible_motion.py', 'dc4b44b484517a3b6da97b94145dbc4f1fca044ac771e54aa422d547465b5193'),
        ('stage_menu_header_grey.py', 'd62653414168fb4dd5b4158bab62881564667f05e75b905dc4ddc37bf29e8808'),
        ('stage_back_scroll_recovery.py', 'bcbe55cfce1f1f213ddd05c421b56127aa04f675f706796176d35f8983b5f933'),
        ('stage_back_1662_followup.py', '996d9acab78f14cc1fcaa1ee17df899620db3b566a54f17f4480535f245aa7b7'),
        ('stage_background_logo_artwork.py', '336236b3166202cfac6358e2573f1c0ea90411d3d979cbcf902e257bde2ba6b4'),
        ('stage_css_logo_1662_followup.py', 'd55c9f5dc524e9cfa4673dcb93be1a6b970c3b9c13d890696eccd66f3ed4fdf5'),
        ('stage_publisher_masthead_artwork.py', '095c23af6b042cb05b4a032d3053e826b735ac881707ed29d9a5a632f077c01c'),
        ('stage_color_picker_artwork_handoff.py', 'd6f6102c0a2cc19aadea81800ed135f48c563ca843b7e788bb53fb34ee475250'),
        ('stage_ubo_toggle_bridge.py', '4b04b7929e3ca15ad743658f62e8753d34db574a06bf9592cfc6aaa7d70fa4a0'),
        ('stage_pinned_ubo_1774.py', 'cfba59dca35dcc2e48d29f194a316e24cf0e529278d7a32a493466deb2145e56'),
        ('stage_ubo_first_run_prompt.py', '1f268d3c0872ccd2ac23e29aff55dae5f8aa4a590814e00056ec3e72eb11285f'),
        ('stage_back_swap_outgoing_recovery.py', '6e0409053c258198a9bef23e45236bcfc04b24b1a4ef848daaf4a804594b11f8'),
        ('stage_native_home_hub_live_owner_1671.py', '5dbe881cd80eef090b50998c5c235c3d26360ee5e8cae3d08962249e0c6a45a4'),
        ('stage_css_logo_zoom_bounds.py', 'cf070855f3573618eed53c3c85f8668914591eac768b8c366029a64db72f6909'),
        ('stage_compact_lens_color_native_1671.py', 'be32efe37fdfc56efc5f59d34ad423895a577e127bdc84d80e3448ef1ea1645a'),
        ('stage_compact_lens_color_picker.py', '500abc4dd18d62dc6d97c6793ac59c1a7bdd3ca3dcc2cb5f76e554d7c0ff3c92'),
        ('stage_bundled_ubo_toggle_ui.py', '620638caaed30ce738a6486c5a13a0a2c814c85e558206bc47d72182a0dfd3b5'),
        ('stage_ubo_first_run_ui.py', '68ed46724c447c1652c15f5eadb2addb09f0c2f1d8346622a59f6b32a748a545'),
        ('stage_lens_saved_color_reset.py', 'ca8d8352f38f1d4decca4ee909e6ac428af10179e512c90447c4aaab8da6d862'),
    ):
        if file_sha(KIT/name) != digest:
            raise ValueError('Mismatched reviewed combined stager: '+name)
    from stage_home_shortcut_gn import stage as stage_home_gn
    from stage_1627_live_ui import stage as stage_live_ui
    from stage_permanent_web_store_home import stage as stage_web_store
    from stage_home_icon_durability import stage as stage_home_icons
    from stage_open_links import stage as stage_app_links
    from stage_autofill_settings import stage as stage_autofill
    from stage_lens_header import stage as stage_lens_header
    from stage_movable_element_picker import stage as stage_movable_picker
    from stage_compact_sheet_dismiss import stage as stage_compact_dismiss
    from stage_menu_lens_boxes import stage as stage_menu_boxes
    from stage_ubo_filter_preset import stage as stage_ubo_preset
    from stage_welcome_ublock_recommended import stage as stage_welcome_ubo
    from stage_welcome_start_browsing import stage as stage_start_browsing
    from stage_welcome_lens_cards import stage as stage_welcome_lens
    from stage_welcome_live_theme import stage as stage_welcome_live_theme
    from stage_fullscreen_sound import stage as stage_fullscreen_sound
    from stage_fullscreen_live_levels import stage as stage_fullscreen_live_levels
    from stage_video_seek_sensitivity import stage as stage_video_seek_sensitivity
    from stage_home_status_wallpaper import stage as stage_home_status_wallpaper
    from stage_flat_sandium_autofill import stage as stage_flat_autofill
    from stage_bare78_adapted import stage as stage_bare78_adapted
    from stage_bare78_external import stage as stage_bare78_external
    from stage_bare78_first_tier import stage as stage_bare78_first_tier
    from stage_bare_phone_fling_default import stage as stage_bare_phone_fling_default
    from stage_interactive_android_deadline import stage as stage_interactive_android_deadline
    from stage_home_tab_bar_continuity import stage as stage_home_tab_bar_continuity
    from stage_native_home_hub_flat_owner import stage as stage_native_home_hub_flat_owner
    from stage_ui_interruptible_motion import stage as stage_ui_motion
    from stage_menu_header_grey import stage as stage_menu_header_grey
    from stage_back_scroll_recovery import stage as stage_back_scroll_recovery
    from stage_back_1662_followup import stage as stage_back_1662_followup
    from stage_background_logo_artwork import stage as stage_background_logo_artwork
    from stage_css_logo_1662_followup import stage as stage_css_logo_1662_followup
    from stage_publisher_masthead_artwork import stage as stage_publisher_masthead_artwork
    from stage_color_picker_artwork_handoff import stage as stage_color_picker_artwork_handoff
    from stage_ubo_toggle_bridge import stage as stage_ubo_toggle_bridge
    from stage_pinned_ubo_1774 import stage as stage_pinned_ubo_1774
    from stage_ubo_first_run_prompt import stage as stage_ubo_first_run_prompt
    from stage_back_swap_outgoing_recovery import stage as stage_back_swap_outgoing_recovery
    from stage_native_home_hub_live_owner_1671 import stage as stage_native_home_hub_live_owner_1671
    from stage_css_logo_zoom_bounds import stage as stage_css_logo_zoom_bounds
    from stage_compact_lens_color_native_1671 import stage as stage_compact_lens_color_native_1671
    from stage_compact_lens_color_picker import stage as stage_compact_lens_color_picker
    from stage_bundled_ubo_toggle_ui import stage as stage_bundled_ubo_toggle_ui
    from stage_ubo_first_run_ui import stage as stage_ubo_first_run_ui
    from stage_lens_saved_color_reset import stage as stage_lens_saved_color_reset
    from stage_autofill_display import stage as stage_provider_display
    from stage_autofill_provider_activation import stage as stage_autofill_provider_activation
    from stage_autofill_fresh_profile_default import stage as stage_autofill_fresh_profile_default
    from stage_extension_control_swap import stage as stage_extension_controls
    from stage_native_home_hub_toolbar import stage as stage_home_hub
    from stage_home_favicon_render_handoff import stage as stage_icon_handoff
    from stage_fast_lane import stage as stage_fast_lane
    from stage_home_shortcut_tiles import stage as stage_shortcut_tiles
    from stage_home_search_backing import stage as stage_search_backing
    from stage_home_search_cover import stage as stage_search_cover
    from stage_native_home_hub_scene import stage as stage_hub_scene
    from stage_home_default_grid import stage as stage_home_default_grid
    stage_home_gn(src)
    stage_live_ui(src)
    stage_home_hub(src)
    stage_extension_controls(src)
    stage_web_store(src)
    stage_home_default_grid(src)
    stage_home_icons(src)
    stage_icon_handoff(src)
    stage_welcome_ubo(src)
    stage_start_browsing(src)
    stage_welcome_lens(src)
    stage_welcome_live_theme(src)
    stage_fullscreen_sound(src)
    stage_fullscreen_live_levels(src)
    stage_video_seek_sensitivity(src)
    apply_no_pause_candidate(src, 'stage_video_center_tap.py', '59be973a757436458aa0c2c919f1a7ed047070d49e8909b46decbb063ddb2a01')
    apply_no_pause_candidate(src, 'stage_video_center_height.py', '907ee73053940ade87045a662046fb1c97ce2da020cf9083d634ed20b446add9')
    apply_no_pause_candidate(src, 'stage_hide_unseekable_timeline.py', 'da4bd325c1638240d8eca9e90ec58c20e3c677c5b440d1f47541779e05ba7b1b')
    stage_bare_phone_fling_default(src)
    stage_interactive_android_deadline(src)
    stage_app_links(src)
    stage_bare78_external(src)
    stage_autofill(src)
    stage_provider_display(src)
    stage_autofill_provider_activation(src)
    stage_autofill_fresh_profile_default(src)
    stage_lens_header(src)
    stage_movable_picker(src)
    stage_menu_boxes(src)
    stage_compact_dismiss(src)
    apply_no_pause_candidate(src, 'stage_menu_skip_overwritten_geometry.py',
                             'aeecd27b3dbf99d2480c06428b7f641be45f7fd9d7137c65947d399b2881b63b')
    print('SANDIUM_MENU_REDUNDANT_GEOMETRY_SKIPPED', flush=True)
    stage_ubo_preset(src, KIT/'sandium-ubo-filter-preset.json')
    stage_ubo_toggle_bridge(src)
    stage_pinned_ubo_1774(src)
    stage_ubo_first_run_prompt(src)
    stage_shortcut_tiles(src)
    stage_search_backing(src)
    stage_search_cover(src)
    stage_fast_lane(src)
    stage_hub_scene(src)
    stage_home_tab_bar_continuity(src)
    stage_native_home_hub_flat_owner(src)
    stage_native_home_hub_live_owner_1671(src)
    stage_ui_motion(src)
    stage_menu_header_grey(src)
    stage_back_scroll_recovery(src)
    stage_back_1662_followup(src)
    stage_back_swap_outgoing_recovery(src)
    stage_background_logo_artwork(src)
    stage_css_logo_1662_followup(src)
    stage_publisher_masthead_artwork(src)
    stage_color_picker_artwork_handoff(src)
    stage_css_logo_zoom_bounds(src)
    # Use the final Blink logo-paint postimage, after both follow-up stages.
    apply_no_pause_candidate(src, 'stage_dark_page_panels.py',
                             '388e6c1ef7deefbde788f8ed0a4b228d864bdb91cbfcc158462d6cd473f86608')
    apply_no_pause_candidate(src, 'stage_bounded_non_google_dark_palette.py',
                             '640aaf3aef8f6b64ca913fa2031fbcba3422e1d098bee8893acb108c17c80c33')
    apply_no_pause_candidate(src, 'stage_fixed_logo_color_filter.py',
                             '8852d822d45700007b468c81ec9d93fc3c2391e0470077a9a40b39dbe8e85bf3')
    apply_no_pause_candidate(src, 'stage_tinted_logo_ink.py',
                             '1dc117ddb541e1ed4e7c5bb71f2259143ee19ea8d2c134e12e2d1bf55c64e5aa')
    apply_no_pause_candidate(src, 'stage_brand_prototype.py',
                             '3f50ce3513975988f1cddc7c3f0b9e0a1b026dd3be57107a64d0c3cac1f73187')
    apply_no_pause_candidate(src, 'stage_sandium_positioned_masthead_translation.py',
                             '2c3299d6e145cf588aae38d4c65c0bc596b7357f036c0b8f7dd4cc5bdce984dd')
    apply_no_pause_candidate(src, 'stage_topbar_logo_admission.py',
                             '6893c205032bd119bb73702824414027cc701a5bec9025f8f61a26a8e7eb8381')
    apply_no_pause_candidate(src, 'stage_topbar_logo_layout_zoom.py',
                             '71ae80724ff8c5aa822db51fd0d68fae47bf183457f4ef85741cfb61b2d33418')
    apply_no_pause_candidate(src, 'stage_forced_text_softening.py',
                             '93fd83f45745f7cdc8ec9242315a981f00d214b701f9314bfc9a6f426796b117')
    stage_compact_lens_color_native_1671(src)
    stage_compact_lens_color_picker(src)
    stage_bundled_ubo_toggle_ui(src)
    stage_ubo_first_run_ui(src)
    stage_lens_saved_color_reset(src)
    stage_bare78_first_tier(src)
    stage_bare78_adapted(src)
    stage_flat_autofill(src)
    apply_no_pause_candidate(src, 'stage_lazy_unused_cobrowse_views.py',
                             'b5c673bd20e8750c266ecf1888d0772de2652f3d5c1531d7f531b6a77ee6570e')
    pwa_patch = KIT/'raws-m158-pwa-video-lifecycle.patch'
    pwa = safe_path(src, 'chrome/android/java/src/org/chromium/chrome/browser/customtabs/'
                         'BaseCustomTabActivity.java')
    if (file_sha(pwa_patch) != '1227a94b126bd5c20be746d5fa608a17697db0f4e939905916a2d2230569458a'
            or file_sha(pwa) != '405dc027f043242d1b3a1d0a016952825055f2d4041a308670697c14c146ac33'):
        raise ValueError('Unexpected PWA fullscreen controller source')
    git(src,'apply','--check','--whitespace=error',str(pwa_patch))
    git(src,'apply','--whitespace=error',str(pwa_patch))
    if file_sha(pwa) != 'e05e7e68320de5ad63fd63f3264d0f7550c4f24ca8bae10e9f016c807b3d4794':
        raise ValueError('Unexpected PWA fullscreen controller result')
    # Replace only the finished default drawable, after the immutable overlay is verified.
    # The existing renderer still gives custom colors/images priority over this resource.
    wallpaper = safe_path(src, 'chrome/android/java/res/drawable-nodpi/raws_home_wallpaper.webp')
    default_art = KIT/'sandium-default-home-wallpaper.webp'
    if (default_art.is_symlink()
            or file_sha(default_art) != '7d5efcb930d7064b5ccdf7aa9be1cba85c4b974658fbd66921446068419b5a95'
            or file_sha(wallpaper) != 'c4a3f16fc676e3202b68064dc5e526cec3d2985f513c44ddc202395dca03514f'):
        raise ValueError('Unexpected Sandium default Home wallpaper asset')
    wallpaper_bytes = default_art.read_bytes()
    # Pin the bitmap's actual lossless WebP header to the Java decoder contract.
    if (len(wallpaper_bytes) < 25 or wallpaper_bytes[:4] != b'RIFF'
            or wallpaper_bytes[8:16] != b'WEBPVP8L' or wallpaper_bytes[20] != 0x2f):
        raise ValueError('Unexpected default Home wallpaper encoding')
    size_bits = int.from_bytes(wallpaper_bytes[21:25], 'little')
    if ((size_bits & 0x3fff) + 1, ((size_bits >> 14) & 0x3fff) + 1) != (640, 1136):
        raise ValueError('Default Home wallpaper does not match the decoder dimensions')
    # Keep the Java decoder's shape contract paired with the dimension-pinned new artwork.
    home_feed = safe_path(src, FEED)
    home_feed_java = home_feed.read_text()
    old_dimensions = ('    private static final int RAWS_HOME_WALLPAPER_WIDTH = 822;\n'
                      '    private static final int RAWS_HOME_WALLPAPER_HEIGHT = 1914;\n')
    new_dimensions = ('    private static final int RAWS_HOME_WALLPAPER_WIDTH = 640;\n'
                      '    private static final int RAWS_HOME_WALLPAPER_HEIGHT = 1136;\n')
    if home_feed_java.count(old_dimensions) != 1:
        raise ValueError('Unexpected default Home wallpaper decoder dimensions')
    home_feed.write_text(home_feed_java.replace(old_dimensions, new_dimensions, 1))
    wallpaper.write_bytes(wallpaper_bytes)
    stage_home_status_wallpaper(src)
    if file_sha(KIT/'sandium-combined-followup.json') != '0b7542e4a3fc1406c19807f3aaca67826a5cbacec477f306c01608ee063f78fa':
        raise ValueError('Mismatched successor CI file: sandium-combined-followup.json')
    if file_sha(KIT/'sandium-combined-followup.patch') != 'e5b827e9ac7babecab26093c8e8c2e98ce481f71c34b67d51e85d3affe6adf74':
        raise ValueError('Mismatched successor CI file: sandium-combined-followup.patch')
    stage_sandium_combined_followup(src)
    apply_no_pause_candidate(src, 'stage_pill_fullscreen_play.py', 'e08bd4addfee6b2d6682f326d231eb941f09f41c56ddb08e041bed77d8b6dcf5')
    apply_no_pause_candidate(src, 'stage_pill_inline_preview_orientation.py', 'db017b2a1b9ed84675e92bb0da5a3ae31e97876e94f01562c8e98cba33b68749')
    apply_no_pause_candidate(src, 'stage_pill_failed_media.py', '9872631c82e645c39f7a238e1cb66f11e36aa0173ee320d310ae1eccd4781bc3')
    apply_no_pause_candidate(src, 'stage_lens_mode_scope.py', '3f98bd27768e12be7204614c3097be1323ad0177d711db015e3d2ed644666cd4')
    manifest_path = KIT/'sandium-next-visual-layers.json'
    if file_sha(manifest_path) != 'b0b58193f38ae93986a67335b90a7213aef7225f4f63133a045022fa7985f982':
        raise ValueError('Visual follow-up manifest hash mismatch')
    for layer in json.loads(manifest_path.read_text()):
        patch = KIT/layer['patch']
        target_source = safe_path(src, layer['path'])
        if (patch.is_symlink() or file_sha(patch) != layer['patch_sha256']
                or target_source.is_symlink() or file_sha(target_source) != layer['before']):
            raise ValueError('Visual follow-up preimage mismatch: '+layer['path'])
        git(src, 'apply', '--check', '--whitespace=error', str(patch))
        git(src, 'apply', '--whitespace=error', str(patch))
        if file_sha(target_source) != layer['after']:
            raise ValueError('Visual follow-up postimage mismatch: '+layer['path'])
    if file_sha(KIT/'stage_repick_label.py') != '628fed6e4b9018cca13fbb717d209fba1d13079c079067de4d09daa47b2fbb49':
        raise ValueError('Repick resource stage hash mismatch')
    from stage_repick_label import transform as add_repick_label
    lens_strings = safe_path(src, 'chrome/android/java/res/values/raws_lens_strings.xml')
    lens_strings.write_text(add_repick_label(lens_strings.read_text()))
    if file_sha(KIT/'sandium_classic_final/classic-final.patch') != '115db649ddc6da0fb30e2d77004c4f53add279fb52c87dcc369ffee11dd61c6d':
        raise ValueError('Wrong reviewed Classic-removal input: classic-final.patch')
    if file_sha(KIT/'sandium_classic_final/manifest.json') != '4f8b38fc2317f7db550d4094b21c09d7b121a524ad9e5283f45ed5141a96e1ae':
        raise ValueError('Wrong reviewed Classic-removal input: manifest.json')
    if file_sha(KIT/'sandium_classic_final/apply_reviewed_patch.py') != 'cdd18a9a95478e0551101d182f9975a05dec5f071bb6e9712b36fa60041d763b':
        raise ValueError('Wrong reviewed Classic-removal input: apply_reviewed_patch.py')
    subprocess.run([sys.executable, str(KIT/'sandium_classic_final/apply_reviewed_patch.py'), str(src),
                    str(KIT/'sandium_classic_final/classic-final.patch'),
                    str(KIT/'sandium_classic_final/manifest.json')], check=True)
    apply_no_pause_candidate(src, 'stage_close_all_home.py', '66576bc4640185aad42d6b14868ea728f16ffd27ccb6f6d1d2cb45b87ba0b274')
    apply_no_pause_candidate(src, 'stage_close_all_one_tap.py', '5fd5e6af37ed9426a870397b4bbc87dda97da8d819af8399fd10f8c85566596b')
    if file_sha(KIT/'sandium_settings_icons/stage.py') != '5b5cba2098762160ee124802a0e11ea315a99bd26e947be640c94da2811134f0':
        raise ValueError('Wrong reviewed stage input: sandium_settings_icons/stage.py')
    if file_sha(KIT/'sandium_settings_icons/runtime.py') != 'a74c5a73671f00b86bbe95bf69b0098b0ba9fc8a3556994ed1a9beb855431bbb':
        raise ValueError('Wrong reviewed stage input: sandium_settings_icons/runtime.py')
    subprocess.run([sys.executable, str(KIT/'sandium_settings_icons/stage.py'), str(src)], check=True)
    subprocess.run([sys.executable, str(bundle_kit/'apply_reviewed_patch.py'), str(src),
                    str(bundle_kit/'bundled-ubo.patch'), str(bundle_kit/'manifest.json')], check=True)
    if file_sha(KIT/'stage_ubo_runtime_after_1692.py') != 'a71b8ed8332b630225193d22ae7e882255094da6bc9ca94a43432760f9daa4db':
        raise ValueError('Wrong reviewed stage input: stage_ubo_runtime_after_1692.py')
    subprocess.run([sys.executable, str(KIT/'stage_ubo_runtime_after_1692.py'), str(src)], check=True)
    if file_sha(KIT/'stage_welcome_adblock_style.py') != '2eebd061a300eff91714473017a723a2c7e084aff8ae0a863ad18247e81a1f34':
        raise ValueError('Wrong reviewed stage input: stage_welcome_adblock_style.py')
    subprocess.run([sys.executable, str(KIT/'stage_welcome_adblock_style.py'), str(src)], check=True)
    home_patch = KIT/'home-bundled-status-replay.patch'
    home_source = src/'chrome/android/feed/core/java/src/org/chromium/chrome/browser/feed/FeedSurfaceCoordinator.java'
    if file_sha(home_patch) != '934782c78b905673bb1e4d097f77259bfe18c190cdd77f9b3e22c6af74a19956' or file_sha(home_source) != 'a177a14834c8a2a92d65895fc3088f90a97bb61e0169a40944bff3eef1b72e16':
        raise ValueError('Wrong reviewed bundled Home transparency input')
    for flags in (['--check'], []):
        subprocess.run(['git', 'apply', '--whitespace=error', *flags, str(home_patch)],
                       cwd=src, check=True)
    if file_sha(home_source) != '1015efbe2fa1484392c90747739cee099577a25015af5886f3f68671ba932602':
        raise ValueError('Wrong reviewed bundled Home transparency output')
    if file_sha(KIT/'stage_icon_colors.py') != 'c797d73b77d731f6ada1f2f028267a680b03b64e2d401a420f2f8ae38165bdf8':
        raise ValueError('Wrong reviewed stage input: stage_icon_colors.py')
    subprocess.run([sys.executable, str(KIT/'stage_icon_colors.py'), str(src)], check=True)
    if file_sha(KIT/'stage_welcome_countdown_hint.py') != '20e25c492e85e1123ab7dad4830c4cad689f0c8a726d5c4f890c203c302a6754':
        raise ValueError('Wrong reviewed stage input: stage_welcome_countdown_hint.py')
    subprocess.run([sys.executable, str(KIT/'stage_welcome_countdown_hint.py'), str(src)], check=True)
    apply_no_pause_candidate(src, 'stage_welcome_restart_timing.py', 'fb422710c62ae191bd8efe654158616bf8715d1e3f13661fadab56f16b3ec316')
    if file_sha(KIT/'stage_flat_menu_edit.py') != '84e9e1dd950de3f51320421ff43be43920318d774b56def9f0b9b4912d47c1dc':
        raise ValueError('Wrong reviewed stage input: stage_flat_menu_edit.py')
    subprocess.run([sys.executable, str(KIT/'stage_flat_menu_edit.py'), str(src)], check=True)
    for name, digest in (
        ('stage_dns_row_icons.py', 'cb1736c0b178c950b77436b65e1f555e64986e6c593c6f5be817f8f8399b2e13'),
        ('custom_toolbar/action_catalog.json', '08fd91d17f0b8768e16e7b0afc3f6d7b8fd9a49e39f6df87bfd11e705906ad9c'),
        ('custom_toolbar/glyphs.java.in', 'f8b481161fc89472dcbb601a089f89954150c3a0078af7d271c25a7b1f44c0de'),
        ('custom_toolbar/settings.java.in', '2af1416670fc510500b8744eb93e98561cb2e4175436804b14364a1eb78505f7'),
        ('custom_toolbar/stage_customize_toolbar.py', '8402852c12e1aa13f822d78137194aceb67dcde68db37d0005ddfb919197cecc'),
        ('custom_toolbar/toolbar.java.in', '867b259474eb55f6937fef20bca8650b27ed12e5c242d521138c0b71736ef260'),
    ):
        if file_sha(KIT/name) != digest:
            raise ValueError('Wrong reviewed toolbar and DNS input: '+name)
    for stage in ('stage_dns_row_icons.py', 'custom_toolbar/stage_customize_toolbar.py'):
        subprocess.run([sys.executable, str(KIT/stage), str(src)], check=True)
    apply_no_pause_candidate(src, 'stage_toolbar_navigation_settings.py', '01335a7a2df6e3272981a55e323a06a12fe90893032ca04c82a9127b929b42e9')
    print('SANDIUM_CUSTOM_TOOLBAR_AND_DNS_STAGED', flush=True)
    apply_no_pause_candidate(src, 'stage_remove_lens_global_ubo.py', '6b5528bbf74dc2d14c9689922a2ad10490e258a241a4dc8c6fdb51c5d792411e')
    apply_no_pause_candidate(src, 'stage_lens_tile_typography.py', '6ab4e1693dff912b656d230f383b75e39dfb54714e978612001c28a5d91a8515')
    apply_no_pause_candidate(src, 'stage_lens_scrim_motion.py', 'e2d923741f1bff4d8826c5132f298f70ba4603c98c94e906b01f314fb8a9fb49')
    apply_no_pause_candidate(src, 'stage_lens_corner_surface.py',
                             'f0eba93ebfb548e17827c450d971cd136807fceabb9048cc1fe045a42692b47e')
    apply_no_pause_candidate(src, 'stage_menu_page_dim.py',
                             '05350a01e5c29bd2268fc790b546e33fc2fa23888c894099429db0e74bd189e1')
    apply_no_pause_candidate(src, 'stage_save_page_pdf.py', '7eaa406d5b42d02f4594f36aa3ba07c7739fc24e81853e83477d9e34607be0c3')
    apply_no_pause_candidate(src, 'stage_menu_glide_compact_motion.py',
                             '9af39ef2955ff770dff1cab414851ebed5ac1902e33e725c50c67ce8d72780d4')
    apply_no_pause_candidate(src, 'stage_pdf_flat_menu.py', '83c7267b8982ed5c8a4fd94e9dcbdc132075e239e083c9e60afe94ba27e6ad64')
    apply_no_pause_candidate(src, 'clear-open-tabs-on-exit.patch', 'cc9668bebe897fabe511974e5376598dcebbb912b871890b276d8188368c12a5')
    apply_no_pause_candidate(src, 'tab-close-undo-default-off.patch', '444c5c0a51a770f63f4d2f04141e548d26112b61b17100bcc7566692924b24b4')
    if file_sha(KIT/'next_no_pause/tab_switcher_grip/activity.java.in') != '165ffc0d2849ed4f36022e6cf5c03925bff2bca5406a5bb40fe575989f5d03e1':
        raise ValueError('Wrong reviewed Tabs grip template: activity.java.in')
    if file_sha(KIT/'next_no_pause/tab_switcher_grip/settings.java.in') != 'b1e38abe785861774be3dd41979d23851e940d38721c033fc08c0c22cbaafe08':
        raise ValueError('Wrong reviewed Tabs grip template: settings.java.in')
    apply_no_pause_candidate(src, 'tab_switcher_grip/stage_tab_switcher_grip.py', 'f426c9fd4f70c63cccf40f844132d3a11f38645a99f1b1f44b51c78a309f3191')
    apply_no_pause_candidate(src, 'stage_grip_home_and_flash.py', '968891c5719437184c543a0d3a20f496241764057f6cf9332aa23cf021dc7002')
    apply_no_pause_candidate(src, 'stage_toolbar_button_group.py', '45bc1ee8b2b6a744f6887dd6e212e222ac26c448eaa6cbb23a0505099f06eb0a')
    apply_no_pause_candidate(src, 'stage_webpage_text_icon.py', '12589c1e88def3c291d9bb3666ec77622971913a4effb1af57d62c79fb0d2aeb')
    apply_no_pause_candidate(src, 'stage_grip_position_slider.py', '553ac8cb9bde0b6563c5c7d24db011f5ea80686195d4b8c28f10266f25b9c9bd')
    apply_no_pause_candidate(src, 'stage_toolbar_buttons_page.py', '85bb54c10bc28ef6cbab26e579669be7f74cb7b6c50f09192d6886f9960f5370')
    apply_no_pause_candidate(src, 'stage_url_swipe_no_edit.py', 'e093bddf155d005c2936acfccb41b4b4ce3cc5aea7b183a12086655bc8e74e49')
    apply_no_pause_candidate(src, 'stage_wider_grip_touch.py', 'ff8dc048b28b0b2cb9443d97095bcfac766059794b320271fc7e426218de43bc')
    apply_no_pause_candidate(src, 'stage_frosted_blur_steps.py', '6e9840d1881c34514352ba5c759b9276fa54789f0125d5b1d5f7e24bfcbb4c28')
    apply_no_pause_candidate(src, 'stage_frosted_compact_settle.py', 'c38bf7b81e82434837926a94b1c3c3d39818c90d648a2ddaa633dbe998a9aee8')
    apply_no_pause_candidate(src, 'stage_frosted_runtime_contrast.py',
                             'f64dd7d37ac2111e32b117396097887ef6dc706718dc8b8b420b6ba0eabfb42e')
    apply_no_pause_candidate(src, 'stage_webpage_text_defaults.py', '55e6795deea0ddf3b40e0e79daa92c285a0bf5ffb46da3ac5b0fa80d2bff2774')
    apply_no_pause_candidate(src, 'stage_sandium_auto_typography.py', '2d11ffd271fed4e5b5a12bd701968c0c03c74ac02eaa98a0020f3655b49fe4d3')
    apply_no_pause_candidate(src, 'stage_google_search_dark_palette.py',
                             '4d4c239b18519220c0b98e050673385a80bcca559682cd921afe9e5922fe3346')
    apply_no_pause_candidate(src, 'stage_sandium_keyboard_soft_black.py',
                             '4db5f8b537655c1f09f219799cec927b871d4a9f0793fbbda695c1f91d7d2c99')
    apply_no_pause_candidate(src, 'stage_chrome_brand_audit.py', '9058713f57f34d59ca8511c2eda74d977bc60820f4ee7ba328dc8f640dbc0e4e')
    subprocess.run([sys.executable, str(bundle_kit/'prepare_asset.py'), str(src), str(resolved_crx)],
                   check=True, timeout=180)
    print('SANDIUM_VISUAL_LAYERS_STAGED', flush=True)
    apply_no_pause_candidate(src, 'stage_dark_canvas_experiment.py',
                             '2cd5f5dfd14d467198bf3f1fb4cfaf71a1d89cf5a324b9cbde4c7d42cea3c87b')
    apply_no_pause_candidate(src, 'stage_startup_frame_trace.py', '2d2aee6ff3d486862cf744b788618d6af77b67a6259001855747b94b7f1322c4')
    apply_no_pause_candidate(src, 'stage_first_frame_demand_trace.py', '4d4cd15b23a2a2764c576ece4da886f4e62a2819bf040ac7f12d46fae5dac476')
    apply_no_pause_candidate(src, 'stage_find_toolbar_touch_inset.py', '08a537d6e4607f20b5a6366d8d1c756d330cdb61257a84597d2d38b53ab86ffa')
    apply_no_pause_candidate(src, 'stage_android_root_frame_handoff_trace.py', 'e13261a5865722fafcc194f14814525895b8edcb9285f3075a0a1be78c3ed3d9')
    apply_no_pause_candidate(src, 'stage_defer_stub_autofill.py', 'a94e8fdeecbf658f31440434ee73d55938c4979f622459018ca8845bf917d6e3')
    apply_no_pause_candidate(src, 'stage_startup_java_boundaries.py', '8e3cd8b69a9fc4b9b7f51696fca71b0d7eb05de211814cdf5ed63c67d086ac25')
    apply_no_pause_candidate(src, 'stage_cold_main_tasks.py', '0048958eb28acc3038a326a441fd810f15a7624da8bcbe3864f791fce831e04a')
    apply_no_pause_candidate(src, 'stage_cold_annotated_tasks.py', 'f3d4535562a153158e5eef3a3479d7949c9b45074827c6954144cb22f6000c9a')
    apply_no_pause_candidate(src, 'stage_startup_owner_trace.py', '9871231610ad4240f5e5f36551ed0eb834b4a772dd6f14ef1ea28c19a8d484e8')
    apply_no_pause_candidate(src, 'stage_ubo_readiness_trace.py', '4366e390f966f9368e709804fa8ad08000aac736a7dabbcdc82eb83c8cf92b63')
    apply_no_pause_candidate(src, 'stage_mojo_frame_owner.py', 'fdf3672df5df669beaf4a14a5980ffebe28c557449721f2df49dcba177a41429')
    apply_no_pause_candidate(src, 'stage_cold_direct_viz_prewarm.py', 'f8c15b897151208cfd93b697b7899ff02f76b99e3330816b48310b37f4a654c1')
    apply_no_pause_candidate(src, 'stage_pre_traversal_atrace.py', 'dacfa25c55da52dd1659bbc987dae8a07917072deff2a42804066031b28a604b')
    apply_no_pause_candidate(src, 'stage_ubo_storage_queue_trace.py', '352381d03fa98d29d399fd63cddcb7f70485af7177bfd88bf7da553c7ada31b3')
    apply_no_pause_candidate(src, 'stage_primary_page_lifecycle_trace.py',
                             '4f88ed1e9647d3d6d1b64c89bda4c689e3873b879b69b98447c60fbe6ad39c95')
    apply_no_pause_candidate(src, 'stage_first_draw_owner.py',
                             'bf570628805fc51a6c64fa5881e227966379350329898789fb860d6ae25b19cc')
    apply_no_pause_candidate(src, 'stage_ubo_queue_owner.py',
                             '4f620dd6334e173d664be6edc3e39534c294b64c306cc6f3a3c3964ee6de2bd8')
    apply_no_pause_candidate(src, 'stage_ubo_defer_unused_quota_accounting.py',
                             '03e17f34cbfc3313f3a16c8c28c42f2e3da39ca664d8415f9c96ab9777ef8b18')
    for rel, sha in (
        ('chevron-tabs-gesture/chevron.java.in',
         '80576e10d8331d44766fd18f943fd51d1f1085afe03f72b06746d79eba021339'),
        ('chevron-swipe-settings/demo.java.in',
         '0af837710e54eb3329c0c9917b4c18922c7221907ae9dfe42547b404cc33f10b'),
    ):
        template = KIT/'next_no_pause'/rel
        if template.is_symlink() or file_sha(template) != sha:
            raise ValueError('Wrong reviewed Chevron template: '+rel)
    apply_no_pause_candidate(src, 'chevron-tabs-gesture/stage_chevron_tabs.py',
                             '6943da72372babfa1e2956dbd21a829533ee5b8db68cd64dabb7c70a1cbff9e6')
    apply_no_pause_candidate(src, 'chevron-swipe-settings/stage_chevron_swipe_settings.py',
                             '29749b555fabb19601bcc5f7cd47dd7d8cff56590b2c02374b228a2173946701')
    # QA-only runtime A/B; leave the Chromium feature disabled by default.
    apply_no_pause_candidate(src, 'stage_android_gpu_invitation_ab.py',
                             'ffb71cc07a3ad1d204d464d6d5071741752c582eff8be252ffe027dbbad9c98d')
    # QA-only ManualBeginFrame exposure: upstream default remains disabled.
    apply_no_pause_candidate(src, 'stage_android_manual_begin_frame_ab.py',
                             MANUAL_BEGIN_FRAME_QA_STAGE_SHA256)
    # Only the exact local benchmark URL activates this one-draw A/B.
    waitskip = KIT/'next_no_pause'/'waitskip.java.in'
    if waitskip.is_symlink() or file_sha(waitskip) != '46bc2f4e38d9b36ff005fadb4a234fe9ce455396eb63fb3e0e877cc50ff8f0b4':
        raise ValueError('Wrong reviewed startup wait-skip QA snippet')
    apply_no_pause_candidate(src, 'stage_waitskip_qa.py',
                             '9432f885ca01ed77b77b903e9f80995cdf03a524f7172953c6709b731b44aae7')
    apply_no_pause_candidate(src, 'stage_network_error_toolbar.py',
                             'd0097f0176d1516c8e84a4d9e095424b34c850ffd3578af568c6d8345e10f2c0')
    apply_no_pause_candidate(src, 'stage_chevron_hitbox_and_release.py',
                             '6ae2ac01452ce323c9e71470c5e59a83e2ea408cdf8a8969f8f363881e7076e1')
    apply_no_pause_candidate(src, 'stage_chevron_navigation.py',
                             'fe2e54a917cd5d65c04edc4e9876e47ff589998b1c16248e4a94ed2a59450c37')
    apply_no_pause_candidate(src, 'stage_subtle_navigation_haptics.py',
                             'ef203d19c3210089b0739d09ab1eeb30c9fb1b41304c8e649f5898a636d60067')
    apply_no_pause_candidate(src, 'stage_frosted_card_polish.py',
                             FROSTED_CARD_POLISH_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_precommit_deamp.py',
                             '943f01a79b9fbd1af8148a1741bd7e747e71b175c61ac6fb4b6df92106d3d24b')
    apply_no_pause_candidate(src, 'stage_response_deamp.py',
                             'ea0cbdcd4f103c7084536d6a3b2d736efd7b0ff2dcd90464371e83d4a041937e')
    apply_no_pause_candidate(src, 'stage_deamp_empty_source_forward_r1.py',
                             'a3413eeb3a2708a661362cacca15b44e74fde9009cbfe93ecddd9b0237a3d266')
    apply_no_pause_candidate(src, 'stage_deamp_prefix_order.py',
                             'a5c5923d2e807ec542721d7ea35cc976f6ae10df3565f8eb83fd7e673cede335')
    apply_no_pause_candidate(src, 'stage_bare_direct_reveal.py',
                             NAV_BLUR_PRESET_GATE_SHA256)
    # Internal startup attribution only; never changes scheduling or signing.
    trace_kit = KIT/'next_no_pause'
    for name, digest in (
        ('stage_cold_owner_trace_1752.py', 'ec1a5726723899766947aa26c5317e2e02a5cbc41fc2f9ca8b357800068f1db6'),
        ('exact-core-pins.json', '66c980b512ca763f167d06998e1fa1965d8edb4a31cfff0472411940353a65e4'),
        ('stage_cold_ui_trace_1752.py', '2ec9c81652c76d0b37f4590cb139d0c37a29d8c79bee9b6692fcc08981fc6c71'),
    ):
        stage_file = trace_kit/name
        if stage_file.is_symlink() or file_sha(stage_file) != digest:
            raise ValueError('Wrong reviewed Sandium startup trace input: '+name)
    subprocess.run([sys.executable, str(trace_kit/'stage_cold_owner_trace_1752.py'),
                    str(src), '--apply'], check=True)
    apply_no_pause_candidate(src, 'stage_safe_startup_trace_label.py',
                             '6c9be5cca6b833266492d2a4d6ab92ca4807b450d0f4e24211248a49415eac5c')
    subprocess.run([sys.executable, str(trace_kit/'stage_cold_ui_trace_1752.py'),
                    str(src), 'extension', '--apply'], check=True)
    apply_no_pause_candidate(src, 'startup-extension-menu.patch',
                             '06f11a88b377b6c39e6ec37d704a61849790d91ff691fb9963e9412385a1f09a')
    apply_no_pause_candidate(src, 'sandium-warm-trace-retained-native.patch',
                             '1c1fc42c2db6a68541cbeb14008e5e4a342eeda5c86212ad4ee07bca255519e1')
    typography_stage = trace_kit/'stage_native_auto_typography_20_15.py'
    if (typography_stage.is_symlink() or file_sha(typography_stage) !=
            '9d2a4b2cd5aaea7fedd044d94b70e185dea78c1382f0b14b9f7bf9c9eaff3fbb'):
        raise ValueError('Wrong reviewed native typography stage')
    subprocess.run([sys.executable, str(typography_stage), str(src),
                    '--legacy-1766', str(trace_kit/'stage_sandium_auto_typography.py')],
                   check=True, timeout=60)
    print('SANDIUM_NATIVE_AUTO_TYPOGRAPHY_20_16_STAGED', flush=True)
    apply_no_pause_candidate(src, 'stage_sandium_dark_mode_label.py',
                             '0b5971006616556a1763c8fd43694916ef191a49fdd24d30fd73a7733be67eae')
    apply_no_pause_candidate(src, 'stage_muted_silver.py',
                             '1c1a9d0e06d5e8a340c667aeea4162d7fd0930fb746cb82cb1d834ec5fd622fe')
    apply_no_pause_candidate(src, 'stage_inline_wordmark.py',
                             'b11c6af84f793fa1a6cfc3436fa094eb2190c610978377b042d77d163df6ec15')
    apply_no_pause_candidate(src, 'stage_cold_create_owner.py',
                             '8fc663af18b3a438b1e8d74e76044366e33984e8952c52741df890ab094e0999')
    apply_no_pause_candidate(src, 'stage_sandium_disable_ubo_annoyances_default.py',
                             '160264415ad8d560ddf62e3b77ee167a15e0ef0025072569b3ca29780d95f6d9')
    apply_no_pause_candidate(src, 'stage_sandium_combined_effective_paint.py',
                             '7e0cae7d14ea2c702e32545c32827d65d169ee4dc08c89a3b1bba3fd5f6639c6')
    apply_no_pause_candidate(src, MASTHEAD_STAGE, MASTHEAD_STAGE_SHA)
    apply_no_pause_candidate(src, 'stage_force_light_only_pages.py',
                             '84adca1b4af5803bc7db4034dea77ad478395ce145724dca43f2f56ef694b52b')
    apply_no_pause_candidate(src, 'stage_sat_editorial_owner.py',
                             'efd445e8b3dcb46743c887989dc4814e44274f93024bea73af7e7ae6973c6018')
    apply_no_pause_candidate(src, 'stage_sat_matched_sizing_guard.py',
                             'b5f34f44801fb7507e6ea74771d39eae3b68c9e86ffd8a6494bf7e48f269de95')
    apply_no_pause_candidate(src, 'stage_sat_corroborated_article.py',
                             '9ffac723945d6d2bb5a7a5f278d0ed9a27c3f2807d48a0726d49a51ba8370365')
    apply_no_pause_candidate(src, 'stage_sat_outer_article_class_budget.py',
                             '149864baf82d03a6c3e464a0e8911b0ef296029bbc236de179765cdf2625e5dd')
    apply_no_pause_candidate(src, 'stage_sat_editorial_replacement.py',
                             'f22b766da3fb3cc01d9974726c770fea4c969de5aa2adbb4551b2d4503e797c4')
    apply_no_pause_candidate(src, 'stage_sat_split_heading.py',
                             '125b77a83cf0808bdced2b8539bd6482b74cc175de270dd74d81517f4ff3dd91')
    apply_no_pause_candidate(src, 'stage_sat_split_body.py',
                             '7323bcceb620f3d06efa20a3f079e7467fe1f21e230388df39a2f4bfa129f697')
    apply_no_pause_candidate(src, 'stage_sat_compact_prose.py',
                             '4c1949c21a488f853480032cfd3179765cf57bca6f52379f65c63daf7d07973d')
    apply_no_pause_candidate(src, 'stage_sat_live_updates.py',
                             'bf3fb9666a7a74060eb700c7ec345886d1506e63f220133c15084495ee27f400')
    apply_no_pause_candidate(src, 'stage_sat_timed_live.py',
                             '0910c4844b7c9a65382790e94eb9271a535eb82e4bce830e86d7faff6a97f4b6')
    apply_no_pause_candidate(src, 'stage_sat_mixed_text_gate.py',
                             '1161f19af7f6a7cd94da6f81d75e1ad7079cf9982325e22e1a5e5e6b24c3929f')
    apply_no_pause_candidate(src, 'stage_sat_mixed_text_layout.py',
                             '6ed7a69595547fd95a604c756354dfa144392d9b3a48253224df6ea63f6597a1')
    apply_no_pause_candidate(src, 'sat-atomic-trial-r9.patch',
                             '682309dcf0429f6474767c244c166c5cba95271cd60ffeb8b0949cb8af39aeae')
    # Diagnostics only; exact upstream draw predicates and listener are verified by the stager.
    apply_no_pause_candidate(src, 'stage_startup_draw_predicate_trace.py',
                             '5ed171fb22dce253f7be8102c398a7559acf1a501714d135be5cde1107f5b360')
    apply_no_pause_candidate(src, 'stage_startup_initial_role_trace_r3_guarded.py',
                             '924c370d4bb889a10a2527a1dde900ffa44509301b9325f6268aa2d57c55e31e')
    apply_no_pause_candidate(src, 'stage_startup_pref_owner_trace_v2.py',
                             '50c128b6512ee90d4daf64c7b9c1c7e74aaf411bf388d4d2b2567ccb1ff81a54')
    apply_no_pause_candidate(src, 'stage_startup_draw_hint_owner.py',
                             '3ff3af73d7524a269c6c8cad77111d8d03a8a9687f1f783b0e6dccd57a68146d')
    apply_no_pause_candidate(src, 'stage_reviewed_ubo_1780.py',
                             '12c368bb619507a99f049836af54054e54f16410cbc4c5b5e5f1c13e064c847b')
    apply_no_pause_candidate(src, 'stage_ubo_startup_single_navigation.py',
                             UBO_STARTUP_SINGLE_NAVIGATION_STAGE_SHA256)
    stage_archives_h2_qa(src)
    apply_no_pause_candidate(src, 'stage_deamp_ordinary_html_original_pipe_r1.py',
                             'c81bd72b8c1ee7bdecdbf63a10ee317db137e61a9193be057e1f030abcc1e64b')
    apply_no_pause_candidate(src, 'stage_peek_defaults_out_of_line_r2.py',
                             '5ba742fff8e000700a747e210e927c35f590e3381a24cd587af4bd500d85e209')
    apply_no_pause_candidate(src, 'stage_secure_dns_default_automatic_r1.py',
                             SECURE_DNS_DEFAULT_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_he3_first_job_overlap_r1.py',
                             HE3_FIRST_JOB_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_he3_no_quic_route_r1.py',
                             HE3_NO_QUIC_ROUTE_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_navigation_blur_slow_paint_r2.py',
                             NAV_BLUR_SLOW_PAINT_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_sat_main_hydration_rebind_r1.py',
                             SAT_MAIN_HYDRATION_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_sat_legacy_hydration_rebind_r1.py',
                             SAT_LEGACY_HYDRATION_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_sat_scoped_article_schema_r1.py',
                             SAT_SCOPED_SCHEMA_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_sat_scoped_schema_prepaint_retry_r1.py',
                             SAT_SCOPED_PREPAINT_RETRY_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_sat_negative_head_guard.py',
                             SAT_NEGATIVE_HEAD_GUARD_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_sat_unused_editorial_path_guard.py',
                             SAT_UNUSED_EDITORIAL_PATH_GUARD_STAGE_SHA256)
    sat_stage = KIT/'next_no_pause'/SAT_LATE_SCOPE_STAGE
    sat_verifier = KIT/'next_no_pause'/SAT_LATE_SCOPE_VERIFIER
    def check_sat_late_scope_inputs():
        for p, h in ((sat_stage, SAT_LATE_SCOPE_STAGE_SHA256), (sat_verifier, SAT_LATE_SCOPE_VERIFIER_SHA256)):
            if p.is_symlink() or not p.is_file() or file_sha(p) != h:
                raise ValueError('Exact SAT late scope stage/verifier drift')
    check_sat_late_scope_inputs()
    sat_doc = safe_path(src,'third_party/blink/renderer/core/dom/document.cc')
    sat_header = safe_path(src,'third_party/blink/renderer/core/dom/document.h')
    sat_pre_sha, sat_header_sha = file_sha(sat_doc), file_sha(sat_header)
    subprocess.run([sys.executable,'-B',str(sat_stage),str(src),'--check'],check=True)
    if file_sha(sat_doc) != sat_pre_sha or file_sha(sat_header) != sat_header_sha:
        raise ValueError('Read-only SAT late scope check changed source')
    subprocess.run([sys.executable,'-B',str(sat_stage),str(src)],check=True)
    sat_post_sha = file_sha(sat_doc)
    if file_sha(sat_header) != sat_header_sha or sat_pre_sha == sat_post_sha:
        raise ValueError('Missing exact SAT source-only change')
    sat_verify_argv = [sys.executable,'-B',str(sat_verifier),str(src),
                       '--expected-pre',sat_pre_sha,'--expected-post',sat_post_sha,
                       '--expected-header',sat_header_sha]
    sat_source_proof = json.loads(subprocess.check_output(sat_verify_argv,text=True,timeout=120))
    if not valid_sat_late_scope_proof(sat_source_proof):
        raise ValueError('SAT late scope source inverse proof invalid')
    print('SANDIUM_REVIEWED_CANDIDATE_STAGED='+SAT_LATE_SCOPE_STAGE,flush=True)
    apply_no_pause_candidate(src, 'stage_guarded_tab_preconnect.py',
                             GUARDED_TAB_PRECONNECT_STAGE_SHA256, '--enable-default')
    apply_no_pause_candidate(src, 'stage_ubo_defer_unlimited_dict_accounting.py',
                             UBO_DEFER_UNLIMITED_DICT_ACCOUNTING_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_ubo_storage_operation_kind.py',
                             UBO_STORAGE_OPERATION_KIND_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_pinned_ubo_modulepreload.py',
                             PINNED_UBO_MODULEPRELOAD_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_reviewed_ubo_1782_migration.py',
                             REVIEWED_UBO_1782_MIGRATION_STAGE_SHA256, '--crx', str(resolved_crx))
    apply_no_pause_candidate(src, 'stage_deferred_omnibox_prewarm.py', SPEED_OMNIBOX_STAGE_SHA256)
    apply_no_pause_candidate(src, 'stage_omnibox_optional_after_startup_fallback.py',
                             OMNIBOX_OPTIONAL_FALLBACK_STAGE_SHA256)
    if file_sha(safe_path(src, 'chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox/LocationBarCoordinator.java')) != OMNIBOX_OPTIONAL_FALLBACK_SOURCE_SHA256:
        raise ValueError('Wrong optional omnibox source postimage')
    late_preload_stage = KIT/'next_no_pause'/'stage_ubo_late_await_preload.py'
    if late_preload_stage.is_symlink() or not late_preload_stage.is_file() or file_sha(late_preload_stage) != PINNED_UBO_LATE_RESOURCE_PRELOAD_STAGE_SHA256:
        raise ValueError('Wrong reviewed pinned uBO late-awaited resource preload input')
    subprocess.run([sys.executable, str(late_preload_stage), '--src', str(src),
                    '--crx', str(resolved_crx), '--apply'], check=True)
    print('SANDIUM_REVIEWED_CANDIDATE_STAGED=stage_ubo_late_await_preload.py', flush=True)
    # Only exact reviewed stage after late-awaited resources; no extra CRX,
    # graph evaluation, permission, startup gate or release changes.
    frontier_stage = KIT/'next_no_pause'/'stage_ubo_critical_two_parent.py'
    frontier_source = safe_path(src, 'chrome/browser/chrome_content_browser_client.cc')
    if (frontier_stage.is_symlink() or not frontier_stage.is_file()
            or file_sha(frontier_stage) != PINNED_UBO_FRONTIER_STAGE_SHA256
            or file_sha(frontier_source) != PINNED_UBO_FRONTIER_SOURCE_PRE_SHA256):
        raise ValueError('Wrong exact critical-frontier input')
    subprocess.run([sys.executable, str(frontier_stage), '--src', str(src),
                    '--crx', str(resolved_crx), '--check'], check=True)
    subprocess.run([sys.executable, str(frontier_stage), '--src', str(src),
                    '--crx', str(resolved_crx)], check=True)
    if file_sha(frontier_source) != PINNED_UBO_FRONTIER_SOURCE_POST_SHA256:
        raise ValueError('Wrong exact critical-frontier postimage')
    print('SANDIUM_REVIEWED_CANDIDATE_STAGED=stage_ubo_critical_two_parent.py', flush=True)
    for name, digest in (
        ('stage_ubo_numeric_owner_trace.py', UBO_NUMERIC_OWNER_TRACE_STAGE_SHA256),
        ('stage_ubo_numeric_host_owner_trace.py', UBO_NUMERIC_HOST_OWNER_TRACE_STAGE_SHA256),
        ('stage_ubo_exact_asset_idb_trace.py', UBO_EXACT_ASSET_IDB_TRACE_STAGE_SHA256),
        ('stage_ubo_exact_asset_idb_txn_finish.py', UBO_EXACT_ASSET_IDB_TXN_FINISH_STAGE_SHA256),
        ('stage_ubo_idb_private_track_event.py', UBO_PRIVATE_IDB_TRACEEVENT_STAGE_SHA256),
        ('stage_ubo_module_cache_produce_numeric_v2.py', UBO_MODULE_CACHE_PRODUCE_TRACE_STAGE_SHA256),
    ):
        numeric_trace_stage = KIT/'next_no_pause'/name
        if numeric_trace_stage.is_symlink() or not numeric_trace_stage.is_file() or file_sha(numeric_trace_stage) != digest:
            raise ValueError('Wrong reviewed numeric uBO owner trace input: '+name)
        subprocess.run([sys.executable, str(numeric_trace_stage), '--src', str(src)], check=True)
        print('SANDIUM_REVIEWED_CANDIDATE_STAGED='+name, flush=True)
    fence_trace_stage = KIT/'next_no_pause'/'stage_ubo_cache_response_fence.py'
    if fence_trace_stage.is_symlink() or not fence_trace_stage.is_file() or file_sha(fence_trace_stage) != UBO_CACHE_RESPONSE_FENCE_TRACE_STAGE_SHA256:
        raise ValueError('Wrong reviewed private uBO cache response fence input')
    subprocess.run([sys.executable, str(fence_trace_stage), '--src', str(src), '--crx', str(resolved_crx), '--apply'], check=True)
    print('SANDIUM_REVIEWED_CANDIDATE_STAGED='+'stage_ubo_cache_response_fence.py', flush=True)
    apply_no_pause_candidate(src, 'stage_v8_collection_deserialization_fastpath.py',
                             V8_COLLECTION_DESERIALIZATION_STAGE_SHA256)
    if file_sha(safe_path(src, 'v8/src/objects/value-serializer.cc')) != V8_COLLECTION_DESERIALIZATION_SOURCE_SHA256:
        raise ValueError('Unexpected V8 collection source postimage')
    apply_no_pause_candidate(src, 'stage_v8_collection_single_lookup.py',
                             V8_COLLECTION_SINGLE_LOOKUP_STAGE_SHA256)
    if file_sha(safe_path(src, 'v8/src/objects/value-serializer.cc')) != V8_COLLECTION_SINGLE_LOOKUP_SOURCE_SHA256:
        raise ValueError('Unexpected V8 collection single-lookup source postimage')
    # The preceding fence stage has already checked the exact signed CRX graph.
    # Keep that immutable package and registry; stage only three verified .cc.
    if file_sha(resolved_crx) != REVIEWED_UBO_1782_CRX_SHA256:
        raise ValueError('Wrong signed uBO CRX for early-startup numeric diagnostics')
    apply_no_pause_candidate(src, 'stage_ubo_early_startup_numeric.py',
                             UBO_EARLY_STARTUP_NUMERIC_STAGE_SHA256)
    for rel, digest in UBO_EARLY_STARTUP_NUMERIC_SOURCE_SHA256.items():
        if file_sha(safe_path(src, rel)) != digest:
            raise ValueError('Unexpected early-startup diagnostic source postimage: '+rel)
    # Source restored to #1961 + exact native readiness only. Preserve signed CRX and every existing readiness predicate/budget.
    ready_stage = KIT/'next_no_pause'/'stage_ubo_ready_notification_v4.py'
    if (ready_stage.is_symlink() or not ready_stage.is_file()
            or file_sha(ready_stage) != UBO_READY_NOTIFICATION_STAGE_SHA256
            or file_sha(resolved_crx) != REVIEWED_UBO_1782_CRX_SHA256):
        raise ValueError('Wrong exact #1961 Ready notification stage/CRX')
    for rel, digest in UBO_READY_NOTIFICATION_SOURCE_PRE_SHA256.items():
        if file_sha(safe_path(src, rel)) != digest:
            raise ValueError('Wrong exact #1961 Ready notification source preimage: '+rel)
    for action in ('--check', '--apply'):
        subprocess.run([sys.executable, str(ready_stage), '--src', str(src), action], check=True)
    for rel, digest in UBO_READY_NOTIFICATION_SOURCE_POST_SHA256.items():
        if file_sha(safe_path(src, rel)) != digest:
            raise ValueError('Unexpected Ready notification source postimage: '+rel)
    print('SANDIUM_REVIEWED_CANDIDATE_STAGED=stage_ubo_ready_notification_v4.py', flush=True)
    # Seven approved defaults: exact C68 behavior after actual C71 failed
    # native frame comparison. Rejected upstream V8 source is absent. No profile edits.
    for spec in DEFAULTS_STAGES:
        path=KIT/'next_no_pause'/spec['name']
        if path.is_symlink() or not path.is_file() or file_sha(path)!=spec['sha256']:
            raise ValueError('Wrong reviewed defaults stage: '+spec['name'])
        if file_sha(resolved_crx)!=REVIEWED_UBO_1782_CRX_SHA256:
            raise ValueError('Default stage cannot modify signed CRX')
        for name,digest in spec['pre'].items():
            if file_sha(safe_path(src,name))!=digest:
                raise ValueError('Default source preimage drift: '+name)
        substitute={'@SRC@':str(src),'@CRX@':str(resolved_crx)}
        for key in ('check_args','apply_args'):
            subprocess.run([sys.executable,'-B',str(path),*[substitute.get(x,x) for x in spec[key]]],check=True)
            if key=='check_args' and any(file_sha(safe_path(src,name))!=digest for name,digest in spec['pre'].items()):
                raise ValueError('Read-only defaults check wrote source')
        for name,digest in spec['post'].items():
            if file_sha(safe_path(src,name))!=digest:
                raise ValueError('Default source postimage drift: '+name)
        if file_sha(resolved_crx)!=REVIEWED_UBO_1782_CRX_SHA256:
            raise ValueError('Signed CRX changed by defaults stage')
        print('SANDIUM_REVIEWED_CANDIDATE_STAGED='+spec['name'],flush=True)
    # Exact C72 warm-only delta; no settings, Java, defaults, or network changes.
    low_stage = KIT/'next_no_pause'/LOW_REVEAL_STAGE
    if low_stage.is_symlink() or not low_stage.is_file() or file_sha(low_stage) != LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_stage_sha256']:
        raise ValueError('Wrong exact C72 Low reveal stage')
    low_pre = {**LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_source_pre_sha256'], **LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_preset_guards_sha256']}
    low_post = {**LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_source_post_sha256'], **LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_preset_guards_sha256']}
    if any(file_sha(safe_path(src,name))!=h for name,h in low_pre.items()):
        raise ValueError('Exact C72 Low reveal source preimage drift')
    subprocess.run([sys.executable,'-B',str(low_stage),str(src),'--check'],check=True)
    if any(file_sha(safe_path(src,name))!=h for name,h in low_pre.items()):
        raise ValueError('Read-only Low reveal source check wrote bytes')
    subprocess.run([sys.executable,'-B',str(low_stage),str(src)],check=True)
    if any(file_sha(safe_path(src,name))!=h for name,h in low_post.items()):
        raise ValueError('Exact C72 Low reveal source postimage drift')
    print('SANDIUM_REVIEWED_CANDIDATE_STAGED='+LOW_REVEAL_STAGE,flush=True)
    frame_qa_stage=KIT/'next_no_pause'/'stage_android_frame_deadline_qa.py'
    frame_qa_stage_sha='2fc1e56a305c190769c429432bc94b5635e7b4b036a444acd285d4f772e60938'
    frame_qa_post={'chrome/browser/about_flags.cc': '890c30c945022aa110293c293323127112116c0e66a54fa20e482cfcc5aff9dd', 'chrome/browser/flag-metadata.json': '0d3d262a5804a67f4b9afea6fa6a73cf5553583e73b840f28e2dea6cc65e7595'}
    if file_sha(frame_qa_stage)!=frame_qa_stage_sha:
        raise ValueError('Frame-deadline QA stage input drift')
    subprocess.run([sys.executable,'-B',str(frame_qa_stage),str(src),'--check'],check=True)
    subprocess.run([sys.executable,'-B',str(frame_qa_stage),str(src)],check=True)
    if any(file_sha(safe_path(src,k))!=v for k,v in frame_qa_post.items()):
        raise ValueError('Frame-deadline QA source postimage mismatch')
    about_stage=KIT/'next_no_pause'/'stage_about_pipeline_number.py'
    about_verifier=KIT/'next_no_pause'/'verify_about_build_binary_xml.py'
    pipeline_number=os.environ.get('RAWS_PIPELINE_NUMBER','')
    if (not re.fullmatch(r'[1-9][0-9]{0,9}',pipeline_number)
            or file_sha(about_stage) != 'b17f98405369f3ad9837470c4323e7e892994ea0d5ff95533f5894d5e336fec2' or file_sha(about_verifier) != 'cb37adcf8d8c13898ce8b3c36b04a24ff3162a47891ae47fb3e565be648c6fa5'):
        raise ValueError('Exact pipeline number or About stage input invalid')
    subprocess.run([sys.executable,'-B',str(about_stage),'--src',str(src),'--pipeline-number',pipeline_number,'--mode','check'],check=True)
    subprocess.run([sys.executable,'-B',str(about_stage),'--src',str(src),'--pipeline-number',pipeline_number,'--mode','apply'],check=True)
    about_xml_sha=file_sha(safe_path(src,'chrome/android/java/res/xml/about_chrome_preferences.xml'))
    badge_stage=KIT/'next_no_pause'/DEAMP_BADGE_STAGE
    if (badge_stage.is_symlink() or not badge_stage.is_file()
            or file_sha(badge_stage) != DEAMP_BADGE_STAGE_SHA256):
        raise ValueError('Exact owned De-AMP badge stage input drift')
    badge_renderer=safe_path(src,'chrome/renderer/chrome_render_frame_observer.cc')
    badge_browser=safe_path(src,'chrome/browser/chrome_content_browser_client.cc')
    badge_pre_sha,badge_browser_sha=file_sha(badge_renderer),file_sha(badge_browser)
    subprocess.run([sys.executable,'-B',str(badge_stage),str(src),'--check'],check=True)
    if file_sha(badge_renderer)!=badge_pre_sha or file_sha(badge_browser)!=badge_browser_sha:
        raise ValueError('Read-only De-AMP badge stage changed source')
    subprocess.run([sys.executable,'-B',str(badge_stage),str(src)],check=True)
    badge_post_sha=file_sha(badge_renderer)
    if badge_pre_sha==badge_post_sha or file_sha(badge_browser)!=badge_browser_sha:
        raise ValueError('Exact renderer-only De-AMP badge change absent')
    badge_source_proof,badge_old_payload,badge_new_payload=deamp_badge_source_proof(
        src,badge_stage,badge_pre_sha,badge_post_sha,badge_browser_sha)
    print('SANDIUM_REVIEWED_CANDIDATE_STAGED='+DEAMP_BADGE_STAGE,flush=True)
    c81_stable_source=c81_no_diagnostics_source(src)
    c81_apply_facet(src)
    deamp_apply_partial_selfclose(src)
    firefox_ua_apply(src)
    # Historical exact stable CRX gates have all run. Only now replace the
    # generated APK asset and scoped native pin with the independently reviewed
    # publisher-signed beta; do not modify the historical CRX input.
    beta_check=ubo_beta_run(src,resolved_crx,resolved_beta,'check')
    beta_source=ubo_beta_run(src,resolved_crx,resolved_beta,'apply')
    if beta_source!=beta_check or file_sha(resolved_crx)!=REVIEWED_UBO_1782_CRX_SHA256:
        raise ValueError('Unexpected beta source stage or historical stable CRX drift')
    print('SANDIUM_EXACT_UBO_BETA_SOURCE_STAGED='+UBO_BETA_TAG,flush=True)
    crx_picker_apply(src)
    successor_source=successor_apply(src,resolved_beta)
    print('SANDIUM_HE3_COOKIE_EXACT_SOURCE_STAGED',flush=True)
    print('REVIEWED_COMBINED_POST_1617_STAGED', flush=True)
    import shutil
    shutil.copyfile(KIT/'LICENSE-Bare-extensions',ART/'LICENSE-Bare-extensions.txt')
    if (src/OUTPUT).read_bytes() != args:
        raise ValueError('Unexpected experimental build args')
    if hashlib.sha256(args).hexdigest() != SPEED_OMNIBOX_DIAGNOSTIC_ARGS_SHA256:
        raise ValueError('Candidate GN args differ from the exact diagnostic')
    env=dict(os.environ, PATH=str(depot)+os.pathsep+os.environ['PATH'], DEPOT_TOOLS_UPDATE='0')
    install_experiment_host_and_hooks(env)
    env=bootstrap_depot(depot,data['depot_tools']['revision'],env,ART,1)
    art_inputs = stage_derived_art_profile(src)
    env,_=configure(src,depot,env)
    out=(src/OUTPUT).parent
    n=slice_index()
    short_candidate=single_stage()
    if n>1:
        previous=HANDOFF/f'stage-{n-1}'
        proof=slice_state.receipt_at(previous,slice_identity(n-1))
        slice_state.restore(out,previous,proof,args,WORK)
        print(f'RESTORED_EXPERIMENT_SLICE={n-1}',flush=True)
    else:
        # Explicit #1980 baseline-only bootstrap. No #1776 receipt is fabricated.
        if COMPLETED.exists() or COMPLETED.is_symlink():
            raise ValueError('Unexpected completed archive in baseline-only reseed')
        if out.is_symlink() or not out.is_dir() or sorted(p.name for p in out.iterdir()) != ['args.gn']:
            raise ValueError('Fresh reseed output must contain only exact generated args.gn')
        if (out/'args.gn').is_symlink() or (out/'args.gn').read_bytes() != args:
            raise ValueError('Fresh reseed output args mismatch')
        print('RAWS_EXACT_1980_BASELINE_RESEED_NO_COMPLETED_INPUT='+RECOVERY_RECEIPT,flush=True)
    orderfile_inputs = stage_public_orderfile(src, out, args)
    run_logged(['timeout','--kill-after=30s','5m',str(depot/'gn'),'gen',str(out),
                '--fail-on-unused-args'],ART/'gn.log',phase='ubo-gn',cwd=src,env=env,check=True)
    run_logged(['timeout','--kill-after=10s','4m',sys.executable,
                str(reviewed_public_orderfile_stage()), str(src),
                '--verify-gn', str(depot/'gn'), '--out', str(out)],
               ART/'public-arm64-orderfile-gn.log',phase='public-arm64-orderfile-gn',
               cwd=src,env=env,check=True)
    if (out/'args.gn').read_bytes() != args:
        raise ValueError('Native orderfile GN verification changed restored args')
    target=HANDOFF/f'stage-{n}'
    preflight_done=out/'.raws-toolbar-preflight-checkout'
    checkout=os.environ['CIRCLE_SHA1']
    if n == 1:
        # The older seed cannot satisfy this workflow's focused compile gate.
        preflight_done.unlink(missing_ok=True)
    if preflight_done.is_symlink() or (preflight_done.exists() and (
            not preflight_done.is_file() or preflight_done.read_text() != checkout+'\n')):
        raise ValueError('Unexpected focused compile proof')
    started=d.c.read(d.STATE/'job-start.json')['epoch']
    def compile_budget():
        return int(3300-(time.time()-started)-(250 if short_candidate else 850))

    remote_retry_used = False

    def run_remote_slice(targets, log_stem, phase, cap, *, fast_test_apk=False):
        nonlocal remote_retry_used
        budget = min(cap, compile_budget())
        if budget < 120:
            raise ValueError('Insufficient remote compile budget')
        log_name = log_stem + '.log'
        metrics_name = ('toolbar-preflight-metrics.json'
                        if log_stem == 'toolbar-preflight' else 'metrics.json')
        result = run_logged(
            candidate_remote_command(out, str(ART/metrics_name), targets[0], budget,
                           fast_test_apk=fast_test_apk) + targets[1:],
            ART/log_name, phase=phase, cwd=src, env=env)
        if not remote_retry_used and result.returncode == 1 and is_single_remote_compile_interruption(
                result.returncode, (ART/log_name).read_text()):
            retry_budget = min(cap, compile_budget())
            if retry_budget >= 120:
                remote_retry_used = True
                print('RAWS_REMOTE_COMPILE_RETRY=1 phase='+phase, flush=True)
                log_name = log_stem + '-remote-retry.log'
                retry_metrics = metrics_name.removesuffix('.json') + '-remote-retry.json'
                result = run_logged(
                    candidate_remote_command(out, str(ART/retry_metrics), targets[0], retry_budget,
                                   fast_test_apk=fast_test_apk) + targets[1:],
                    ART/log_name, phase=phase+'-remote-retry', cwd=src, env=env)
        return result, log_name
    toolbar_targets = [
        'chrome/browser/ui/android/toolbar:core_java__compile_java',
        'chrome/android:chrome_java__compile_java',
        'chrome/browser/ui/android/extensions:extensions',
        'chrome/browser/resources/extensions:lint_ts',
        'chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/extensions:java__compile_java',
        'obj/chrome/browser/core/chrome_content_browser_client_navigation_throttles.o',
        'obj/chrome/browser/android/android/web_contents_factory.o',
        'obj/chrome/browser/extensions/extensions/developer_private_functions.o',
        # Compile both production implementers of the media skip interface.
        'obj/third_party/blink/renderer/core/core/html_media_element.o',
        'obj/third_party/blink/renderer/core/core/sandium_element_colors.o',
        # Cover the native appearance edits on the actual Android graph.
        'obj/chrome/browser/core/chrome_content_browser_client.o',
        'obj/content/public/browser/browser_sources/content_browser_client.o',
        'obj/chrome/renderer/renderer/chrome_content_renderer_client.o',
        DEAMP_BADGE_OBJECT,
        C81_FACET_OBJECT,
        'obj/third_party/blink/renderer/core/core_hot/document.o',
        'obj/third_party/blink/renderer/core/core_hot/style_resolver.o',
        'obj/third_party/blink/renderer/core/core/image_painter.o',
        'obj/third_party/blink/renderer/core/exported/exported/web_document.o',
        # Check the Android-native startup trace surface before packaging.
        'base:base_java',
        'obj/base/base/task_annotator.o',
        'obj/components/viz/service/service/display_scheduler.o',
        'obj/content/browser/browser/web_contents_impl.o',
        # Explicit production object; the staged regression unit is not a test-run claim.
        LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_native_compile_target'],
        'obj/third_party/blink/renderer/core/core/style_engine.o',
        'obj/third_party/blink/renderer/core/core/box_painter_base.o',
        'obj/third_party/blink/renderer/core/core/view_painter.o',
        'obj/third_party/blink/renderer/core/core/svg_root_painter.o',
        'obj/third_party/blink/renderer/core/core/svg_shape_painter.o',
        'obj/third_party/blink/renderer/core/core/svg_image_painter.o',
        'obj/third_party/blink/renderer/core/core/text_fragment_painter.o',
        'obj/third_party/blink/renderer/core/core/text_painter.o',
        'obj/third_party/blink/renderer/modules/webaudio/webaudio/audio_context.o',
        *(owner[0] for owner in SUCCESSOR_NATIVE_OWNERS.values()),
    ]
    if not short_candidate and not preflight_done.is_file():
        # Full mode can checkpoint the focused gate separately.
        preflight, preflight_log = run_remote_slice(
            toolbar_targets, 'toolbar-preflight', 'raws-toolbar-preflight', 1020)
        if preflight.returncode == 124:
            checkpoint_compile_slice(out,target,n,preflight_log)
            return
        preflight.check_returncode()
        successor_native_owners(src,out,successor_source)
        preflight_done.write_text(checkout+'\n')
        print('RAWS_FOCUSED_COMPILE_VERIFIED='+checkout,flush=True)
    full_compile_cap = 2700 if short_candidate else 1380
    budget=min(full_compile_cap,compile_budget())
    if budget < 120:
        if short_candidate:
            raise ValueError('Single-stage budget after focused compile cannot produce a verified APK')
        if n == LAST:
            raise ValueError('Insufficient compile budget after verified focused compile')
        with checkpoint('Not enough time for APK packaging; the next job will resume. No APK yet.'):
            slice_state.save(out,target,slice_identity(n),'slice_expired',WORK)
        print(f'SAVED_EXPERIMENT_SLICE={n} phase=after-focused-compile',flush=True)
        return
    # Fast runs build the same explicit Android checks and the APK in one
    # strict-remote graph, so Siso need not scan and schedule twice. Do not
    # treat a partial graph or an output file as proof of a successful build.
    apk_targets = ['chrome_public_apk', *toolbar_targets]
    if short_candidate:
        print('RAWS_FAST_COMBINED_COMPILE_BUDGET_SECONDS='+str(budget),flush=True)
    if SAT_LATE_SCOPE_COMPILE_TARGET not in apk_targets:
        raise ValueError('Exact SAT production TU not in combined compile targets')
    if apk_targets.count(DEAMP_BADGE_OBJECT) != 1:
        raise ValueError('Exact De-AMP badge production TU not in combined compile targets')
    if apk_targets.count(C81_FACET_OBJECT) != 1:
        raise ValueError('Exact De-AMP facet production TU not in combined compile targets')
    result, compile_log = run_remote_slice(
        apk_targets, 'compile', 'ubo-apk', full_compile_cap,
        fast_test_apk=short_candidate)
    if result.returncode == 124:
        checkpoint_compile_slice(out,target,n,compile_log)
        return
    result.check_returncode()
    if short_candidate:
        print('RAWS_FAST_COMBINED_COMPILE_VERIFIED='+checkout,flush=True)
    apk=out/'apks/ChromePublic.apk'
    import zipfile
    with zipfile.ZipFile(apk) as z:
        if z.testzip() or 'AndroidManifest.xml' not in z.namelist():
            raise ValueError('Bad generated APK')
        abis={n.split('/')[1] for n in z.namelist() if n.startswith('lib/') and n.endswith('.so')}
        # Independently verify this candidate's native trace strings survived linking.
        # Scan a bounded buffer; never unpack the full library into memory.
        ubo_markers = {b'SandiumUboStartupGate.Prior1780',
                       b'SandiumUbo.ModulePreloadHeader',
                       b'SandiumUbo.LateAwaitPreloadHeader',
                       b'SandiumUbo.CriticalFrontierHeader.002',
                       b'SandiumUbo.ReadyListenerTransition',
                       b'SandiumUboStartupGate.ReadyNotification',
                       b'SandiumUboStartupGate.DeadlineReadyRecheck',
                       b'SandiumUbo.LateAwait.TemplateBegin.Load',
                       b'SandiumUbo.LateAwait.TemplateCore.Load',
                       b'SandiumUbo.LateAwait.TemplateEnd.Load',
                       b'SandiumUbo.LateAwait.Psl.Load',
                       b'SandiumUbo.OwnerNavStart.',
                       b'SandiumUbo.OwnerNavFinish.',
                       b'SandiumUbo.OwnerRendererPid.',
                       b'SandiumUboStartupGate.PreferenceCallback',
                       b'SandiumUbo.OwnerBackgroundPid.',
                       b'SandiumUbo.OwnerHostReadyPid.',
                       b'SandiumUbo.IDBR.',
                       b'SandiumUbo.IDBB.',
                       b'SandiumUbo.IDBT.',
                       b'disabled-by-default-sandium_ubo_idb_numeric',
                       b'SandiumUbo.IDBRAdmission',
                       b'SandiumUbo.IDBR',
                       b'SandiumUbo.IDBT',
                       b'SandiumUbo.CodeCache.TreeProduce',
                       b'SandiumUbo.CodeCache.ModuleProduce',
                       b'SandiumUbo.CodeCache.ModuleProduceResult',
                       b'SandiumUbo.CacheFence.Start',
                       b'SandiumUbo.CacheFence.Response',
                       b'SandiumUbo.CacheFence.ResponseWait',
                       b'SandiumUbo.CacheFence.Reply',
                       b'SandiumUbo.CacheFence.Delivery',
                       b'SandiumUbo.CacheFence.CompleteWait',
                       b'SandiumUbo.L10nSync',
                       b'SandiumUbo.L10nMapInstall',
                       b'SandiumUbo.L10nBrowser',
                       b'SandiumUbo.ModuleCompile',
                       b'SandiumUbo.ModuleEvaluate',
                       b'SandiumUbo.CacheFence.Complete',
                       b'SandiumUbo.CacheFence.Redirect',
                       b'SandiumUbo.CacheFence.Canceled',
                       b'SandiumUbo.CacheFence.Frozen',
                       b'SandiumUbo.Storage.OperationKind',
                       b'SandiumUbo.UnlimitedDictSet.DeferredAccounting',
                       b'SandiumUboStartupGate.Deferred',
                       b'SandiumUboStartupGate.Ready',
                       b'SandiumUboStartupGate.Timeout',
                       b'SandiumUbo.WebRequestHeadersScoped',
                       b'SandiumSATScopedPrepaintCandidate',
                       b'SandiumSATScopedPrepaintPlanned',
                       b'SandiumSATScopedPrepaintCommitted',
                       b'SandiumSATScopedPrepaintRollback',
                       b'sandium-qa-manual-begin-frame',
                       b'sandium-qa-android-frame-deadlines',
                       b'sandium-qa-multiple-swaps-per-vsync',
                       b'const googleBadgeByAnchor = new WeakMap();',
                       b'concealGoogleAmpBadge(a, logo, dst.href);', C81_FACET_MARKER}
        missing = set(ubo_markers) | {m.encode('ascii') for m in UBO_BETA_NATIVE_MARKERS}
        # Read the entire linked library to prove the rolled-back feature is absent.
        forbidden_markers = {b'SandiumUbo.CodeCacheFirstLoad',
                             b'SandiumUbo.FullModuleGraphHeader.',
                             b'SandiumUbo.CriticalFrontierHeader.005',
                             b'SandiumUbo.FileLoad.%u.%d.%d.%d',
                             b'SandiumWarmPrecommit.%d.%d',
                             b'SandiumUbo.ModuleInfo.',
                             b'SandiumUbo.ModuleStream.',
                             b'SandiumDnsWitness.',
                             b'SandiumDirectAdLowAsyncDemoted',
                             b'SandiumDirectAdLowAsyncRestored'} | c81_forbidden_diagnostics()
        overlap = max(max(map(len, forbidden_markers)), max(map(len, missing))) - 1
        tail = b''
        with z.open('lib/arm64-v8a/libchrome.so') as lib:
            while True:
                chunk = lib.read(1024 * 1024)
                if not chunk:
                    break
                buf = tail + chunk
                if any(marker in buf for marker in forbidden_markers):
                    raise ValueError('Unexpected rolled-back uBO streaming/DNS/code-cache marker')
                missing = {m for m in missing if m not in buf}
                tail = buf[-overlap:]
        if missing:
            raise ValueError('Missing native uBO/SAT candidate markers: '+repr(sorted(missing)))
        dex_names = [name for name in z.namelist() if name.endswith('.dex')]
        if sorted(dex_names) != sorted(SPEED_OMNIBOX_DIAGNOSTIC_FULL_DEX_SHA256):
            raise ValueError('Final DEX membership differs from exact optional omnibox diagnostic')
        linked_dex_markers = {b'SandiumOmniboxDeferredPrewarm.NativeDeferred',
                              b'SandiumOmniboxDeferredPrewarm.InflateRequested',
                              b'SandiumOmniboxDeferredPrewarm.OptionalRequested'}
        for name in dex_names:
            data = z.read(name)
            if hashlib.sha256(data).hexdigest() != SPEED_OMNIBOX_DIAGNOSTIC_FULL_DEX_SHA256[name]:
                raise ValueError('Final DEX differs from exact optional omnibox diagnostic: '+name)
            if name in ('classes.dex', 'classes2.dex'):
                linked_dex_markers = {marker for marker in linked_dex_markers if marker not in data}
        if linked_dex_markers:
            raise ValueError('Missing deferred omnibox DEX markers: '+repr(sorted(linked_dex_markers)))
    if abis != {'arm64-v8a'}:
        raise ValueError('Not a single-ABI Android test APK')
    sdk=sorted((src/'third_party/android_sdk/public/build-tools').glob('*/apksigner'))[-1].parent
    subprocess.run([str(sdk/'apksigner'),'verify',str(apk)],check=True,timeout=120)
    subprocess.run([sys.executable, str(reviewed_public_orderfile_stage()), str(src),
                    '--verify-apk', str(apk)],check=True,timeout=120)
    # The stable pin describes historical stages, not the final APK asset.
    beta_proof=ubo_beta_identity_proof(src,out,apk,resolved_crx,resolved_beta,beta_source)
    badging=subprocess.check_output([str(sdk/'aapt2'),'dump','badging',str(apk)],text=True,timeout=120)
    if not re.search(r"^package: name='io.github.sandeepbimt.raws'",badging,re.M):
        raise ValueError('Wrong package identity')
    verify_frosted_apk_signer(sdk, apk, '32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0')
    frame_qa_object=out/'obj/chrome/browser/core/about_flags.o'
    if frame_qa_object.is_symlink() or not frame_qa_object.is_file() or frame_qa_object.stat().st_size <= 0:
        raise ValueError('Missing frame-deadline QA compiled object')
    if file_sha(frame_qa_stage)!=frame_qa_stage_sha:
        raise ValueError('Frame-deadline QA stage drift after compilation')
    subprocess.run([sys.executable,'-B',str(frame_qa_stage),str(src),'--verify'],check=True)
    if any(file_sha(safe_path(src,k))!=v for k,v in frame_qa_post.items()):
        raise ValueError('Frame-deadline QA final postimage mismatch')
    print('SANDIUM_FRAME_DEADLINE_QA_PRODUCTION_COMPILE_VERIFIED='+checkout,flush=True)
    if file_sha(KIT/'next_no_pause'/MASTHEAD_STAGE) != MASTHEAD_STAGE_SHA:
        raise ValueError('Final additive masthead stage drift')
    subprocess.run([sys.executable,'-B',str(KIT/'next_no_pause'/MASTHEAD_STAGE),str(src),'--verify'],check=True)
    if any(file_sha(safe_path(src,k))!=v for k,v in MASTHEAD_POST.items()):
        raise ValueError('Final additive masthead source drift')
    print('SANDIUM_ADDITIVE_MASTHEAD_PRODUCTION_COMPILE_VERIFIED='+checkout,flush=True)
    check_sat_late_scope_inputs()
    sat_final_proof = json.loads(subprocess.check_output(sat_verify_argv+['--out',str(out)],text=True,timeout=120))
    if (not valid_sat_late_scope_proof(sat_final_proof, native=True)
            or {k:v for k,v in sat_final_proof.items() if k!='native_source_object'} != sat_source_proof
            or file_sha(sat_doc) != sat_post_sha or file_sha(sat_header) != sat_header_sha):
        raise ValueError('Final exact SAT source/native object proof mismatch')
    print('SANDIUM_SAT_LATE_EDITORIAL_SCOPE_PRODUCTION_COMPILE_VERIFIED='+checkout,flush=True)
    subprocess.run([sys.executable,'-B',str(badge_stage),str(src),'--verify'],check=True)
    badge_final_proof,badge_final_old,badge_final_new=deamp_badge_source_proof(
        src,badge_stage,badge_pre_sha,badge_post_sha,badge_browser_sha,facet_applied=True)
    if (badge_final_proof != badge_source_proof or badge_final_old != badge_old_payload
            or badge_final_new != badge_new_payload):
        raise ValueError('Final exact De-AMP badge script source proof drift')
    badge_final_proof['native_source_object']=deamp_badge_native_proof(
        src,out,apk,badge_final_old,badge_final_new)
    if not valid_deamp_badge_proof(badge_final_proof,native=True):
        raise ValueError('Final exact De-AMP badge native source/object/linked proof invalid')
    print('SANDIUM_DEAMP_GOOGLE_BADGE_PRODUCTION_COMPILE_VERIFIED='+checkout,flush=True)
    firefox_ua_proof=firefox_ua_final_proof(src,out,apk)
    crx_picker_proof=crx_picker_final_proof(src,out,apk)
    if COMBINED_EXTENSIONS_WEBUI_SHA not in crx_picker_proof['generated_webui_sha256'].values():
        raise ValueError('Unexpected combined compiled extension manager WebUI bytes')
    if c81_no_diagnostics_source(src,firefox_applied=True,successor_applied=True) != c81_stable_source:
        raise ValueError('Stable original transport/navigation source drift')
    c81_facet_final=c81_facet_native_proof(src,out,apk)
    deamp_partial_final=deamp_partial_selfclose_final_proof(src,c81_facet_final)
    print('SANDIUM_DEAMP_PARTIAL_SELFCLOSE_SOURCE_AND_OWNING_OBJECT_VERIFIED='+checkout,flush=True)
    print('SANDIUM_DEAMP_EXACT_FACET_PRODUCTION_COMPILE_VERIFIED='+checkout,flush=True)
    if file_sha(about_stage) != 'b17f98405369f3ad9837470c4323e7e892994ea0d5ff95533f5894d5e336fec2' or file_sha(about_verifier) != 'cb37adcf8d8c13898ce8b3c36b04a24ff3162a47891ae47fb3e565be648c6fa5':
        raise ValueError('About stage input drift after compilation')
    if file_sha(safe_path(src,'chrome/android/java/res/xml/about_chrome_preferences.xml')) != about_xml_sha:
        raise ValueError('About staged resource drift after compilation')
    subprocess.run([sys.executable,'-B',str(about_stage),'--src',str(src),'--pipeline-number',pipeline_number,'--mode','verify'],check=True)
    subprocess.run([sys.executable,'-B',str(about_verifier),'--apk',str(apk),'--pipeline-number',pipeline_number],check=True,timeout=120)
    art_report,art_verify = verify_derived_art_profile(src,apk,art_inputs)
    # Publication requires exact source after the successful Android native graph.
    low_object=out/LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_native_compile_target']
    if low_object.is_symlink() or not low_object.is_file() or low_object.stat().st_size <= 0:
        raise ValueError('Missing compiled C72 Low reveal production object')
    if low_stage.is_symlink() or not low_stage.is_file() or file_sha(low_stage) != LOW_REVEAL_RECEIPT['navigation_blur_low_fast_ready_stage_sha256']:
        raise ValueError('Final exact C72 Low reveal stage drift')
    subprocess.run([sys.executable,'-B',str(low_stage),str(src),'--verify'],check=True)
    if any(file_sha(safe_path(src,name))!=h for name,h in low_post.items()):
        raise ValueError('Final exact Low reveal source drift')
    print('SANDIUM_LOW_FAST_READY_REVEAL_PRODUCTION_COMPILE_VERIFIED='+checkout,flush=True)
    successor_native=successor_final_proof(src,out,apk,resolved_beta,successor_source,checkout)
    successor_native_raw=successor_raw_proof(successor_native)
    successor_native_receipt=successor_receipt(successor_native,successor_native_raw)
    for name,digest in DEFAULTS_RECEIPT['sandium_seven_defaults_source_post_sha256'].items():
        if name==COOKIE_NOTICES_TARGET and digest==COOKIE_NOTICES_PRE:
            if successor_cookie_run(src,resolved_beta,'verify')!=successor_source['production_post_sha256'][name]:
                raise ValueError('Exact cookie inverse/historical default source drift')
        elif file_sha(safe_path(src,name))!=digest:
            raise ValueError('Final exact default source drift: '+name)
    for name,digest in UBO_READY_NOTIFICATION_SOURCE_POST_SHA256.items():
        if file_sha(safe_path(src,name))!=digest:
            raise ValueError('Final Ready-v4 source drift: '+name)
    for spec in DEFAULTS_STAGES:
        if spec['verify_args']:
            substitute={'@SRC@':str(src),'@CRX@':str(resolved_crx)}
            subprocess.run([sys.executable,'-B',str(KIT/'next_no_pause'/spec['name']),*[substitute.get(x,x) for x in spec['verify_args']]],check=True)
            if any(file_sha(safe_path(src,name))!=digest for name,digest in spec['post'].items()):
                raise ValueError('Read-only final defaults verification wrote source')
    if file_sha(safe_path(src, 'v8/src/objects/value-serializer.cc')) != V8_COLLECTION_SINGLE_LOOKUP_SOURCE_SHA256:
        raise ValueError('Final V8 collection single-lookup source drift')
    if file_sha(safe_path(src, 'v8/src/objects/value-serializer.h')) != 'ba5094e679677962f299096896f53ec5dd403e6a51943e103297c3e71ddb0673':
        raise ValueError('Final safe C68 V8 header drift')
    if any((KIT/'next_no_pause'/n).exists() or (KIT/'next_no_pause'/n).is_symlink() for n in ('stage_v8_upstream_onebyte_map_key.py', 'verify_v8_map_key_native_stack.py')):
        raise ValueError('Rejected C71 upstream V8 stage/gate present')
    if file_sha(resolved_crx)!=REVIEWED_UBO_1782_CRX_SHA256:
        raise ValueError('Final historical signed uBlock CRX drift')
    if file_sha(resolved_beta)!=UBO_BETA_CRX or file_sha(safe_path(src,'chrome/browser/resources/sandium_ublock/ublock_origin.crx'))!=UBO_BETA_CRX:
        raise ValueError('Final exact signed uBlock beta CRX drift')
    rejected_stage = KIT/'next_no_pause'/'stage_v8_short_latin1_map_key.py'
    if rejected_stage.exists() or rejected_stage.is_symlink():
        raise ValueError('Rejected #1960 Latin1 stage remains present')
    if firefox_ua_prior_hash(src,'chrome/browser/chrome_content_browser_client.cc',PINNED_UBO_FRONTIER_SOURCE_POST_SHA256) != PINNED_UBO_FRONTIER_SOURCE_POST_SHA256:
        raise ValueError('Final critical-frontier source drift')
    import shutil
    APK_ART.mkdir(exist_ok=False)
    (APK_ART/'he3-cookie-native-proof.json').write_bytes(successor_native_raw)
    if file_sha(APK_ART/'he3-cookie-native-proof.json')!=successor_native_receipt['native_proof_sha256']:
        raise ValueError('Exact successor native proof publication drift')
    shutil.copyfile(art_verify,APK_ART/'art-profile-final-verified.json')
    staged_apk = APK_ART/'.apk.tmp'
    shutil.copyfile(apk,staged_apk)
    (APK_ART/'apk-receipt.json').write_text(json.dumps({
        'reseed_exact_baseline':reseed_baseline_identity(),
        **DEFAULTS_RECEIPT,
        **LOW_REVEAL_RECEIPT,
        'sandium_about_pipeline_number':int(pipeline_number),
        'sandium_firefox_ua_candidate_source_native_proof':firefox_ua_proof,
        'sandium_crx_picker_source_native_webui_proof':crx_picker_proof,
        'sandium_he3_cookie_candidate_proof':successor_native_receipt,
        'sandium_additive_masthead_stage_sha256':MASTHEAD_STAGE_SHA,
        'sandium_additive_masthead_source_post_sha256':MASTHEAD_POST,
        'sandium_additive_masthead_production_compile_verified':True,
        'sandium_additive_masthead_runtime_verified':False,
        'sandium_about_source_xml_sha256':about_xml_sha,
        'sandium_about_signed_apk_xml_verified':True,
        'sandium_frame_deadline_qa_stage_sha256':frame_qa_stage_sha,
        'sandium_frame_deadline_qa_source_post_sha256':frame_qa_post,
        'sandium_frame_deadline_qa_native_markers_verified':True,
        'sandium_frame_deadline_qa_native_object_sha256':file_sha(frame_qa_object),
        'sandium_frame_deadline_qa_trial_default_unchanged':True,
        'sandium_frame_deadline_qa_device_verified':False,
        'checkout':git(ROOT,'rev-parse','HEAD'),'base':BASE,'recipe_sha256':RECIPE,
        'experimental_patch_sha256':PATCH,'next_ui_manifest_sha256':UI_MANIFEST,
        'navigation_blur_gate_sha256':NAV_BLUR_PRESET_GATE_SHA256,
        'navigation_blur_slow_paint_stage_sha256':NAV_BLUR_SLOW_PAINT_STAGE_SHA256,
        'navigation_blur_extra_hold_ms':2000,
        'sat_main_hydration_rebind_stage_sha256':SAT_MAIN_HYDRATION_STAGE_SHA256,
        'sat_main_hydration_rebind':True,
        'sat_legacy_hydration_rebind_stage_sha256':SAT_LEGACY_HYDRATION_STAGE_SHA256,
        'sat_legacy_hydration_rebind':True,
        'sat_scoped_article_schema_stage_sha256':SAT_SCOPED_SCHEMA_STAGE_SHA256,
        'sat_scoped_article_schema':True,
        'sat_scoped_prepaint_retry_stage_sha256':SAT_SCOPED_PREPAINT_RETRY_STAGE_SHA256,
        'sat_scoped_prepaint_retry_native_markers_verified':True,
        'sat_fast_path_exact_parent':REVIEWED_1957_SAT_FAST_PATH_PARENT,
        'sat_negative_head_guard_stage_sha256':SAT_NEGATIVE_HEAD_GUARD_STAGE_SHA256,
        'sat_unused_editorial_path_guard_stage_sha256':SAT_UNUSED_EDITORIAL_PATH_GUARD_STAGE_SHA256,
        'sat_negative_head_guard_function_post_sha256':SAT_NEGATIVE_HEAD_GUARD_FUNCTION_POST_SHA256,
        'sat_unused_editorial_path_guard_function_post_sha256':SAT_UNUSED_EDITORIAL_PATH_GUARD_FUNCTION_POST_SHA256,
        'sat_fast_path_runtime_verified':False,
        'sat_late_editorial_scope_exact_parent':SAT_LATE_SCOPE_PARENT,
        'sat_late_editorial_scope_stage_sha256':SAT_LATE_SCOPE_STAGE_SHA256,
        'sat_late_editorial_scope_verifier_sha256':SAT_LATE_SCOPE_VERIFIER_SHA256,
        'sat_late_editorial_scope_source_native_proof':sat_final_proof,
        'sat_late_editorial_scope_production_compile_verified':True,
        'sat_late_editorial_scope_runtime_verified':False,
        'sandium_deamp_google_badge_exact_parent':SAT_LATE_SCOPE_PARENT,
        'sandium_deamp_google_badge_stage_sha256':DEAMP_BADGE_STAGE_SHA256,
        'sandium_deamp_google_badge_source_native_proof':badge_final_proof,
        'sandium_deamp_google_badge_production_compile_verified':True,
        'sandium_deamp_google_badge_runtime_verified':False,
        **c81_receipt_fields(c81_stable_source,c81_facet_final),
        'sandium_deamp_partial_selfclose_source_proof':deamp_partial_final,
        'guarded_tab_preconnect_stage_sha256':GUARDED_TAB_PRECONNECT_STAGE_SHA256,
        'guarded_tab_preconnect':True,
        'ubo_startup_single_navigation_gate_stage_sha256':UBO_STARTUP_SINGLE_NAVIGATION_STAGE_SHA256,
        'ubo_1782_migration_stage_sha256':REVIEWED_UBO_1782_MIGRATION_STAGE_SHA256,
        'ubo_1782_native_migration_marker_verified':True,
        'ubo_publisher_version':UBO_BETA_VERSION,
        'ubo_publisher_version_name':UBO_BETA_TAG,
        'ubo_publisher_crx_sha256':UBO_BETA_CRX,
        'ubo_publisher_manifest_sha256':UBO_BETA_MANIFEST,
        'ubo_publisher_source_commit':UBO_BETA_SOURCE,
        'ubo_historical_1782_stage_crx_sha256':REVIEWED_UBO_1782_CRX_SHA256,
        'ubo_historical_1782_stage_manifest_sha256':REVIEWED_UBO_1782_MANIFEST_SHA256,
        'ubo_historical_1782_stage_source_commit':REVIEWED_UBO_1782_SOURCE_COMMIT,
        'sandium_beta_experiment_only':True,
        'sandium_ubo_beta_source_native_proof':beta_proof,
        'sandium_seven_defaults_crx_unchanged_during_historical_stages_only':True,
        'sandium_beta_frontier_actual_bytes':UBO_BETA_FRONTIER_BYTES,
        'ubo_1782_native_only_dex_unchanged':False,
        'ubo_startup_single_navigation_gate_native_markers_verified':True,
        'public_arm64_orderfile_stage_sha256':PUBLIC_ARM64_ORDERFILE_STAGE_SHA256,
        'public_arm64_orderfile_compiler_gn_post_sha256':PUBLIC_ARM64_ORDERFILE_COMPILER_POST_SHA256,
        'public_arm64_orderfile_cipd_token':PUBLIC_ARM64_ORDERFILE_CIPD_TOKEN,
        'public_arm64_orderfile_inputs':orderfile_inputs,
        'public_arm64_orderfile_link_flags_verified':True,
        'public_arm64_orderfile_inputs_not_packaged':True,
        'pinned_ubo_code_cache_first_load_rolled_back':True,
        'speed_omnibox_stage_sha256':SPEED_OMNIBOX_STAGE_SHA256,
        'optional_omnibox_fallback_stage_sha256':OMNIBOX_OPTIONAL_FALLBACK_STAGE_SHA256,
        'optional_omnibox_fallback_source_sha256':OMNIBOX_OPTIONAL_FALLBACK_SOURCE_SHA256,
        'optional_omnibox_fallback_runtime_speed_verified':False,
        'manual_begin_frame_qa_stage_sha256':MANUAL_BEGIN_FRAME_QA_STAGE_SHA256,
        'manual_begin_frame_qa_default_enabled':False,
        'manual_begin_frame_qa_native_marker_verified':True,
        'manual_begin_frame_qa_runtime_verified':False,
        'manual_begin_frame_qa_exact_parent':REVIEWED_1956_MANUAL_FRAME_QA_PARENT,
        'speed_omnibox_diagnostic_code_sha256':SPEED_OMNIBOX_DIAGNOSTIC_CODE_SHA256,
        'speed_omnibox_diagnostic_receipt_sha256':SPEED_OMNIBOX_DIAGNOSTIC_RECEIPT_SHA256,
        'speed_omnibox_diagnostic_full_dex_sha256':SPEED_OMNIBOX_DIAGNOSTIC_FULL_DEX_SHA256,
        'speed_omnibox_diagnostic_args_sha256':SPEED_OMNIBOX_DIAGNOSTIC_ARGS_SHA256,
        'speed_omnibox_dex_markers_verified':True,
        'post_1925_native_experiments_rolled_back':True,
        'signer_certificate_sha256':'32a2fc74d731105859e5a85df16d95f102d85b22099b8064c5d8915c61dad1e0',
        'apk_signer_verification':'android_sdk_apksig_exact_one_cert',
        'ubo_defer_unlimited_dict_accounting_stage_sha256':UBO_DEFER_UNLIMITED_DICT_ACCOUNTING_STAGE_SHA256,
        'ubo_defer_unlimited_dict_accounting_native_marker_verified':True,
        'ubo_storage_operation_kind_stage_sha256':UBO_STORAGE_OPERATION_KIND_STAGE_SHA256,
        'ubo_storage_operation_kind_native_marker_verified':True,
        'pinned_ubo_modulepreload_stage_sha256':PINNED_UBO_MODULEPRELOAD_STAGE_SHA256,
        'pinned_ubo_modulepreload_native_marker_verified':True,
        'pinned_ubo_late_resource_preload_stage_sha256':PINNED_UBO_LATE_RESOURCE_PRELOAD_STAGE_SHA256,
        'pinned_ubo_late_resource_preload_native_markers_verified':True,
        'pinned_ubo_frontier_exact_parent':REVIEWED_1960_UBO_FRONTIER_PARENT,
        'pinned_ubo_frontier_stage_sha256':PINNED_UBO_FRONTIER_STAGE_SHA256,
        'pinned_ubo_frontier_source_pre_sha256':PINNED_UBO_FRONTIER_SOURCE_PRE_SHA256,
        'pinned_ubo_frontier_source_post_sha256':PINNED_UBO_FRONTIER_SOURCE_POST_SHA256,
        'pinned_ubo_frontier_bytes':PINNED_UBO_FRONTIER_BYTES,
        'pinned_ubo_frontier_native_marker_verified':True,
        'pinned_ubo_frontier_runtime_verified':False,
        'ubo_ready_notification_exact_parent':REVIEWED_1967_READY_ROLLBACK_PARENT,
        'ubo_ready_notification_safe_source':REVIEWED_1961_READY_SAFE_SOURCE,
        'rejected_1962_hub_expansion_absent':True,
        'diagnostic_1963_stages_absent':True,
        'diagnostic_1966_cold_stage_absent':True,
        'diagnostic_1967_cold_stage_absent':True,
        'ubo_ready_notification_stage_sha256':UBO_READY_NOTIFICATION_STAGE_SHA256,
        'ubo_ready_notification_source_pre_sha256':UBO_READY_NOTIFICATION_SOURCE_PRE_SHA256,
        'ubo_ready_notification_source_post_sha256':UBO_READY_NOTIFICATION_SOURCE_POST_SHA256,
        'ubo_ready_notification_scope':UBO_READY_NOTIFICATION_SCOPE,
        'ubo_ready_notification_native_markers_verified':True,
        'ubo_ready_notification_runtime_verified':False,
        'pinned_ubo_frontier_safe_source':REVIEWED_SAFE_1959_FRONTIER_SOURCE,
        'rejected_1960_latin1_stage_absent':True,
        'ubo_numeric_owner_trace_stage_sha256':UBO_NUMERIC_OWNER_TRACE_STAGE_SHA256,
        'ubo_numeric_host_owner_trace_stage_sha256':UBO_NUMERIC_HOST_OWNER_TRACE_STAGE_SHA256,
        'ubo_numeric_owner_trace_native_markers_verified':True,
        'ubo_exact_asset_idb_trace_stage_sha256':UBO_EXACT_ASSET_IDB_TRACE_STAGE_SHA256,
        'ubo_exact_asset_idb_txn_finish_stage_sha256':UBO_EXACT_ASSET_IDB_TXN_FINISH_STAGE_SHA256,
        'ubo_exact_asset_idb_native_markers_verified':True,
        'ubo_private_idb_traceevent_stage_sha256':UBO_PRIVATE_IDB_TRACEEVENT_STAGE_SHA256,
        'ubo_module_cache_produce_trace_stage_sha256':UBO_MODULE_CACHE_PRODUCE_TRACE_STAGE_SHA256,
        'ubo_cache_response_fence_trace_stage_sha256':UBO_CACHE_RESPONSE_FENCE_TRACE_STAGE_SHA256,
        'ubo_private_track_event_native_markers_verified':True,
        'v8_collection_deserialization_stage_sha256':V8_COLLECTION_DESERIALIZATION_STAGE_SHA256,
        'v8_collection_deserialization_source_sha256':V8_COLLECTION_DESERIALIZATION_SOURCE_SHA256,
        'v8_collection_single_lookup_exact_parent':REVIEWED_1958_V8_SINGLE_LOOKUP_PARENT,
        'v8_collection_single_lookup_stage_sha256':V8_COLLECTION_SINGLE_LOOKUP_STAGE_SHA256,
        'v8_collection_single_lookup_source_pre_sha256':V8_COLLECTION_DESERIALIZATION_SOURCE_SHA256,
        'v8_collection_single_lookup_source_sha256':V8_COLLECTION_SINGLE_LOOKUP_SOURCE_SHA256,
        'v8_collection_single_lookup_runtime_verified':False,
        'ubo_early_startup_numeric_stage_sha256':UBO_EARLY_STARTUP_NUMERIC_STAGE_SHA256,
        'ubo_early_startup_numeric_source_sha256':UBO_EARLY_STARTUP_NUMERIC_SOURCE_SHA256,
        'ubo_early_startup_numeric_scope':UBO_EARLY_STARTUP_NUMERIC_SCOPE,
        'ubo_early_startup_numeric_native_markers_verified':True,
        'native_art_profile_verified':True,
        'native_art_profile_origin':DERIVED_ART_ORIGIN,
        'native_art_profile_target_dex_commit':REVIEWED_OMNIBOX_FALLBACK_DIAGNOSTIC_SOURCE,
        'native_art_profile_observed_source_commit':REVIEWED_1908_SOURCE,
        'native_art_profile_target_apk_sha256':DERIVED_ART_TARGET_APK_SHA256,
        'native_art_profile_input_sha256':DERIVED_ART_INPUTS,
        'native_art_profile_derivation_sha256':DERIVED_ART_INPUTS['omnibox-fallback-derived-direct-profile-provenance.json'],
        'native_art_profile_dex_unchanged':True,
        'native_art_profile_runtime_observed_on_candidate':False,
        'native_art_profile_verification':art_report,
        'secure_dns_default':'automatic',
        'secure_dns_default_stage_sha256':SECURE_DNS_DEFAULT_STAGE_SHA256,
        'happy_eyeballs_v3_android_default':True,
        'tcp_based_attempt_delay_behavior':'first_job',
        'he3_first_job_stage_sha256':HE3_FIRST_JOB_STAGE_SHA256,
        'he3_tcp_release_when_no_quic_route':True,
        'he3_no_quic_route_stage_sha256':HE3_NO_QUIC_ROUTE_STAGE_SHA256,
        'page_speed_stage_sha256':{'stage_deamp_ordinary_html_original_pipe_r1.py': 'c81bd72b8c1ee7bdecdbf63a10ee317db137e61a9193be057e1f030abcc1e64b', 'stage_peek_defaults_out_of_line_r2.py': '5ba742fff8e000700a747e210e927c35f590e3381a24cd587af4bd500d85e209'},
        'archives_h2_qa_patch_sha256':ARCHIVES_H2_QA_PATCH_SHA256,
        'archives_h2_qa_scope':ARCHIVES_H2_QA_SCOPE,
        'archives_h2_qa_mode':ARCHIVES_H2_QA_MODE,
        'apk_sha256':file_sha(apk),
        'apk_signature_verified':True,'android_runtime_verified':False,
        'official_release':False,'regular_update':False,
    }, indent=2)+'\n')
    proof = slice_identity(n)
    proof.update(output_dir=out.as_posix(), args_sha256=hashlib.sha256(args).hexdigest())
    with checkpoint('Saving the handoff before the APK upload.'):
        slice_state.save(out,target,proof,'done',WORK)
    staged_apk.replace(APK_ART/APK_NAME)
    emit('BUILD SUCCEEDED', 'Signed APK verified and ready for CircleCI upload. Device tests not run.', 'success')


if __name__ == '__main__':
    gate()
    d=ro.full.D
    d.operation_budget=1100
    if sys.argv[1] == 'skip-if-done':
        if already_done():
            subprocess.run(['circleci-agent','step','halt'],check=True)
        raise SystemExit(0)
    actions={'select':select,'restore':ro.full.f.restore_base,
             'save-completed':save_completed,'verify-completed-seed':verify_completed_seed,
             'preflight-completed-seed':preflight_completed_seed,
             'finish':ro.full.f.restore_finish,'compile':compile_apk}
    actions[sys.argv[1]]()
