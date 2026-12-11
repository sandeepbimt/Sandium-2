"""A sealed, zero-payload paint-op type for Sandium's low-contrast logo pass."""
from hashlib import sha256
from pathlib import Path
import sys

HEADER = "cc/paint/color_filter.h"
SOURCE = "cc/paint/color_filter.cc"
PRE = {
    HEADER: "9f700fe8207e2b911614fb66f336742595fb57549288ea63c3264ec959089c8a",
    SOURCE: "d871742101235ae297caaacaf9517250657f0ae77397002c113b5536cc593fc8",
}
POST = {'cc/paint/color_filter.h': '687523fada2859368f7b9bb013e718dc0108fc52c53d0e88bc5b3b91148cbb17', 'cc/paint/color_filter.cc': '9ccd2dd379e7fc734a5780b7bf7e4b467d6ec90cd01dd866637aee009e2a6996'}
SHADER = r'''half4 main(half4 inColor) {
  if (inColor.a <= 0.0) return inColor;
  half3 rgb = inColor.rgb / inColor.a;
  half bright = max(max(rgb.r, rgb.g), rgb.b);
  half dark = min(min(rgb.r, rgb.g), rgb.b);
  half y = dot(rgb, half3(0.2126, 0.7152, 0.0722));
  if ((bright - dark) * (255.0 / 12.0) > 0.5 || y > 56.0 / 255.0)
    return inColor;
  return half4(half3(222.0 / 255.0) * inColor.a, inColor.a);
}'''

def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Unexpected fixed-logo stage anchor: {old!r}")
    return source.replace(old, new, 1)

def transform(path, source):
    if path == HEADER:
        anchor = "  SkColor4f FilterColor(const SkColor4f& color) const;"
        source = once(source, anchor, "  static sk_sp<ColorFilter> MakeSandiumLogoContrast();\n\n" + anchor)
        return once(source, "    kMaxValue = kHighContrast,",
                    "    kSandiumLogoContrast,\n    kMaxValue = kSandiumLogoContrast,")
    if path == SOURCE:
        for after, extra in (
            ("base/containers/span.h", "base/no_destructor.h"),
            ("third_party/skia/include/core/SkColorTable.h", "third_party/skia/include/core/SkString.h"),
            ("third_party/skia/include/effects/SkLumaColorFilter.h", "third_party/skia/include/effects/SkRuntimeEffect.h"),
        ):
            anchor = f'#include "{after}"\n'
            source = once(source, anchor, anchor + f'#include "{extra}"\n')
        anchor = "SkColor4f ColorFilter::FilterColor(const SkColor4f& color) const {"
        source = once(source, anchor, f'''sk_sp<ColorFilter> ColorFilter::MakeSandiumLogoContrast() {{
  // The serialized form is only this fixed type tag. Do not accept code,
  // child effects, uniforms or parameters from a paint-op stream.
  // One thread-safe, immutable wrapper; no PaintOp-path allocation per draw.
  static const base::NoDestructor<sk_sp<ColorFilter>> fixed_filter([] {{
    auto result = SkRuntimeEffect::MakeForColorFilter(SkString(R"SandiumSkSL(
{SHADER}
)SandiumSkSL"));
    if (!result.effect)
      return sk_sp<ColorFilter>();
    auto skia_filter = result.effect->makeColorFilter(nullptr);
    if (!skia_filter)
      return sk_sp<ColorFilter>();
    return sk_sp<ColorFilter>(
        new ColorFilter(Type::kSandiumLogoContrast, std::move(skia_filter)));
  }}());
  return *fixed_filter;
}}

''' + anchor)
        anchor = "    case Type::kHighContrast: {"
        return once(source, anchor, "    case Type::kSandiumLogoContrast:\n"
                    "      return MakeSandiumLogoContrast();\n" + anchor)
    raise ValueError(path)

def exact_stage(root, transforms, before, after):
    updates = {}
    for rel, edit in transforms.items():
        path = Path(root) / rel
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected reviewed regular input: {rel}")
        source = path.read_bytes()
        if sha256(source).hexdigest() != before[rel]:
            raise ValueError(f"Unexpected reviewed preimage: {rel}")
        output = edit(source.decode("utf-8")).encode("utf-8")
        if sha256(output).hexdigest() != after[rel]:
            raise ValueError(f"Unexpected reviewed postimage: {rel}")
        updates[path] = output
    for path, output in updates.items():
        path.write_bytes(output)

if __name__ == "__main__":
    exact_stage(Path(sys.argv[1]), {p: lambda s, p=p: transform(p, s) for p in PRE}, PRE, POST)
    print("SANDIUM_FIXED_LOGO_FILTER_STAGED", flush=True)
