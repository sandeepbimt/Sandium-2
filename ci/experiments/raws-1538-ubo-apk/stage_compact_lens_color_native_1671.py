"""Exact #1671 native compact Lens color picker and opt-in light-page scope."""
from hashlib import sha256
from pathlib import Path

PINS = {
    "chrome/renderer/chrome_render_frame_observer.cc": [
        "6d38534aeacc15b66e8087ef281c76b8ed0063655ec4a9f5f6a15d42ddb45053",
        "d72f8a021d69da5c29f7926fe65ab449ecd7a359e3f56c5871e9123a4e35b75b"
    ],
    "chrome/renderer/raws_color_renderer.h": [
        "7944197cdef75328fe02952d55d29eb6fba4767f8857e875b18198e9aa2b99a7",
        "4e75c16ebbcd22d408326012f739ef3a1e05984a5aa7be4680efcb6da23eecde"
    ],
    "chrome/common/chrome_render_frame.mojom": [
        "30332ce532cc2094f7469f969cdbbb9144bca74b0d7a6c4a01f6a9df6a647f34",
        "9876c1dbc26dd57196a73d72b85860af14ab466bfa9568ce674b17fced12ec49"
    ],
    "chrome/browser/raws/raws_color_session.h": [
        "4dc1371e32493c14a27ff81dec1fc5f6c06c787ec953f805b7800170777b2976",
        "30b32703763a48943b93853b3424aaa141382abe440ddd8c25f2b5756ad1f7b1"
    ],
    "chrome/browser/raws/raws_color_session.cc": [
        "cec231d5e05227d5f11692eef5c83d03f52c766aa055a949725c4852f61a64fe",
        "1dcf11ac03df13c60e8c644723b889d4977449963258d2379effdb0a490d1e97"
    ],
    "chrome/browser/raws/raws_color_wire_codec.h": [
        "3022b7f9e40173d1cabcf7da1ed42e8c63c9758c9cd3ec3ba1888a87d993d306",
        "26cdc4c28874ad2481a245ef4cef1d103f3cfdd4c9a84e9e524a42b4d6cd3190"
    ],
    "chrome/browser/sandium/element_color_rule_store.cc": [
        "2009075459288d235c3f5582324e370398c0bf40c52c52fc1b4a98bca98740f1",
        "993a9a0f81c1a0f454f3763098e41ddb613dcb02a20e65dda67a9c5720c04d6d"
    ],
    "third_party/blink/public/web/web_element.h": [
        "02699d074a22fb1f10455db34e52e53ac2909564789ffd37a3340566be8b3c6d",
        "0b3bc5aa02e54a8e5612611f507579f55c8e29bda5bac2f0c085c2b793cf4c21"
    ],
    "third_party/blink/renderer/core/exported/web_element.cc": [
        "0852338f9599b3307f8ca76a5c8dbf58e19a57774d439acf59dbcd15c95e6b3f",
        "c2dd8de11b19c1c4cf142292502b75e67d60947a227f13159a690a1eedabf03e"
    ],
    "third_party/blink/renderer/core/dom/sandium_element_colors.h": [
        "2fcc245ab1179fb8b3edba98c84eff635f17bf4226159f807b3f4c57c6e6c917",
        "2a6247fbcb572693c7533cb1953a7c694bc8fc945c70137746937fd4fe3e2546"
    ],
    "third_party/blink/renderer/core/dom/sandium_element_colors.cc": [
        "846664fbf7b86569345e1f32e5e9914bb7d0636464f76592646bb7c7681a77dd",
        "dfc8931611cbf892f6796da8fea6a26161f9d08ee6a5c335d9ff1ba237b400a7"
    ]
}
EDITS = {
    "chrome/renderer/chrome_render_frame_observer.cc": [
        [
            "  panel.addEventListener('contextmenu', stop, true);",
            "  // A caret lookup is cheap and resolves a text run at the trusted tap.\n  // Prove that the tap intersects one of its adjacent non-whitespace glyph\n  // boxes: merely being nearest to a caret does not make padding into Text.\n  const looksLikeTextAtPoint = (hit, x, y) => {\n    if (getComputedStyle(hit).visibility !== 'visible') return false;\n    const caret = document.caretPositionFromPoint?.(x, y);\n    const legacy = caret ? null : document.caretRangeFromPoint?.(x, y);\n    const node = caret?.offsetNode ?? legacy?.startContainer;\n    const offset = caret?.offset ?? legacy?.startOffset;\n    if (!node || node.nodeType !== Node.TEXT_NODE || !hit.contains(node)) return false;\n    const range = document.createRange();\n    for (let i of [offset - 1, offset]) {\n      if (i < 0 || i >= node.length) continue;\n      const before = node.substringData(i, 1).charCodeAt(0);\n      if (before >= 0xdc00 && before <= 0xdfff && i > 0 &&\n          /[\\ud800-\\udbff]/.test(node.substringData(i - 1, 1))) --i;\n      const next = node.substringData(i, 2);\n      const length = /^[\\ud800-\\udbff][\\udc00-\\udfff]/.test(next) ? 2 : 1;\n      if (!/[^\\s\\u200b\\u200c\\u200d\\ufeff]/.test(next.substring(0, length))) continue;\n      range.setStart(node, i);\n      range.setEnd(node, i + length);\n      let checks = 0;\n      for (const rect of range.getClientRects()) {\n        if (++checks > 4) return false;\n        if (containsPoint(rect, x, y)) return true;\n      }\n    }\n    return false;\n  };\n  // Prefer the authored, solid canvas color over the system color-scheme.\n  // The browser separately knows whether its force-dark policy is enabled.\n  const authoredPageLooksDark = () => {\n    const darkPreference = matchMedia('(prefers-color-scheme: dark)').matches;\n    for (const element of [document.body, document.documentElement]) {\n      if (!element) continue;\n      const style = getComputedStyle(element);\n      const m = /^rgba?\\(\\s*(\\d+(?:\\.\\d+)?)\\s*,\\s*(\\d+(?:\\.\\d+)?)\\s*,\\s*(\\d+(?:\\.\\d+)?)(?:\\s*,\\s*(\\d+(?:\\.\\d+)?))?\\s*\\)$/.exec(style.backgroundColor);\n      if (m && Number(m[4] ?? 1) >= .85) {\n        const rgb = m.slice(1, 4).map(s => Number(s) / 255);\n        const linear = v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;\n        return .2126 * linear(rgb[0]) + .7152 * linear(rgb[1]) +\n               .0722 * linear(rgb[2]) < .25;\n      }\n    }\n    const schemes = getComputedStyle(document.documentElement).colorScheme.split(/\\s+/);\n    return schemes.includes('dark') && (!schemes.includes('light') || darkPreference);\n  };\n  panel.addEventListener('contextmenu', stop, true);",
            1
        ],
        [
            "select(null, false); close();",
            "select(null, false, false, false, false); close();",
            2
        ],
        [
            "    const hit = resolveArtworkHit(\n      document.elementFromPoint(event.clientX, event.clientY), event.clientX, event.clientY);\n    cover.style.setProperty('display', 'block', 'important');\n    if (!hit) return;",
            "    const rawHit = document.elementFromPoint(event.clientX, event.clientY);\n    const hit = resolveArtworkHit(rawHit, event.clientX, event.clientY);\n    const cssArtwork = !!hit && (cssLogoAtPoint(hit, event.clientX, event.clientY) ||\n        (hit !== rawHit && mastheadArtworkOwner(rawHit, event.clientX, event.clientY) === hit));\n    const text = !!hit && !cssArtwork && hit.tagName !== 'IMG' &&\n        looksLikeTextAtPoint(hit, event.clientX, event.clientY);\n    cover.style.setProperty('display', 'block', 'important');\n    if (!hit) return;",
            1
        ],
        [
            "    if (!select(hit, editorAtTop)) {",
            "    if (!select(hit, editorAtTop, cssArtwork, text, authoredPageLooksDark())) {",
            1
        ],
        [
            "                 v8::Local<v8::Value> value, bool editor_at_top) {\n                return self && self->OnDomSelection(isolate, value, editor_at_top);\n",
            "                 v8::Local<v8::Value> value, bool editor_at_top,\n                 bool css_artwork, bool text, bool authored_dark) {\n                return self && self->OnDomSelection(isolate, value, editor_at_top,\n                                                     css_artwork, text, authored_dark);\n",
            1
        ],
        [
            "                                      bool editor_at_top) {",
            "                                      bool editor_at_top, bool css_artwork,\n                                      bool text, bool authored_dark) {",
            1
        ],
        [
            ".Run(nullptr, false, false, false);",
            ".Run(nullptr, false, false, false, false, false);",
            3
        ],
        [
            "  if (!artwork && (node.HasHTMLTagName",
            "  if (!artwork && css_artwork && (node.HasHTMLTagName",
            1
        ],
        [
            "  if (!artwork && node.HasHTMLTagName(blink::WebString::FromUtf8(\"div\")) &&",
            "  if (!artwork && css_artwork &&\n      node.HasHTMLTagName(blink::WebString::FromUtf8(\"div\")) &&",
            1
        ],
        [
            "                          editor_at_top);\n  return true;\n}\n\nbool RawSColorRenderer::ValidVisitChoice",
            "                          editor_at_top, !artwork && text, authored_dark);\n  return true;\n}\n\nbool RawSColorRenderer::ValidVisitChoice",
            1
        ],
        [
            "selected_.SandiumCommitColor(static_cast<int>(property), rgb);",
            "selected_.SandiumCommitColor(static_cast<int>(property), rgb,\n                                   /*allow_on_light=*/true);",
            2
        ],
        [
            "MarkBound(*identity_, property, selected_, rgb);",
            "MarkBound(*identity_, property, selected_, rgb, /*allow_on_light=*/true);",
            1
        ],
        [
            "                                     uint32_t rgb) const {\n  return std::ranges::any_of(bound_",
            "                                     uint32_t rgb, bool allow_on_light) const {\n  return std::ranges::any_of(bound_",
            1
        ],
        [
            "    if (value.node_id == node.GetDomNodeId()) return value.rgb == rgb;",
            "    if (value.node_id == node.GetDomNodeId())\n      return value.rgb == rgb && value.allow_on_light == allow_on_light;",
            1
        ],
        [
            "                                uint32_t rgb) {\n  // Replace a detached",
            "                                uint32_t rgb, bool allow_on_light) {\n  // Replace a detached",
            1
        ],
        [
            "      binding.rgb = rgb;\n      return;",
            "      binding.rgb = rgb;\n      binding.allow_on_light = allow_on_light;\n      return;",
            1
        ],
        [
            "    bound_.push_back({id.Clone(), property, node.GetDomNodeId(), rgb});",
            "    bound_.push_back({id.Clone(), property, node.GetDomNodeId(), rgb,\n                      allow_on_light});",
            1
        ],
        [
            "                                      node, rule->rgb)) continue;\n    if (node.SandiumCommitColor(static_cast<int>(rule->property), rule->rgb)) {\n      MarkBound(*rule->identity, rule->property, node, rule->rgb);",
            "                                      node, rule->rgb, rule->allow_on_light)) continue;\n    if (node.SandiumCommitColor(static_cast<int>(rule->property), rule->rgb,\n                               rule->allow_on_light)) {\n      MarkBound(*rule->identity, rule->property, node, rule->rgb,\n                rule->allow_on_light);",
            1
        ]
    ],
    "chrome/renderer/raws_color_renderer.h": [
        [
            "                      bool editor_at_top);",
            "                      bool editor_at_top, bool css_artwork, bool text,\n                      bool authored_dark);",
            1
        ],
        [
            ".Run(nullptr, false, false, false);",
            ".Run(nullptr, false, false, false, false, false);",
            1
        ],
        [
            "    uint32_t rgb;\n  };",
            "    uint32_t rgb;\n    bool allow_on_light;\n  };",
            1
        ],
        [
            "                    uint32_t rgb) const;",
            "                    uint32_t rgb, bool allow_on_light) const;",
            1
        ],
        [
            "                 uint32_t rgb);",
            "                 uint32_t rgb, bool allow_on_light);",
            1
        ]
    ],
    "chrome/common/chrome_render_frame.mojom": [
        [
            "  uint32 rgb;\n};",
            "  uint32 rgb;\n  // False for legacy rules; explicit compact-editor corrections may run on light.\n  bool allow_on_light;\n};",
            1
        ],
        [
            "          bool editor_at_top);",
            "          bool editor_at_top, bool text, bool authored_dark);",
            1
        ]
    ],
    "chrome/browser/raws/raws_color_session.h": [
        [
            "  static bool DarkEligible(content::WebContents* contents) {",
            "  static bool ColorEligible(content::WebContents* contents) {",
            1
        ],
        [
            "    auto* profile = Profile::FromBrowserContext(frame->GetBrowserContext());\n    auto* theme = night_mode::WebContentsThemeClient::FromWebContents(contents);",
            "    return true;\n  }\n\n  static bool DarkEligible(content::WebContents* contents) {\n    if (!ColorEligible(contents)) return false;\n    auto* frame = contents->GetPrimaryMainFrame();\n    auto* profile = Profile::FromBrowserContext(frame->GetBrowserContext());\n    auto* theme = night_mode::WebContentsThemeClient::FromWebContents(contents);",
            1
        ],
        [
            "        DarkEligible(web_contents());",
            "        ColorEligible(web_contents());",
            1
        ],
        [
            "        !DarkEligible(web_contents())) return nullptr;",
            "        !ColorEligible(web_contents())) return nullptr;",
            1
        ],
        [
            "                   bool visit_only, bool artwork, bool editor_at_top) {",
            "                   bool visit_only, bool artwork, bool editor_at_top,\n                   bool text, bool authored_dark) {",
            1
        ],
        [
            "    Reply(std::move(pending_), editor_at_top ? (artwork ? \"image-top\" : \"surface-top\")\n                                            : (artwork ? \"image\" : \"surface\"));",
            "    std::string result = artwork ? \"artwork\" : text ? \"text\" : \"background\";\n    result += DarkEligible(web_contents()) || authored_dark ? \"-dark\" : \"-light\";\n    if (editor_at_top) result += \"-top\";\n    Reply(std::move(pending_), std::move(result));",
            1
        ],
        [
            "    auto rule = EncodeRule(*confirmed,property,rgb);\n    auto expected = EncodeRule(*selected_identity_,property,rgb);",
            "    auto rule = EncodeRule(*confirmed, property, rgb, /*allow_on_light=*/true);\n    auto expected = EncodeRule(*selected_identity_, property, rgb,\n                               /*allow_on_light=*/true);",
            1
        ]
    ],
    "chrome/browser/raws/raws_color_session.cc": [
        [
            "DarkEligible(web_contents())",
            "ColorEligible(web_contents())",
            3
        ]
    ],
    "chrome/browser/raws/raws_color_wire_codec.h": [
        [
            "                                 wire::RawSColorProperty property, uint32_t rgb) {",
            "                                 wire::RawSColorProperty property, uint32_t rgb,\n                                 bool allow_on_light = false) {",
            1
        ],
        [
            "  value.Set(\"rgb\", static_cast<int>(rgb));",
            "  value.Set(\"rgb\", static_cast<int>(rgb));\n  if (allow_on_light) value.Set(\"allow_on_light\", true);",
            1
        ],
        [
            "  result->rgb = static_cast<uint32_t>(*value.FindInt(\"rgb\"));",
            "  result->rgb = static_cast<uint32_t>(*value.FindInt(\"rgb\"));\n  result->allow_on_light = value.FindBool(\"allow_on_light\").value_or(false);",
            1
        ]
    ],
    "chrome/browser/sandium/element_color_rule_store.cc": [
        [
            "  if (rule.size() != (locator ? 7u : 6u) || !Tag(rule.FindString(\"tag\")) ||",
            "  const bool has_scope = rule.Find(\"allow_on_light\") != nullptr;\n  if ((has_scope && !rule.FindBool(\"allow_on_light\").value_or(false)) ||\n      rule.size() != (locator ? 7u : 6u) + (has_scope ? 1u : 0u) ||\n      !Tag(rule.FindString(\"tag\")) ||",
            1
        ]
    ],
    "third_party/blink/public/web/web_element.h": [
        [
            "  bool SandiumCommitColor(int property, unsigned rgb);",
            "  bool SandiumCommitColor(int property, unsigned rgb,\n                          bool allow_on_light = false);",
            1
        ]
    ],
    "third_party/blink/renderer/core/exported/web_element.cc": [
        [
            "bool WebElement::SandiumCommitColor(int property, unsigned rgb) {",
            "bool WebElement::SandiumCommitColor(int property, unsigned rgb,\n                                   bool allow_on_light) {",
            1
        ],
        [
            "  return SandiumElementColors::From(element->GetDocument()).Commit(*element, property, rgb);",
            "  return SandiumElementColors::From(element->GetDocument())\n      .Commit(*element, property, rgb, allow_on_light);",
            1
        ]
    ],
    "third_party/blink/renderer/core/dom/sandium_element_colors.h": [
        [
            "  bool Commit(Element&, int property, uint32_t rgb);",
            "  bool Commit(Element&, int property, uint32_t rgb, bool allow_on_light = false);",
            1
        ],
        [
            "    std::optional<uint32_t> image_foreground;\n  };",
            "    std::optional<uint32_t> image_foreground;\n    // Scope is per property so a new correction cannot wake a legacy sibling.\n    unsigned light_enabled = 0;\n    bool MayApply(unsigned property, bool force_dark) const {\n      return force_dark || (light_enabled & (1u << property));\n    }\n  };",
            1
        ],
        [
            "  static void ApplyEntry(const Entry&, ComputedStyleBuilder&);",
            "  static bool ApplyEntry(const Entry&, ComputedStyleBuilder&, bool force_dark);",
            1
        ]
    ],
    "third_party/blink/renderer/core/dom/sandium_element_colors.cc": [
        [
            "return document.IsActive() && settings && settings->GetForceDarkModeEnabled() &&",
            "return document.IsActive() && settings &&",
            1
        ],
        [
            "return settings && settings->GetForceDarkModeEnabled() &&\n         !element.GetDocument().InForcedColorsMode() && Eligible(element);",
            "return settings && !element.GetDocument().InForcedColorsMode() &&\n         Eligible(element);",
            1
        ],
        [
            "  preview_ = MakeGarbageCollected<Entry>(&element);",
            "  preview_ = MakeGarbageCollected<Entry>(&element);\n  preview_->light_enabled = 1u << property;",
            1
        ],
        [
            "bool SandiumElementColors::Commit(Element& element, int property, uint32_t rgb) {",
            "bool SandiumElementColors::Commit(Element& element, int property, uint32_t rgb,\n                                  bool allow_on_light) {",
            1
        ],
        [
            "  // Same renderer task: style cannot paint between the saved change and preview clear.",
            "  if (allow_on_light) entry->light_enabled |= 1u << property;\n  else entry->light_enabled &= ~(1u << property);\n  // Same renderer task: style cannot paint between the saved change and preview clear.",
            1
        ],
        [
            "void SandiumElementColors::ApplyEntry(const Entry& entry, ComputedStyleBuilder& builder) {",
            "bool SandiumElementColors::ApplyEntry(const Entry& entry,\n                                      ComputedStyleBuilder& builder,\n                                      bool force_dark) {",
            1
        ],
        [
            "  if (entry.foreground) {\n    builder.SetColor(color(*entry.foreground));\n    builder.SetInternalVisitedColor(color(*entry.foreground));\n  }\n  if (entry.background) builder.SetBackgroundColor(color(*entry.background));\n}",
            "  const bool foreground = entry.foreground && entry.MayApply(0, force_dark);\n  const bool background = entry.background && entry.MayApply(1, force_dark);\n  if (foreground) {\n    builder.SetColor(color(*entry.foreground));\n    builder.SetInternalVisitedColor(color(*entry.foreground));\n  }\n  if (background) builder.SetBackgroundColor(color(*entry.background));\n  return foreground || background;\n}",
            1
        ],
        [
            "  // Explicit Dark Pages OFF suppresses manual colours too. Keep saved_/preview_\n  // intact so enabling the policy restores them during the next style recalc.\n  // The setting invalidates Style and Paint; fresh style builders contain the\n  // authored values, not the previous corrected foreground/background/image.\n  const Settings* settings = element.GetDocument().GetSettings();\n  if (!settings || !settings->GetForceDarkModeEnabled() ||\n      builder.InForcedColorsMode()) {\n    return;\n  }\n  // This runs after native adjustments in the uncacheable per-element path.\n  // It never overrules the browser's Forced Colors accessibility mode.\n  bool has_surface_override = preview_ && preview_->element == &element &&\n      (preview_->foreground || preview_->background);\n  for (const auto& entry : saved_)\n    if (entry->element == &element)\n      has_surface_override |= entry->foreground.has_value() || entry->background.has_value();\n  // An image-only tint must not change the element/page background dark policy.\n  if (has_surface_override) {\n    builder.SetSandiumManualColorOverride(true);\n  }\n  std::optional<uint32_t> artwork;\n  for (const auto& entry : saved_) {\n    if (entry->element == &element) {\n      ApplyEntry(*entry, builder);\n      artwork = entry->image_foreground;\n    }\n  }\n  if (preview_ && preview_->element == &element) {\n    ApplyEntry(*preview_, builder);\n    if (preview_->image_foreground) artwork = preview_->image_foreground;\n  }\n  if (artwork) ApplyArtwork(element, *artwork, builder);",
            "  // Forced Colors remains authoritative. Legacy rule values are kept but\n  // remain dormant when force-dark is disabled, including during restyle.\n  const Settings* settings = element.GetDocument().GetSettings();\n  if (!settings || builder.InForcedColorsMode()) return;\n  const bool force_dark = settings->GetForceDarkModeEnabled();\n  bool has_surface_override = false;\n  std::optional<uint32_t> artwork;\n  for (const auto& entry : saved_) {\n    if (entry->element == &element) {\n      has_surface_override |= ApplyEntry(*entry, builder, force_dark);\n      if (entry->MayApply(2, force_dark)) artwork = entry->image_foreground;\n    }\n  }\n  if (preview_ && preview_->element == &element) {\n    has_surface_override |= ApplyEntry(*preview_, builder, force_dark);\n    if (preview_->image_foreground) artwork = preview_->image_foreground;\n  }\n  // An image-only tint must not change the element/page background dark policy.\n  if (has_surface_override) builder.SetSandiumManualColorOverride(true);\n  if (artwork) ApplyArtwork(element, *artwork, builder);",
            1
        ]
    ]
}


def transform(name, source):
    for old, new, count in EDITS[name]:
        if source.count(old) != count:
            raise ValueError(f"Compact Lens color source drift: {name}: {old[:110]}")
        source = source.replace(old, new, count)
    return source


def stage(src):
    root = Path(src).resolve()
    writes = []
    for name, (preimage, postimage) in PINS.items():
        path = root / name
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"Unsafe compact Lens color path: {name}")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != preimage:
            raise ValueError(f"Wrong #1671 compact Lens color preimage: {name}")
        updated = transform(name, raw.decode("utf-8")).encode("utf-8")
        if sha256(updated).hexdigest() != postimage:
            raise ValueError(f"Wrong compact Lens color postimage: {name}")
        writes.append((path, updated))
    for path, updated in writes:
        path.write_bytes(updated)
