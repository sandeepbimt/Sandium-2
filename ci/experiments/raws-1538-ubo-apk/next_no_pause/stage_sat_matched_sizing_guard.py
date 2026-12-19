from pathlib import Path
import sys
ROOT=Path("third_party/blink/renderer/core/css")
R=ROOT/"resolver"
H=Path("third_party/blink/renderer/core/dom/document.h")
D=H.with_suffix(".cc")

CHECK=r"""
namespace {

bool SandiumMatchedAuthorSizingConstraint(const MatchResult& match) {
  bool height_limit = false;
  bool clipping = false;
  for (const auto& item : match.GetMatchedProperties()) {
    if (item.data_.origin != CascadeOrigin::kAuthor)
      continue;
    const auto& properties = *item.properties;
    if (const auto* value =
            properties.GetPropertyCSSValue(CSSPropertyID::kWebkitLineClamp)) {
      const auto* keyword = DynamicTo<CSSIdentifierValue>(value);
      if (!keyword || keyword->GetValueID() != CSSValueID::kNone)
        return true;
    }
    for (const auto property : {CSSPropertyID::kHeight, CSSPropertyID::kMaxHeight,
                                CSSPropertyID::kBlockSize, CSSPropertyID::kMaxBlockSize}) {
      if (const auto* value = properties.GetPropertyCSSValue(property)) {
        const auto* keyword = DynamicTo<CSSIdentifierValue>(value);
        height_limit |= !keyword ||
            (keyword->GetValueID() != CSSValueID::kAuto &&
             keyword->GetValueID() != CSSValueID::kNone);
      }
    }
    for (const auto property : {CSSPropertyID::kOverflowX, CSSPropertyID::kOverflowY}) {
      if (const auto* value = properties.GetPropertyCSSValue(property)) {
        const auto* keyword = DynamicTo<CSSIdentifierValue>(value);
        clipping |= !keyword || keyword->GetValueID() == CSSValueID::kHidden ||
                    keyword->GetValueID() == CSSValueID::kClip;
      }
    }
    if (height_limit && clipping)
      return true;
  }
  return false;
}

}  // namespace

"""
DECL=r"""  CSSPropertyValueSet* sandium_typography = nullptr;
  if (!state.IsForPseudoElement()) {
    const unsigned pixels = GetDocument().SandiumTypographyPixels(element);
    if (pixels) {
      sandium_typography = SandiumTypographyDeclaration(pixels);
      collector.AddElementStyleProperties(sandium_typography, CascadeOrigin::kUser,
                                          false, false);
    }
  }
"""
FILTER=r"""  if (sandium_typography &&
      SandiumMatchedAuthorSizingConstraint(collector.MatchedResult())) {
    // Drop only our user-origin rule; leave the publisher cascade and all
    // ordinary user rules intact. Never promote this element on a later style.
    collector.RemoveSandiumTypographyRule(sandium_typography);
    GetDocument().RejectSandiumTypographyConstrained(element);
  }
"""
REMOVE=r"""void MatchResult::RemoveSandiumTypographyRule(
    const CSSPropertyValueSet* properties) {
  // Keep the parallel cache-key vector exactly aligned with declarations.
  for (wtf_size_t i = 0; i < matched_properties_.size(); ++i) {
    const auto& item = matched_properties_[i];
    if (item.data_.origin == CascadeOrigin::kUser &&
        item.properties.Get() == properties) {
      matched_properties_.EraseAt(i);
      matched_properties_hashes_.EraseAt(i);
      return;
    }
  }
}

"""
GATE=r"""void Document::RejectSandiumTypographyConstrained(Element& element) {
  // A selected layout-constrained element must not become a late typography
  // admission merely because a publisher removes a CSS constraint after paint.
  if (sandium_constrained_typography_.size() < 384)
    sandium_constrained_typography_.insert(&element);
}

"""

def once(s,a,b):
    if s.count(a)!=1 or (a!=b and b in s): raise ValueError(f"wrong or already applied: {a[:90]}")
    return s.replace(a,b,1)

def transform(path,s):
    if path == D:
        s=once(s,"  visitor->Trace(sandium_explicit_first_style_parents_);",
            "  visitor->Trace(sandium_constrained_typography_);\n  visitor->Trace(sandium_explicit_first_style_parents_);")
        needle="unsigned Document::SandiumTypographyPixels(Element& element) {"
        return once(s,needle,GATE+needle+"\n  if (sandium_constrained_typography_.Contains(&element))\n    return 0;")
    if path == H:
        s=once(s,"  unsigned SandiumTypographyPixels(Element&);",
            "  unsigned SandiumTypographyPixels(Element&);\n  void RejectSandiumTypographyConstrained(Element&);")
        return once(s,"  WeakMember<Element> sandium_editorial_title_;",
            "  HeapHashSet<WeakMember<Element>> sandium_constrained_typography_;\n  WeakMember<Element> sandium_editorial_title_;")
    if path == R/"style_resolver.cc":
        before="DISABLE_CFI_PERF\nvoid StyleResolver::MatchAllRules("
        s=once(s,before,CHECK+before)
        start=s.index("  MatchUserRules(collector);",s.index(before))+len("  MatchUserRules(collector);\n")
        end=s.index("\n  // Now check author rules",start)
        if "SandiumTypographyPixels(element)" not in s[start:end]:
            raise ValueError("missing native SAT in exact MatchAllRules")
        s=s[:start]+DECL+s[end:]
        anchor="  MatchAuthorRules(element, collector);\n"
        first=s.index(anchor,start)+len(anchor)
        return s[:first]+FILTER+s[first:]
    if path == R/"match_result.h":
        a="  bool HasMatchedProperties() const { return matched_properties_.size(); }"
        return once(s,a,a+"\n  void RemoveSandiumTypographyRule(const CSSPropertyValueSet*);")
    if path == R/"match_result.cc":
        a="void MatchResult::BeginAddingAuthorRulesForTreeScope("
        return once(s,a,REMOVE+a)
    if path == ROOT/"element_rule_collector.h":
        a="  const MatchResult& MatchedResult() const;"
        return once(s,a,a+"\n  void RemoveSandiumTypographyRule(const CSSPropertyValueSet*);")
    if path == ROOT/"element_rule_collector.cc":
        a="const MatchResult& ElementRuleCollector::MatchedResult() const {"
        return once(s,a,"void ElementRuleCollector::RemoveSandiumTypographyRule(\n"
            "    const CSSPropertyValueSet* properties) {\n"
            "  result_.RemoveSandiumTypographyRule(properties);\n}\n\n"+a)
    raise ValueError(str(path))
paths=(D,H,R/"style_resolver.cc",R/"match_result.h",R/"match_result.cc",
       ROOT/"element_rule_collector.h",ROOT/"element_rule_collector.cc")
def stage(src):
    output={}
    for name in paths:
        f=src/name
        if f.is_symlink() or not f.is_file(): raise ValueError(f"invalid input: {name}")
        output[f]=transform(name,f.read_text())
    for f,value in output.items(): f.write_text(value)
    print("SANDIUM_SAT_COMPUTED_GUARD_STAGED",flush=True)

if __name__=="__main__":
    stage(Path(sys.argv[1]))
