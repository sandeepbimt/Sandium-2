"""Review-only native component. Compose after the R8 live-update stager."""
from pathlib import Path
import sys

CLOCKS = r'''
// Accept only an entire unambiguous UTC/GMT clock label, never prose.
int SandiumClockMinute(const String& label) {
  if (label.length() != 11)
    return -1;
  const auto digit = [](auto c) { return c >= '0' && c <= '9'; };
  if (label[0] != '(' || label[3] != ':' || label[6] != ' ' ||
      label[10] != ')' || !digit(label[1]) || !digit(label[2]) ||
      !digit(label[4]) || !digit(label[5]))
    return -1;
  const bool zone = (label[7] == 'G' && label[8] == 'M' && label[9] == 'T') ||
                    (label[7] == 'U' && label[8] == 'T' && label[9] == 'C');
  const int hour = 10 * (label[1] - '0') + label[2] - '0';
  const int minute = 10 * (label[4] - '0') + label[5] - '0';
  return zone && hour < 24 && minute < 60 ? 60 * hour + minute : -1;
}
constexpr bool SandiumValidClockTrio(int latest, int middle, int earliest) {
  return earliest >= 0 && latest > middle && middle > earliest;
}
'''
DOM=r'''
const Element* SandiumTimedMain(const Element& node, const Element& body) {
  unsigned budget = 18;
  for (const Element* e = &node; e && e != &body && budget--; e = e->parentElement()) {
    if (SandiumIsMain(*e))
      return e;
    if (e->HasTagName(html_names::kNavTag) || e->HasTagName(html_names::kAsideTag) ||
        e->HasTagName(html_names::kFooterTag) || e->HasTagName(html_names::kFigureTag) ||
        e->HasTagName(html_names::kButtonTag) || e->HasTagName(html_names::kATag) ||
        e->HasTagName(html_names::kFormTag) || e->HasTagName(html_names::kFigcaptionTag) ||
        e->FastHasAttribute(html_names::kContenteditableAttr) ||
        e->FastHasAttribute(html_names::kRoleAttr) ||
        e->FastHasAttribute(html_names::kTabindexAttr) ||
        SandiumHasExplicitSizingConstraint(*e))
      return nullptr;
  }
  return nullptr;
}

bool SandiumHasLiveUpdatesLabel(const Element& h, const Element& body) {
  const Element* main = SandiumTimedMain(h, body);
  if (!main)
    return false;
  const Element* header = h.parentElement();
  unsigned depth = 12;
  while (header && header != main && depth-- &&
         !header->HasTagName(html_names::kHeaderTag))
    header = header->parentElement();
  if (!header || header == main || !header->HasTagName(html_names::kHeaderTag))
    return false;
  unsigned count = 72;
  for (const Element& e : ElementTraversal::DescendantsOf(*header)) {
    if (!count-- || &e == &h)
      break;
    if (e.FastGetAttribute(html_names::kRoleAttr) != "heading" ||
        ElementTraversal::FirstChild(e))
      continue;
    unsigned text = 8;
    if (SandiumReadingText(e, text) == "Live updates,")
      return true;
  }
  return false;
}

// The clock must be a leaf before one and only one H2. Do not read nested
// sublists, or more than a small entry-sized traversal.
int SandiumTimedEntryClock(const Element& e, const Element* prose) {
  if (!e.HasTagName(html_names::kLiTag) ||
      e.FastHasAttribute(html_names::kRoleAttr) ||
      e.FastHasAttribute(html_names::kTabindexAttr) ||
      SandiumHasExplicitSizingConstraint(e))
    return -1;
  unsigned budget = 144, titles = 0;
  int time = -1;
  bool encountered_prose = !prose;
  for (const Element& child : ElementTraversal::DescendantsOf(e)) {
    if (!budget-- || child.HasTagName(html_names::kLiTag))
      return -1;
    if (child.HasTagName(html_names::kH2Tag)) {
      if (++titles != 1 || time < 0)
        return -1;
    } else if (&child == prose) {
      encountered_prose = titles == 1;
    } else if (!titles && child.HasTagName(html_names::kDivTag) &&
               !child.FastHasAttribute(html_names::kRoleAttr) &&
               !child.FastHasAttribute(html_names::kTabindexAttr) &&
               !ElementTraversal::FirstChild(child)) {
      unsigned text_budget = 8;
      const int clock = SandiumClockMinute(SandiumReadingText(child, text_budget));
      if (clock >= 0) {
        if (time >= 0)
          return -1;
        time = clock;
      }
    }
  }
  return titles == 1 && encountered_prose ? time : -1;
}

bool SandiumTimedLiveProse(const Element& p, const Element& body,
                          const Element& heading) {
  const Element* main = SandiumTimedMain(p, body);
  if (!main || SandiumTimedMain(heading, body) != main)
    return false;
  const Element* item = p.parentElement();
  unsigned depth = 12;
  while (item && item != main && depth-- &&
         !item->HasTagName(html_names::kLiTag)) {
    if (item->HasTagName(html_names::kHeaderTag) ||
        item->HasTagName(html_names::kBlockquoteTag))
      return false;
    item = item->parentElement();
  }
  if (!item || item == main || !item->HasTagName(html_names::kLiTag))
    return false;
  const Element* list = item->parentElement();
  if (!list || (!list->HasTagName(html_names::kUlTag) &&
                !list->HasTagName(html_names::kOlTag)))
    return false;
  const int clock = SandiumTimedEntryClock(*item, &p);
  if (clock < 0)
    return false;
  unsigned text_budget = 64;
  if (SandiumReadingText(p, text_budget, true, true).length() < 65)
    return false;
  const Element* prev = ElementTraversal::PreviousSibling(*item);
  const Element* next = ElementTraversal::NextSibling(*item);
  const int before = prev ? SandiumTimedEntryClock(*prev, nullptr) : -1;
  const int after = next ? SandiumTimedEntryClock(*next, nullptr) : -1;
  if (SandiumValidClockTrio(before, clock, after))
    return true;
  const Element* prev2 = prev ? ElementTraversal::PreviousSibling(*prev) : nullptr;
  const Element* next2 = next ? ElementTraversal::NextSibling(*next) : nullptr;
  return (prev2 && SandiumValidClockTrio(SandiumTimedEntryClock(*prev2, nullptr), before, clock)) ||
         (next2 && SandiumValidClockTrio(clock, after, SandiumTimedEntryClock(*next2, nullptr)));
}
'''
def once(s,a,b):
    if s.count(a)!=1 or b in s:
        raise ValueError(f'Unexpected native SAT anchor {a[:65]}')
    return s.replace(a,b,1)
