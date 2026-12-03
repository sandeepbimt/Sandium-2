import hashlib, json, subprocess
from pathlib import Path
import slice_state
cache = Path('.ubo-completed')
expected = dict(schema=1, checkout='b1eca3392a3ee8cb6004c92ec3e46e446b412149',
    base='a274d3f2e250aad22c8ca4309ba75841f9db65dd', status='compiled_apk',
    output='RawSAfterbirdM158', target='chrome_public_apk', checkout_links=[],
    recipe='ba0755150c15aba8ed53278aef717dcace3239235e7f6ae352fd74b768d79774',
    patch='98711eb0f37e3111af828ca27bd7779946b3794433c7dcca3325c966c6c3d9b8',
    apk_sha256='de1063f250a2fde77a121da2c2903d0eb6cf60b180a6fb2105a2b80b91b46b98',
    args_sha256='a65c61d31f74261227820155f090998d36b2364ffb2a9822547281ed4038a31d',
    bytes=6472519017, sha256='fb5ba056427b4999c95456f3608ae35dd730fabee97f9e19b0cbb317ea43c620')
if cache.is_symlink() or not cache.is_dir():
    raise ValueError('Missing exact feature cache')
receipt = slice_state.receipt_at(cache, expected)
archive = cache / 'output.tar.zst'
if archive.is_symlink() or not archive.is_file() or archive.stat().st_size != expected['bytes'] or slice_state.digest(archive) != expected['sha256']:
    raise ValueError('Archive size or digest mismatch')
print('Exact archive bytes verified')
args = subprocess.check_output(['tar', '--zstd', '-xOf', str(archive),
                                expected['output']+'/args.gn'], timeout=600)
if hashlib.sha256(args).hexdigest() != expected['args_sha256']:
    raise ValueError('Effective GN args mismatch')
source = Path('verified-readback').resolve()
out = source/'out'/expected['output']
out.mkdir(parents=True)
(out/'args.gn').write_bytes(args)
slice_state.restore(out, cache, receipt, args, source)
apk = out/'apks'/'ChromePublic.apk'
if apk.is_symlink() or not apk.is_file() or slice_state.digest(apk) != expected['apk_sha256']:
    raise ValueError('Restored APK differs from build 1654 download')
proof = {**expected, 'archive_readback_verified': True, 'stock_restore_verified': True,
         'apk_identical': True, 'siso_state_present': True, 'compile_performed': False}
Path('probe-artifacts/readback.json').write_text(json.dumps(proof,sort_keys=True)+'\n')
print('Exact compile checkpoint, Siso state and APK restored')
