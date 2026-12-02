"""Retain real Home favicons as native shortcut models are refreshed/replaced."""
import hashlib
from pathlib import Path

_TILES = (
    "chrome/android/java/src/org/chromium/chrome/browser/suggestions/tile/"
)
RENDERER = _TILES + "TileRenderer.java"
GROUP = _TILES + "TileGroup.java"

# 5f2fa403d3 composed Renderer's exact input: M158 pin, home_favicon,
# raws-pinned-shortcut-icon-after-history-delete, read-saved-icon-first, and
# stage_home_icon_durability. TileGroup is the original M158 source.
INPUTS = {
    RENDERER: "159dca71c3f2ebe4ac4731b0b4dece980d801e56102d6887e9e6f6fac828fe60",
    GROUP: "5e0a6b6723fdfb7a19737d6dc70b6afe2cda92291d87e52f4898d965045a4b99",
}

def _once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Expected exactly one favicon render handoff anchor: " + before)
    return text.replace(before, after, 1)


def renderer(text):
    text = _once(text, """            Profile profile = mProfile;
            mRawSManualShortcutProfile = profile != null && profile.isNativeInitialized()
                            && !profile.isOffTheRecord()
                            && "io.github.sandeepbimt.raws".equals(mContext.getPackageName())
                            && (tile.isCustomLink() || tile.getSource() == TileSource.CUSTOM_LINKS)
                    ? profile : null;
""", """            // The native regular-profile pinned list, not a transient TileSource,
            // decides whether this exact URL belongs in the durable icon store.
            mRawSManualShortcutProfile = getRawSManualShortcutProfile();
""")
    text = _once(text, """    public void updateIcon(final Tile tile, TileGroup.TileSetupDelegate setupDelegate) {
        if (isSearchTile(tile)) {
""", """    public void updateIcon(final Tile tile, TileGroup.TileSetupDelegate setupDelegate) {
        // Retain the last real bitmap before an asynchronous cache miss can
        // replace it during history deletion and a live model refresh.
        cacheRenderedRawSManualShortcutIcon(tile);
        if (isSearchTile(tile)) {
""")
    return _once(
        text, "    public void setTileIconFromBitmap(Tile tile, Bitmap icon) {",
        """    private @Nullable Profile getRawSManualShortcutProfile() {
        Profile profile = mProfile;
        return profile != null && profile.isNativeInitialized() && !profile.isOffTheRecord()
                        && "io.github.sandeepbimt.raws".equals(mContext.getPackageName())
                ? profile : null;
    }

    void cacheRenderedRawSManualShortcutIcon(Tile tile) {
        Profile profile = getRawSManualShortcutProfile();
        if (profile == null || tile.getType() != TileVisualType.ICON_REAL
                || !(tile.getIcon() instanceof RoundedBitmapDrawable drawable)) {
            return;
        }
        Bitmap bitmap = drawable.getBitmap();
        if (bitmap == null || bitmap.isRecycled()) return;
        GURL url = tile.getUrl();
        String ticket = MostVisitedSitesBridge.getRawSManualFaviconTicket(profile, url);
        if (ticket.isEmpty() || !MostVisitedSitesBridge.getRawSManualFavicon(
                profile, url, ticket).isEmpty()) {
            return;
        }
        // This bitmap comes from the current tile, never a generated letter
        // fallback, and native rechecks its exact manual URL and generation.
        String png = encodeRawSManualFavicon(bitmap);
        if (!png.isEmpty()) {
            MostVisitedSitesBridge.saveRawSManualFavicon(profile, url, ticket, png);
        }
    }

    public void setTileIconFromBitmap(Tile tile, Bitmap icon) {""")


def group(text):
    return _once(text, """        List<Tile> oldPersonalizedTiles = mTileSections.get(TileSectionType.PERSONALIZED);

        mTileSections = createTileData(mPendingChanges.siteSuggestions);
""", """        List<Tile> oldPersonalizedTiles = mTileSections.get(TileSectionType.PERSONALIZED);
        if (oldPersonalizedTiles != null) {
            // The observer rebuilds even when the user's saved URL survives the
            // deletion. Preserve an already rendered icon before swapping models.
            for (Tile oldTile : oldPersonalizedTiles) {
                mTileRenderer.cacheRenderedRawSManualShortcutIcon(oldTile);
            }
        }

        mTileSections = createTileData(mPendingChanges.siteSuggestions);
""")


def stage(root):
    pending = []
    for name, transform in ((RENDERER, renderer), (GROUP, group)):
        path = Path(root) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected favicon render handoff source: " + name)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != INPUTS[name]:
            raise ValueError("Wrong exact favicon render handoff preimage: " + name)
        pending.append((path, transform(data.decode("utf-8")).encode("utf-8")))
    for path, data in pending:
        path.write_bytes(data)