def transform(cc,hh):
    cc=once(cc,'bool SandiumLiveProse(Element& p, const Element& body,',CLOCKS+DOM+'\nbool SandiumLiveProse(Element& p, const Element& body,')
    anchor='''            // Exact dated schema + canonical establish the heading only.
            // They do not establish ownership of any feed prose.
            sandium_live_heading_ = heading;'''
    cc=once(cc,anchor,anchor+'''
            if (SandiumHasLiveUpdatesLabel(element, *document_body))
              sandium_timed_live_heading_ = &element;''')
    marker='''      if (live_pixels) {'''
    cc=once(cc,marker,'''      if (!live_pixels && !legacy && sandium_timed_live_heading_ &&
          sandium_timed_live_heading_->isConnected() &&
          element.HasTagName(html_names::kPTag) &&
          SandiumTimedLiveProse(element, *document_body, *sandium_timed_live_heading_)) {
        live_pixels = 15;
      }
'''+marker)
    cc=once(cc,'  visitor->Trace(sandium_explicit_first_style_parents_);',
            '  visitor->Trace(sandium_timed_live_heading_);\n  visitor->Trace(sandium_explicit_first_style_parents_);')
    hh=once(hh,'  String sandium_live_url_;','  String sandium_live_url_;\n  WeakMember<Element> sandium_timed_live_heading_;')
    return cc,hh
if __name__=='__main__':
    root=Path(sys.argv[1])/'third_party/blink/renderer/core/dom'
    a,b=root/'document.cc',root/'document.h'
    cc,hh=transform(a.read_text(),b.read_text())
    a.write_text(cc); b.write_text(hh)
