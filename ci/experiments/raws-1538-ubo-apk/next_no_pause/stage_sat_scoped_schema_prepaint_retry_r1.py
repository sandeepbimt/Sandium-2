#!/usr/bin/env python3
"""Exact-source #1916 SAT retry, before FIRST RENDERED PAINT only.
Usage: python stage_sat_scoped_schema_prepaint_retry_r1.py <Chromium src tree>.
All anchors must occur exactly once; dry-run first via --check. No writes on anchor failure.
"""
import argparse, hashlib
from pathlib import Path


def replacement(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError(f'anchor count {source.count(old)}: {old[:150]!r}')
    return source.replace(old, new, 1)


HEADER_OLD = '''  WeakMember<Element> sandium_editorial_title_;
'''
HEADER_NEW = '''  // A single owner-local retry is permitted only before the first rendered
  // paint, after all article evidence and eligible reading members are ready.
  bool SandiumScopedBeforeFirstPaint() const;
  void RememberSandiumScopedPrepaintCandidate(Element&, Element&,
                                              const String&, const String&);
  void ClearSandiumScopedPrepaintCandidate();
  bool SandiumScopedPrepaintIdentityIsCurrent() const;
  void ScheduleSandiumScopedPrepaintTypography();
  void PrepareSandiumScopedPrepaintTypography();
  bool FinishSandiumScopedPrepaintTypography();
  WeakMember<Element> sandium_scoped_prepaint_title_;
  WeakMember<Element> sandium_scoped_prepaint_lead_;
  WeakMember<Element> sandium_scoped_prepaint_owner_;
  WeakMember<Element> sandium_scoped_prepaint_scope_;
  String sandium_scoped_prepaint_title_text_;
  String sandium_scoped_prepaint_url_;
  bool sandium_scoped_prepaint_spent_ = false;
  bool sandium_scoped_prepaint_sealed_ = false;
  bool sandium_scoped_prepaint_failed_ = false;
  uint64_t sandium_scoped_prepaint_tree_version_ = 0;
  HeapHashMap<WeakMember<Element>, WeakMember<Element>>
      sandium_scoped_prepaint_plan_;
  HeapHashSet<WeakMember<Element>> sandium_scoped_prepaint_seen_;
  HeapHashSet<WeakMember<Element>> sandium_scoped_prepaint_rejected_;
''' + HEADER_OLD

IMPLEMENT = '''bool Document::SandiumScopedBeforeFirstPaint() const {
  const auto* timing = PaintTiming::From(static_cast<const Document&>(*this));
  return !sandium_scoped_prepaint_sealed_ &&
         (!timing || (timing->FirstPaintRendered().is_null() &&
                      timing->FirstContentfulPaintRenderedButNotPresentedAsMonotonicTime().is_null() &&
                      timing->FirstImagePaintRenderedButNotPresentedAsMonotonicTime().is_null()));
}

void Document::ClearSandiumScopedPrepaintCandidate() {
  sandium_scoped_prepaint_title_ = nullptr;
  sandium_scoped_prepaint_lead_ = nullptr;
  sandium_scoped_prepaint_owner_ = nullptr;
  sandium_scoped_prepaint_scope_ = nullptr;
  sandium_scoped_prepaint_title_text_ = String();
  sandium_scoped_prepaint_url_ = String();
}

void Document::RememberSandiumScopedPrepaintCandidate(
    Element& title, Element& owner, const String& identity_title,
    const String& identity_url) {
  if (sandium_scoped_prepaint_spent_ || !SandiumScopedBeforeFirstPaint() ||
      sandium_typography_title_ || sandium_editorial_title_ ||
      !sandium_editorial_identity_title_.empty() ||
      !sandium_live_heading_.empty() || !sandium_trial_live_document_.empty() ||
      sandium_trial_editorial_scope_ || !identity_title.length() ||
      identity_url.empty() || identity_url.length() > 2048 ||
      !title.isConnected() || title.IsInShadowTree() || title.GetShadowRoot() ||
      !title.parentElement() || title.parentElement()->parentElement() != &owner ||
      !owner.parentElement())
    return;
  sandium_scoped_prepaint_spent_ = true;
  sandium_scoped_prepaint_title_ = &title;
  sandium_scoped_prepaint_lead_ = title.parentElement();
  sandium_scoped_prepaint_owner_ = &owner;
  sandium_scoped_prepaint_scope_ = owner.parentElement();
  sandium_scoped_prepaint_title_text_ = identity_title;
  sandium_scoped_prepaint_url_ = identity_url;
  TRACE_EVENT_INSTANT("blink", "SandiumSATScopedPrepaintCandidate");
}

bool Document::SandiumScopedPrepaintIdentityIsCurrent() const {
  const auto* title = sandium_scoped_prepaint_title_.Get();
  const auto* owner = sandium_scoped_prepaint_owner_.Get();
  const auto* lead = sandium_scoped_prepaint_lead_.Get();
  const auto* scope = sandium_scoped_prepaint_scope_.Get();
  return title && owner && lead && scope && title->isConnected() &&
         owner->isConnected() && lead->isConnected() && scope->isConnected() &&
         &title->GetDocument() == this && &owner->GetDocument() == this &&
         &lead->GetDocument() == this && &scope->GetDocument() == this &&
         !title->IsInShadowTree() && !owner->IsInShadowTree() &&
         !lead->IsInShadowTree() && !scope->IsInShadowTree() &&
         title->parentElement() == lead && lead->parentElement() == owner &&
         owner->parentElement() == scope &&
         sandium_scoped_prepaint_url_ == Url().GetString();
}

void Document::ScheduleSandiumScopedPrepaintTypography() {
  if (!sandium_scoped_prepaint_title_ || !SandiumScopedBeforeFirstPaint() ||
      !ScriptForbiddenScope::IsScriptForbidden() ||
      !Lifecycle().StateAllowsTreeMutations() || InStyleRecalc() ||
      !GetStyleEngine().MarkStyleDirtyAllowed() || InvalidationDisallowed() ||
      !SandiumScopedPrepaintIdentityIsCurrent() ||
      !sandium_scoped_prepaint_scope_->IsFinishedParsingChildren() ||
      !sandium_scoped_prepaint_owner_->IsFinishedParsingChildren() ||
      GetStyleEngine().HasPendingScriptBlockingSheets())
    return;
  // This is deliberately an ordinary style-dirty notification, not a
  // synchronous forced update, timer, paint hold, or DOM mutation.
  sandium_scoped_prepaint_title_->SetNeedsStyleRecalc(
      kLocalStyleChange,
      StyleChangeReasonForTracing::Create(style_change_reason::kStyleRuleChange));
}

void Document::PrepareSandiumScopedPrepaintTypography() {
  if (!sandium_scoped_prepaint_title_ || !SandiumScopedBeforeFirstPaint() ||
      !ScriptForbiddenScope::IsScriptForbidden() || InStyleRecalc() ||
      !GetStyleEngine().MarkStyleDirtyAllowed() || InvalidationDisallowed() ||
      GetStyleEngine().HasPendingScriptBlockingSheets())
    return;
  if (!SandiumScopedPrepaintIdentityIsCurrent()) {
    ClearSandiumScopedPrepaintCandidate();
    return;
  }
  Element& title = *sandium_scoped_prepaint_title_;
  Element& owner = *sandium_scoped_prepaint_owner_;
  if (!owner.IsFinishedParsingChildren() ||
      !sandium_scoped_prepaint_scope_->IsFinishedParsingChildren())
    return;

  // This is the sole final prepaint attempt for this exact owner. Decline
  // conflicting routes and leave every box authored on any unknown input.
  if (!GetSettings() || !GetSettings()->SandiumAutoTypography() ||
      !IsActive() || !IsHTMLDocument() || !IsInOutermostMainFrame() ||
      !Url().ProtocolIsInHttpFamily() || InForcedColorsMode() ||
      BeforePrintingOrPrinting() || !body() || !head() ||
      sandium_typography_title_ || sandium_editorial_title_ ||
      !sandium_editorial_identity_title_.empty() ||
      !sandium_live_heading_.empty() || !sandium_trial_live_document_.empty() ||
      sandium_trial_editorial_scope_ || !sandium_schema_text_.empty() ||
      !sandium_schema_paragraphs_.empty() || !sandium_mixed_prose_paragraphs_.empty() ||
      !sandium_explicit_first_style_parents_.empty() ||
      SandiumKeepDeclaredLiveProseAuthored()) {
    ClearSandiumScopedPrepaintCandidate();
    return;
  }
  const uint64_t tree_version = DomTreeVersion();
  auto& root = *body();
  const auto title_path = SandiumReadPath(title, root, true);
  if (title_path.blocked || !title_path.in_main || title_path.article ||
      !SandiumEditorialSafePath(title, root, nullptr) ||
      SandiumEditorialTitleOwner(title, title_path) != &owner ||
      SandiumEditorialIdentityTitle(title) != sandium_scoped_prepaint_title_text_ ||
      ElementTraversal::FirstChild(title) ||
      !SandiumMatchesEditorialTitle(title, *head(), true, false)) {
    ClearSandiumScopedPrepaintCandidate();
    return;
  }
  SandiumEntryPlan staged;
  auto owns = [&](Element& p) {
    const auto path = SandiumReadPath(p, root, true);
    return p.isConnected() && &p.GetDocument() == this && !p.IsInShadowTree() &&
           !path.blocked && path.in_main && !path.article &&
           !path.in_auxiliary_prose && !path.in_header &&
           SandiumEditorialSafePath(p, root, nullptr);
  };
  auto classify = [&](Element& p, bool& mixed) {
    mixed = false;
    const auto path = SandiumReadPath(p, root, true);
    // No mixed controls, inline wrappers, pseudo-styles or partial paragraph
    // resizes enter this narrow retry; the existing initial lanes are unchanged.
    return !ElementTraversal::FirstChild(p) &&
           SandiumEditorialBodyMember(p, owner, path);
  };
  bool ready = SandiumCollectEntryProse(owner, owns, classify, 2048, 192, staged) &&
               staged.size() >= 3;
  unsigned probe_budget = 640;
  HeapVector<Member<const Element>, 16> checked;
  auto author_safe = [&](const Element& e) {
    if (!probe_budget || !e.isConnected() || e.IsInShadowTree() ||
        e.GetShadowRoot() || e.FastHasAttribute(html_names::kContenteditableAttr) ||
        &e.GetDocument() != this || DisplayLockUtilities::LockedAncestorPreventingStyle(e) ||
        sandium_constrained_typography_.Contains(const_cast<Element*>(&e)))
      return false;
    --probe_budget;
    if (checked.Contains(&e))
      return true;
    if (const auto* style = e.GetComputedStyle()) {
      if (style->Animations() || style->Transitions() ||
          style->HasPseudoElementStyle(kPseudoIdFirstLine) ||
          style->HasPseudoElementStyle(kPseudoIdFirstLetter) ||
          style->Display() == EDisplay::kNone)
        return false;
    }
    if (!GetStyleResolver().SandiumCanPreflightReadingBox(e, true))
      return false;
    if (checked.size() < 16u)
      checked.push_back(&e);
    return true;
  };
  auto reading_box_safe = [&](const Element& e) {
    const Element* box = &e;
    unsigned depth = 24;
    for (; box && box != &root && depth--; box = box->parentElement()) {
      if (!author_safe(*box))
        return false;
    }
    return box == &root;
  };
  ready = ready && reading_box_safe(title);
  for (Element* p : staged.elements) {
    if (!ready || !reading_box_safe(*p)) {
      ready = false;
      break;
    }
  }
  if (!ready || tree_version != DomTreeVersion() ||
      !SandiumScopedBeforeFirstPaint()) {
    ClearSandiumScopedPrepaintCandidate();
    return;
  }

  // Provisional publication is atomic and script-forbidden. None of these
  // elements can run author JS or paint during the following UpdateStyle().
  sandium_scoped_prepaint_tree_version_ = tree_version;
  sandium_scoped_prepaint_failed_ = false;
  sandium_scoped_prepaint_plan_.Set(&title, title.parentElement());
  for (Element* p : staged.elements)
    sandium_scoped_prepaint_plan_.Set(p, p->parentElement());
  TRACE_EVENT_INSTANT("blink", "SandiumSATScopedPrepaintPlanned",
                      "members", sandium_scoped_prepaint_plan_.size());
  for (const auto& entry : sandium_scoped_prepaint_plan_) {
    entry.key->SetNeedsStyleRecalc(kLocalStyleChange,
        StyleChangeReasonForTracing::Create(style_change_reason::kStyleRuleChange));
  }
}

bool Document::FinishSandiumScopedPrepaintTypography() {
  if (sandium_scoped_prepaint_plan_.empty())
    return false;
  bool complete = !sandium_scoped_prepaint_failed_ &&
      sandium_scoped_prepaint_plan_.size() == sandium_scoped_prepaint_seen_.size() &&
      sandium_scoped_prepaint_tree_version_ == DomTreeVersion() &&
      SandiumScopedPrepaintIdentityIsCurrent() && SandiumScopedBeforeFirstPaint() &&
      !sandium_typography_title_ && !sandium_editorial_title_ &&
      sandium_editorial_identity_title_.empty() && sandium_live_heading_.empty() &&
      sandium_trial_live_document_.empty() && !sandium_trial_editorial_scope_ &&
      sandium_schema_text_.empty() && sandium_schema_paragraphs_.empty() &&
      sandium_explicit_first_style_parents_.empty() &&
      sandium_mixed_prose_paragraphs_.empty() && head() &&
      SandiumEditorialIdentityTitle(*sandium_scoped_prepaint_title_) ==
          sandium_scoped_prepaint_title_text_ &&
      SandiumMatchesEditorialTitle(*sandium_scoped_prepaint_title_, *head(), true, false);
  for (const auto& entry : sandium_scoped_prepaint_plan_) {
    const auto* style = entry.key ? entry.key->GetComputedStyle() : nullptr;
    const float target = entry.key.Get() == sandium_scoped_prepaint_title_.Get()
                             ? 20.0f : 16.0f;
    if (!entry.key || !entry.value || !entry.key->isConnected() ||
        !style || style->Animations() || style->Transitions() ||
        style->HasPseudoElementStyle(kPseudoIdFirstLine) ||
        style->HasPseudoElementStyle(kPseudoIdFirstLetter) ||
        style->Display() == EDisplay::kNone ||
        style->EffectiveZoom() <= 0.0f ||
        style->ComputedFontSize() < (target - 0.05f) * style->EffectiveZoom() ||
        style->ComputedFontSize() > (target + 0.05f) * style->EffectiveZoom() ||
        entry.key->parentElement() != entry.value.Get() ||
        !sandium_scoped_prepaint_seen_.Contains(entry.key.Get()) ||
        sandium_constrained_typography_.Contains(entry.key.Get()))
      complete = false;
  }
  const bool can_rollback = SandiumScopedBeforeFirstPaint() &&
                           ScriptForbiddenScope::IsScriptForbidden();
  if (complete) {
    TRACE_EVENT_INSTANT("blink", "SandiumSATScopedPrepaintCommitted",
                        "members", sandium_scoped_prepaint_plan_.size());
    // Reuse #1916's established identity and subsequent rebind/retention path.
    sandium_editorial_title_ = sandium_scoped_prepaint_title_;
    sandium_editorial_title_parent_ = sandium_scoped_prepaint_lead_;
    sandium_editorial_owner_ = sandium_scoped_prepaint_owner_;
    sandium_editorial_owner_parent_ = sandium_scoped_prepaint_scope_;
    sandium_editorial_identity_title_ = sandium_scoped_prepaint_title_text_;
    sandium_editorial_identity_url_ = sandium_scoped_prepaint_url_;
    sandium_editorial_identity_main_fallback_ = true;
    for (const auto& entry : sandium_scoped_prepaint_plan_)
      sandium_explicit_first_style_parents_.Set(entry.key.Get(), entry.value.Get());
  } else if (can_rollback) {
    TRACE_EVENT_INSTANT("blink", "SandiumSATScopedPrepaintRollback",
                        "members", sandium_scoped_prepaint_plan_.size(),
                        "seen", sandium_scoped_prepaint_seen_.size());
    // Revert the ENTIRE provisional group before leaving this style update.
    // The caller immediately performs the second UpdateStyle(), before layout
    // or paint; rejected members cannot enter another typography lane.
    for (const auto& entry : sandium_scoped_prepaint_plan_) {
      if (!entry.key || !entry.key->isConnected() ||
          &entry.key->GetDocument() != this)
        continue;
      sandium_scoped_prepaint_rejected_.insert(entry.key.Get());
      entry.key->SetNeedsStyleRecalc(kLocalStyleChange,
          StyleChangeReasonForTracing::Create(style_change_reason::kStyleRuleChange));
    }
    Lifecycle().EnsureStateAtMost(DocumentLifecycle::kVisualUpdatePending);
  }
  sandium_scoped_prepaint_plan_.clear();
  sandium_scoped_prepaint_seen_.clear();
  ClearSandiumScopedPrepaintCandidate();
  return !complete && can_rollback;
}

'''


def transform(cc, header, resolver, resolver_header):
    resolver_header = replacement(resolver_header,
        "  bool SandiumCanPreflightReadingBox(const Element&);",
        "  bool SandiumCanPreflightReadingBox(const Element&, bool forbid_animation = false);")
    resolver = replacement(resolver,
        "    bool authored_rules_complete) {\n  if (!authored_rules_complete || !element.isConnected() ||",
        "    bool authored_rules_complete, bool forbid_animation = false) {\n  if (!authored_rules_complete || !element.isConnected() ||")
    resolver = replacement(resolver,
        "  return SandiumPreflightMatchedAuthorSizing(result, authored_rules_complete);",
        """  if (forbid_animation) {
    // A newly loaded transition could start when the provisional typography
    // changes the previously styled H1. Decline before changing any style.
    for (const auto& item : result.GetMatchedProperties()) {
      if (item.data_.origin != CascadeOrigin::kAuthor)
        continue;
      for (const auto property : {CSSPropertyID::kAnimationName,
                                  CSSPropertyID::kAnimationDuration,
                                  CSSPropertyID::kTransitionProperty,
                                  CSSPropertyID::kTransitionDuration,
                                  CSSPropertyID::kTransitionDelay}) {
        if (item.properties->GetPropertyCSSValue(property))
          return SandiumAuthorPreflight::kConstrained;
      }
    }
  }
  return SandiumPreflightMatchedAuthorSizing(result, authored_rules_complete);""")
    resolver = replacement(resolver,
        "bool StyleResolver::SandiumCanPreflightReadingBox(const Element& element) {",
        "bool StyleResolver::SandiumCanPreflightReadingBox(const Element& element,\n                                                    bool forbid_animation) {")
    resolver = replacement(resolver,
        "             /*authored_rules_complete=*/true) == SandiumAuthorPreflight::kSafe;",
        "             /*authored_rules_complete=*/true, forbid_animation) == SandiumAuthorPreflight::kSafe;")
    header = replacement(header, HEADER_OLD, HEADER_NEW)
    cc = replacement(cc, 'bool SandiumScopedArticleSchemaMatches(Element& title, const Element& head,\n                                       const String& exact) {', '''bool SandiumScopedArticleSchemaMatches(Element& title, const Element& head,
                                       const String& exact,
                                       bool* metadata_missing = nullptr) {
  if (metadata_missing)
    *metadata_missing = false;''')
    cc = replacement(cc, '''  return found;
}

bool SandiumMatchesEditorialTitle(Element& element, Element& head,
                                  bool main_fallback,
                                  bool semantic_article) {''', '''  if (!found && metadata_missing)
    *metadata_missing = true;
  return found;
}

bool SandiumMatchesEditorialTitle(Element& element, Element& head,
                                  bool main_fallback,
                                  bool semantic_article,
                                  bool* scoped_schema_pending = nullptr) {
  if (scoped_schema_pending)
    *scoped_schema_pending = false;''')
    cc = replacement(cc, 'SandiumScopedArticleSchemaMatches(element, head, exact);', 'SandiumScopedArticleSchemaMatches(element, head, exact,\n                                                scoped_schema_pending);')
    cc = replacement(cc, '''            if ((initial || rebind) &&
                (split_owner ? SandiumSplitTitleCorroborated(element, *head())
                             : SandiumMatchesEditorialTitle(element, *head(), !path.article,
                                                            semantic_article))) {''', '''            bool scoped_schema_pending = false;
            const bool corroborated = (initial || rebind) &&
                (split_owner ? SandiumSplitTitleCorroborated(element, *head())
                             : SandiumMatchesEditorialTitle(element, *head(), !path.article,
                                                            semantic_article,
                                                            &scoped_schema_pending));
            if (initial && verified_main_owner && scoped_schema_pending &&
                !legacy && !pixels) {
              RememberSandiumScopedPrepaintCandidate(element, *owner,
                                                     identity_title, identity_url);
            }
            if (corroborated) {''')
    cc = replacement(cc, '''void Document::RejectSandiumTypographyConstrained(Element& element) {
  sandium_mixed_prose_paragraphs_.erase(&element);''', '''void Document::RejectSandiumTypographyConstrained(Element& element) {
  if (sandium_scoped_prepaint_plan_.Contains(&element)) {
    sandium_scoped_prepaint_failed_ = true;
    return;  // Provisional veto has no permanent legacy/editorial side effects.
  }
  sandium_mixed_prose_paragraphs_.erase(&element);''')
    cc = replacement(cc, '''unsigned Document::SandiumTypographyPixels(Element& element) {
  const bool paragraph = element.HasTagName(html_names::kPTag);''', IMPLEMENT + '''unsigned Document::SandiumTypographyPixels(Element& element) {
  if (sandium_scoped_prepaint_rejected_.Contains(&element))
    return 0;
  if (const auto it = sandium_scoped_prepaint_plan_.find(&element);
      it != sandium_scoped_prepaint_plan_.end()) {
    if (!SandiumScopedBeforeFirstPaint() ||
        !ScriptForbiddenScope::IsScriptForbidden() ||
        !element.isConnected() || &element.GetDocument() != this ||
        element.IsInShadowTree() || it->value.Get() != element.parentElement() ||
        sandium_constrained_typography_.Contains(&element)) {
      sandium_scoped_prepaint_failed_ = true;
      return 0;
    }
    sandium_scoped_prepaint_seen_.insert(&element);
    return &element == sandium_scoped_prepaint_title_.Get() ? 20 : 15;
  }
  const bool paragraph = element.HasTagName(html_names::kPTag);''')
    cc = replacement(cc, '''  ProcessScheduledShadowTreeCreationsNow();

  auto advance_to_style_clean = [this]() {''', '''  ProcessScheduledShadowTreeCreationsNow();
  ScheduleSandiumScopedPrepaintTypography();

  auto advance_to_style_clean = [this]() {''')
    cc = replacement(cc, '''  if (SandiumSchemaPublicationTrialEnabled())
    PrepareSandiumSchemaEntryTypography();
  UpdateStyle();
  GetStyleResolver().ClearResizedForViewportUnits();''', '''  if (SandiumSchemaPublicationTrialEnabled())
    PrepareSandiumSchemaEntryTypography();
  PrepareSandiumScopedPrepaintTypography();
  UpdateStyle();
  if (FinishSandiumScopedPrepaintTypography())
    UpdateStyle();  // Whole-group rollback before any paint or author JS.
  GetStyleResolver().ClearResizedForViewportUnits();''')
    cc = replacement(cc, '''void Document::MarkFirstPaint() {
  MaybeExecuteDelayedAsyncScripts''', '''void Document::MarkFirstPaint() {
  sandium_scoped_prepaint_sealed_ = true;
  DCHECK(sandium_scoped_prepaint_plan_.empty());
  if (sandium_scoped_prepaint_plan_.empty())
    ClearSandiumScopedPrepaintCandidate();
  MaybeExecuteDelayedAsyncScripts''')
    cc = replacement(cc, '''  visitor->Trace(sandium_editorial_title_);''', '''  visitor->Trace(sandium_scoped_prepaint_title_);
  visitor->Trace(sandium_scoped_prepaint_lead_);
  visitor->Trace(sandium_scoped_prepaint_owner_);
  visitor->Trace(sandium_scoped_prepaint_scope_);
  visitor->Trace(sandium_scoped_prepaint_plan_);
  visitor->Trace(sandium_scoped_prepaint_seen_);
  visitor->Trace(sandium_scoped_prepaint_rejected_);
  visitor->Trace(sandium_editorial_title_);''')
    return cc, header, resolver, resolver_header


def main():
    a = argparse.ArgumentParser()
    a.add_argument('src', type=Path)
    a.add_argument('--check', action='store_true')
    args = a.parse_args()
    paths = [args.src / 'third_party/blink/renderer/core/dom' / f'document.{e}'
             for e in ('cc', 'h')] + [args.src / 'third_party/blink/renderer/core/css/resolver' / f'style_resolver.{e}' for e in ('cc', 'h')]
    for p in paths:
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(args.src.resolve()):
            raise RuntimeError(f"missing reviewed source: {p}")
    before = [p.read_bytes().decode() for p in paths]
    after = transform(*before)
    for p, old, new in zip(paths, before, after):
        print('SANDIUM_SCOPED_SCHEMA_PREPAINT_PIN',p, hashlib.sha256(old.encode()).hexdigest(), '->',
              hashlib.sha256(new.encode()).hexdigest(), flush=True)
    if not args.check:
        if any(p.read_bytes() != old.encode() for p, old in zip(paths, before)):
            raise RuntimeError('source drift during preflight')
        for p, new in zip(paths, after):
            p.write_bytes(new.encode())
        print('SANDIUM_SAT_SCOPED_SCHEMA_PREPAINT_STAGED', flush=True)

if __name__ == '__main__':
    main()
