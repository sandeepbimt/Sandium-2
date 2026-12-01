"""Preserve manually pinned icons independently of history processing."""
from pathlib import Path

STORE = "components/ntp_tiles/custom_links_store.cc"
RENDER = (
    "chrome/android/java/src/org/chromium/chrome/browser/suggestions/tile/TileRenderer.java"
)

def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError("Expected one Home icon anchor: " + a)
    return s.replace(a, b, 1)

def store(s):
    s = once(s, "constexpr size_t kMaxRawSFaviconCount = 32;",
             "constexpr size_t kMaxRawSFaviconCount = 200;")
    return once(
        s, """  // Revoke in-flight icon writes before notifying any shortcut-list observers.
  if (custom_links_list_pref_ == prefs::kCustomLinksListMobile) {
    ReconcileRawSFavicons(prefs_, links, /*revoke_pending_requests=*/true);
  }
""", """  if (custom_links_list_pref_ == prefs::kCustomLinksListMobile) {
    // A list rewrite (including deletion of history-derived rows) is not
    // deletion of a manual shortcut. Keep pending saves for retained pins.
    bool removed_manual_url = false;
    for (const auto& item : prefs_->GetList(custom_links_list_pref_)) {
      const auto* row = item.GetIfDict();
      if (!row || row->FindBool(kDictionaryKeyIsMostVisited).value_or(false)) {
        continue;
      }
      const auto* old_url = row->FindString(kDictionaryKeyUrl);
      if (!old_url) {
        continue;
      }
      bool retained = false;
      for (const auto& link : links) {
        if (!link.is_most_visited && link.url.spec() == *old_url) {
          retained = true;
          break;
        }
      }
      if (!retained) {
        removed_manual_url = true;
        break;
      }
    }
    ReconcileRawSFavicons(prefs_, links, removed_manual_url);
  }
""")

def renderer(s):
    start = s.index("    private static String encodeRawSManualFavicon(Bitmap icon) {")
    end = s.index("\n    }\n", start) + len("\n    }\n")
    return once(s, s[start:end], """    private static String encodeRawSManualFavicon(Bitmap icon) {
        if (icon.isRecycled()) return "";
        int edge = Math.max(icon.getWidth(), icon.getHeight());
        if (edge <= 0) return "";
        final int maxNewPngBytes = 12 * 1024;
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int maxEdge = Math.min(edge, RAWS_FAVICON_MAX_DIMENSION);
                maxEdge > 0; maxEdge /= 2) {
            Bitmap bounded = icon;
            if (maxEdge < edge) {
                float scale = (float) maxEdge / edge;
                bounded = Bitmap.createScaledBitmap(icon,
                        Math.max(1, Math.round(icon.getWidth() * scale)),
                        Math.max(1, Math.round(icon.getHeight() * scale)), true);
            }
            bytes.reset();
            if (bounded.compress(Bitmap.CompressFormat.PNG, 100, bytes)
                    && bytes.size() <= maxNewPngBytes) {
                return Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP);
            }
        }
        return "";
    }
""")

def stage(root):
    items = []
    for name, transform in ((STORE, store), (RENDER, renderer)):
        p = Path(root) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Unexpected Home favicon source: " + name)
        items.append((p, transform(p.read_text())))
    for p, new in items:
        p.write_text(new)
