"""Fix compact user-script UI and native-Home switcher paint."""
from pathlib import Path

ITEM = "chrome/browser/resources/extensions/item.ts"
TOOLBAR = (
    "chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/"
    "browser/toolbar/top/ToolbarPhone.java"
)


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected exactly one #1627 anchor: " + old)
    return s.replace(old, new, 1)


def scripts(s):
    old = """  protected onCompactUserScriptsChange_(event: Event) {
    const toggle = event.currentTarget as CrToggleElement;
    if (this.canChangeCompactUserScripts_()) {
      this.delegate?.setItemAllowedUserScripts(this.data.id, toggle.checked);
    }
    toggle.checked = this.data.userScriptsAccess.isActive;
  }
"""
    new = """  protected async onCompactUserScriptsChange_(event: Event) {
    const toggle = event.currentTarget as CrToggleElement;
    if (!this.canChangeCompactUserScripts_() || toggle.disabled) {
      toggle.checked = this.data.userScriptsAccess.isActive;
      return;
    }
    const extensionId = this.data.id;
    const desired = toggle.checked;
    toggle.disabled = true;
    try {
      await chrome.developerPrivate.updateExtensionConfiguration({
        extensionId,
        userScriptsAccess: desired,
      });
      const extensions = await chrome.developerPrivate.getExtensionsInfo(
          {includeDisabled: true, includeTerminated: true});
      const applied = extensions.find(item => item.id === extensionId);
      if (this.data.id === extensionId && applied) {
        this.data = {...this.data, userScriptsAccess: applied.userScriptsAccess};
      }
    } catch (error) {
      console.warn('Could not refresh Allow user scripts', error);
    } finally {
      if (this.data.id === extensionId) {
        toggle.checked = this.data.userScriptsAccess.isActive;
      }
      toggle.disabled = false;
    }
  }
"""
    return once(s, old, new)


def repaint(s):
    s = once(s, "mTabSwitcherState == STATIC_TAB && canPaintRawSFlatBar();",
             "mTabSwitcherState == STATIC_TAB && canPaintRawSFlatBar(false);")
    s = once(s, "&& canPaintRawSFlatBar();", "&& canPaintRawSFlatBar(true);")
    s = once(s, "private boolean canPaintRawSFlatBar() {",
             "private boolean canPaintRawSFlatBar(boolean includeNativeHome) {")
    old = """                || isLocationBarShownInNtp()) {
            return false;
        }
        var tab = getToolbarDataProvider().getTab();
"""
    new = """                || (!includeNativeHome && isLocationBarShownInNtp())) {
            return false;
        }
        var tab = getToolbarDataProvider().getTab();
"""
    s = once(s, old, new)
    return s


def stage(src):
    ready = []
    for name, fn in ((ITEM, scripts), (TOOLBAR, repaint)):
        p = Path(src) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Missing #1627 UI source: " + name)
        ready.append((p, fn(p.read_text())))
    for p, data in ready:
        p.write_text(data)
