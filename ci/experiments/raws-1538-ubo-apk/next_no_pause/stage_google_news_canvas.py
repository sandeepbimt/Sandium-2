"""Theme the measured public Google News home route using the existing product guard."""
from pathlib import Path
import sys

ENGINE=Path("third_party/blink/renderer/core/css/style_engine.cc")
ROUTE_GUARD='(host == "news.google.com" && (path == "/home" || path == "/home/"))'
ANCHOR='  const bool finance_canvas =\n'
HOOK=r'''  if (product && host == "news.google.com") {
    // Google News owns different surfaces than Search. Keep Search and the
    // other product routes untouched; do not paint article images or controls.
    static constexpr char kNewsRules[] = R"SANDIUM_NEWS(
@media screen and (forced-colors: none) {
  html, body { background-color:#121212 !important; color:#dedede !important; }
  :is(header,[role=banner]):has(a[href^="https://accounts.google.com/"]) {
    background-color:#121212 !important;
    color:#dedede !important;
    border-color:#383838 !important;
  }
  [role=tab]:not(:has(img,picture,video)) {
    color:#dedede !important;
    border-color:#383838 !important;
  }
  [role=tab][aria-selected=true]:not(:has(img,picture,video)) {
    background-color:#232323 !important;
    border-color:#757575 !important;
  }
}
)SANDIUM_NEWS";
    const AtomicString news_key("sandium-google-news-canvas-v1");
    if (!sandium_google_news_sheet_active_) {
      sandium_google_news_sheet_active_ = true;
      auto* news_contents = MakeGarbageCollected<StyleSheetContents>(
          MakeGarbageCollected<CSSParserContext>(document));
      news_contents->ParseString(String::FromUtf8(std::string_view(
          kNewsRules, sizeof(kNewsRules) - 1)));
      InjectSheet(news_key, news_contents, WebCssOrigin::kUser);
    }
  } else if (sandium_google_news_sheet_active_) {
    sandium_google_news_sheet_active_ = false;
    RemoveInjectedSheet(AtomicString("sandium-google-news-canvas-v1"),
                        WebCssOrigin::kUser);
  }
'''
def transform(cc,h):
    if cc.count(ANCHOR)!=1 or cc.count(ROUTE_GUARD)!=1:
        raise ValueError("Expected exact reviewed Google-product stage")
    if 'sandium_google_news_sheet_active_' in cc or 'sandium_google_news_sheet_active_' in h:
        raise ValueError("News stage already present")
    state="  bool sandium_google_finance_sheet_active_ = false;\n"
    if h.count(state)!=1:
        raise ValueError("Expected exact reviewed Google Finance state")
    return cc.replace(ANCHOR,HOOK+ANCHOR,1),h.replace(state,state+"  bool sandium_google_news_sheet_active_ = false;\n",1)
def stage(root):
    paths=[root/ENGINE,root/ENGINE.with_suffix('.h')]
    if any(p.is_symlink() or not p.is_file() for p in paths): raise ValueError("Missing renderer sources")
    alt=transform(*(p.read_text() for p in paths))
    for p,x in zip(paths,alt,strict=True):p.write_text(x)
    print("SANDIUM_GOOGLE_NEWS_CANVAS_STAGED")
if __name__=="__main__":stage(Path(sys.argv[1]))
