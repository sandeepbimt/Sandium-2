"""Move the Web Store to its existing two-column control row on Sandium."""
from pathlib import Path

DIALOG = (
    "chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/"
    "toolbar/extensions/RawSExtensionsManagerDialog.java"
)
TOOLBAR = "chrome/browser/resources/extensions/toolbar.html.ts"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Expected one extensions-control anchor: " + old[:160])
    return text.replace(old, new, 1)


def toolbar(text):
    return once(
        text,
        '<a href="/?sandium=developer" class="sandium-developer-link">Developer options</a>',
        '<a href="/?sandium=manage#sandium-open-store" class="sandium-developer-link">Chrome Web Store</a>',
    )


def dialog(text):
    text = once(text,
        "import org.chromium.content_public.browser.LoadUrlParams;\n",
        "import org.chromium.content_public.browser.LoadUrlParams;\n"
        "import org.chromium.content_public.browser.NavigationHandle;\n")
    text = once(text,
        '    private static final String MANAGE_URL = "chrome://extensions/?sandium=manage";\n',
        '    private static final String MANAGE_URL = "chrome://extensions/?sandium=manage";\n'
        '    private static final String DEVELOPER_URL = "chrome://extensions/?sandium=developer";\n'
        '    private static final String STORE_ACTION_URL = MANAGE_URL + "#sandium-open-store";\n')
    text = once(text, 'setContentDescription("Extension store options")',
                'setContentDescription("Extension actions")')
    text = once(text, """            popup.getMenu().add("Chrome Web Store").setOnMenuItemClickListener(item -> {
                openInBrowser(STORE_URL);
                return true;
            });""", """            popup.getMenu().add("Developer options").setOnMenuItemClickListener(item -> {
                if (!mDestroyed && !mClosing && mOptionsContents == null
                        && !DEVELOPER_URL.equals(mContents.getLastCommittedUrl().getSpec())) {
                    mContents.getNavigationController().loadUrl(
                            new LoadUrlParams(DEVELOPER_URL, PageTransition.AUTO_TOPLEVEL));
                }
                return true;
            });""")
    return once(text, "        mPaintObserver = new WebContentsObserver(mContents) {\n",
        """        mPaintObserver = new WebContentsObserver(mContents) {
            @Override
            public void didFinishNavigationInPrimaryMainFrame(NavigationHandle navigation) {
                if (!navigation.hasCommitted() || !navigation.isSameDocument()
                        || !STORE_ACTION_URL.equals(navigation.getUrl().getSpec())) {
                    return;
                }
                // Interpret only the exact, same-document action from this manager.
                // External pages still open through the normal Sandium tab flow.
                mRoot.post(() -> {
                    if (!mDestroyed && !mClosing && mOptionsContents == null
                            && STORE_ACTION_URL.equals(mContents.getLastCommittedUrl().getSpec())) {
                        openInBrowser(STORE_URL);
                    }
                });
            }

""")


def stage(root):
    pending = []
    for name, transform in ((DIALOG, dialog), (TOOLBAR, toolbar)):
        p = Path(root) / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Unexpected extensions-control owner: " + name)
        pending.append((p, transform(p.read_text())))
    for p, result in pending:
        p.write_text(result)
