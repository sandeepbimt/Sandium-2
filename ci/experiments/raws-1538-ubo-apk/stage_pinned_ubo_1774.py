"""Roll only Sandium's exact publisher CRX pin forward to official uBO 1.77.4."""
from hashlib import sha256
from pathlib import Path

HEADER = 'extensions/browser/raws_pinned_ubo.h'
MV2 = 'extensions/browser/manifest_v2_handler.cc'
MANAGER = 'chrome/browser/resources/extensions/manager.ts'
PINS = {
    HEADER: ('d086509a07320d77885a4ea21fa37d1bf0cfc67f2926c1df70c8e871064fba97', 'fc274cd1e8471f1fed14b7a0a2b915f7c1f30ee08790012f2600629bda18b21c'),
    MV2: ('4fa0d22b759978f668b182886a0644bd6019569804202f2d3c6c56b95262ab01', 'c4a098c6f08217ea9638cfb628564366c7c73c7da63af28152fc33aa57358c04'),
    MANAGER: ('b69fb7ed5966cd44852cc75e5f35cce39f0a0065043842443f180bd9868bcb19', 'b2ea76a1c4926715934a6c7d5697d35cb35a6810b6d5c81c2c8f16b812a70215'),
}


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Unexpected uBO version source anchor: ' + old[:100])
    return s.replace(old, new, 1)


def transform(name, s):
    if name == HEADER:
        s = once(s, 'kVersion[] = "1.77.2";', 'kVersion[] = "1.77.4";')
        s = once(s, '401d66e7570c91165884947e93de331415e4e72b6f16246bf2a40d9f35f70375',
                 'a61935b3d43bb6cae673aadb1f3ed25a26b6dcfa2b875d7b2fc97d8dafe2c807')
        s = once(s, 'releases/download/1.77.2/', 'releases/download/1.77.4/')
        s = once(s, 'uBlock0_1.77.2.chromium.crx', 'uBlock0_1.77.4.chromium.crx')
        return once(s, '}  // namespace extensions::raws_pinned_ubo',
            '''// Preserve the previously approved, already-installed 1.77.2 across
// Sandium upgrades. Never use this predicate for a CRX admission decision;
// a new install still must verify the current exact SHA/signature/version.
constexpr bool IsCurrentOrPreviousInstalledManifest(
    int manifest_version,
    bool is_internal_extension,
    std::string_view id,
    std::string_view version,
    std::string_view key) {
  return IsPinnedManifest(manifest_version, is_internal_extension, id, version,
                          key) ||
         (version == "1.77.2" &&
          IsPinnedManifest(manifest_version, is_internal_extension, id,
                           kVersion, key));
}

}  // namespace extensions::raws_pinned_ubo''')
    if name == MV2:
        return once(s, 'raws_pinned_ubo::IsPinnedManifest(',
                    'raws_pinned_ubo::IsCurrentOrPreviousInstalledManifest(')
    if name == MANAGER:
        s = once(s, "item => item.id === id && item.version === '1.77.2');",
                 "item => item.id === id && item.version === '1.77.4');")
        return once(s, "} else if (this.extensions_[index]!.version === '1.75.0') {",
                    """} else if (['1.75.0', '1.77.2'].includes(
                     this.extensions_[index]!.version)) {""")
    raise ValueError(f'Unexpected uBO version source: {name}')


def stage(src):
    work = []
    for name, (before, after) in PINS.items():
        p = Path(src) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError(f'Unexpected uBO version source type: {name}')
        raw = p.read_bytes()
        if sha256(raw).hexdigest() != before:
            raise ValueError(f'Wrong #1671 uBO version preimage: {name}')
        updated = transform(name, raw.decode('utf-8')).encode('utf-8')
        if sha256(updated).hexdigest() != after:
            raise ValueError(f'Wrong uBO 1.77.4 postimage: {name}')
        work.append((p, updated))
    for p, updated in work:
        p.write_bytes(updated)
