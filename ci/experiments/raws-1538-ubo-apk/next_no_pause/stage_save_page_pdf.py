"""Sandium All Menu PDF shortcut; leaves stock Android print UI in charge."""
from pathlib import Path
import difflib
import sys
import xml.etree.ElementTree as ET

BASE=Path(__file__).resolve().parent
APP="chrome/android/java/"
SRC=APP+"src/org/chromium/chrome/browser/"
PRINTER=SRC+"printing/PrintHelper.java"
DELEGATE=SRC+"tabbed_mode/TabbedAppMenuPropertiesDelegate.java"
ACTIVITY=SRC+"ChromeTabbedActivity.java"
MENU=("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/"
      "chrome/browser/ui/appmenu/SandiumPagedMenu.java")
STRINGS=APP+"res/values/raws_main_settings_strings.xml"
ID="raws_save_page_pdf_menu_id"

def one(s,a,b):
    if s.count(a)!=1:
        raise ValueError(f"Unexpected PDF shortcut anchor: {a[:110]!r} count={s.count(a)}")
    return s.replace(a,b,1)

def printer(s):
    return one(s,"public class PrintHelper {",r"""public class PrintHelper {
    /** Only an existing, regular HTTP(S) web document is eligible for this shortcut. */
    public static boolean canSaveSandiumPageAsPdf(@Nullable Tab tab) {
        if (tab == null || !tab.isInitialized() || tab.isDestroyed() || tab.isClosing()
                || tab.isIncognito() || tab.isNativePage()) {
            return false;
        }
        var contents = tab.getWebContents();
        if (contents == null || contents.isDestroyed()) return false;
        var url = contents.getLastCommittedUrl();
        return url.isValid() && url.equals(tab.getUrl())
                && ("https".equals(url.getScheme()) || "http".equals(url.getScheme()))
                && UserPrefs.get(tab.getProfile()).getBoolean(Pref.PRINTING_ENABLED);
    }

    /** Use the platform preview; never pass the page to a conversion service. */
    public static boolean previewSandiumPageAsPdf(@Nullable Tab tab) {
        if (tab == null || !canSaveSandiumPageAsPdf(tab)) return false;
        var window = tab.getWindowAndroid();
        if (window == null) return false;
        Activity activity = window.getActivity().get();
        if (activity == null || activity.isFinishing() || activity.isDestroyed()
                || !"io.github.sandeepbimt.raws".equals(activity.getPackageName())) {
            return false;
        }
        var controller = PrintingControllerImpl.getInstance(window);
        if (controller == null || controller.isBusy()) return false;
        var contents = tab.getWebContents();
        if (contents == null || contents.isDestroyed()) return false;
        var committedUrl = contents.getLastCommittedUrl();
        String title = pdfJobTitle(tab.getTitle());
        controller.startPrint(new TabPrinter(tab) {
            @Override
            public String getTitle() {
                return title;
            }

            @Override
            public boolean canPrint() {
                return super.canPrint() && canSaveSandiumPageAsPdf(tab)
                        && contents == tab.getWebContents()
                        && committedUrl.equals(contents.getLastCommittedUrl());
            }
        }, new PrintManagerDelegateImpl(activity));
        return true;
    }

    // Never suggest a URL-derived filename; it can contain private session parameters.
    static String pdfJobTitle(@Nullable String input) {
        if (input == null) return "Web page";
        String cleaned = input.replaceAll("[\\p{Cntrl}\\p{Cf}\\\\/:*?\"<>|]", " ").trim();
        cleaned = cleaned.replaceAll("^[. ]+|[. ]+$", "").replaceAll(" +", " ");
        if (cleaned.isEmpty()) return "Web page";
        return cleaned.substring(0, cleaned.offsetByCodePoints(0,
                Math.min(cleaned.codePointCount(0, cleaned.length()), 100)));
    }
""")

def delegate(s):
    anchor="""        // Save and share
        if (shouldShowSaveAndShareItem(
                currentTab, isNativePage, isFileScheme, isContentScheme, url)) {
            modelList.add(
                    buildSaveAndShareItem(
                            currentTab, isNativePage, isFileScheme, isContentScheme, url));
        }

"""
    return one(s,anchor,anchor+"""        if ("io.github.sandeepbimt.raws".equals(mContext.getPackageName())
                && org.chromium.chrome.browser.printing.PrintHelper
                        .canSaveSandiumPageAsPdf(currentTab)) {
            modelList.add(new ListItem(
                    AppMenuHandler.AppMenuItemType.STANDARD,
                    AppMenuItemUtils.buildModelForStandardMenuItem(
                            mContext,
                            getAppMenuItemTheme(),
                            R.id.raws_save_page_pdf_menu_id,
                            R.string.raws_save_page_pdf_menu_title,
                            R.drawable.sharing_print,
                            isMenuIconAtStart())));
        }

""")
def activity(s):
    anchor="        if (id == R.id.raws_exit_menu_id) {"
    return one(s,anchor,"""        if (id == R.id.raws_save_page_pdf_menu_id) {
            if (fromMenu && "io.github.sandeepbimt.raws".equals(getPackageName())
                    && !isFinishing() && !isDestroyed()
                    && !org.chromium.chrome.browser.printing.PrintHelper
                            .previewSandiumPageAsPdf(getActivityTab())) {
                android.widget.Toast.makeText(this, R.string.raws_save_page_pdf_unavailable,
                        android.widget.Toast.LENGTH_SHORT).show();
            }
            return true;
        }
"""+anchor)
def menu(s):
    # Catalog may carry the same native action without spending one of eight
    # compact slots or adding an editor/pinned shortcut option.
    anchor='        keys.remove("extensions_webstore_menu_id");'
    s=one(s,anchor,anchor+'\n        keys.remove("raws_save_page_pdf_menu_id");')
    anchor="    private Set<String> directoryAvailable() {\n        Set<String> available = editableKeys();"
    return one(s,anchor,anchor+"""
        if (mCatalog.containsKey("raws_save_page_pdf_menu_id")) {
            available.add("raws_save_page_pdf_menu_id");
        }""")
def strings(s):
    s=one(s,"</resources>",'''    <item name="raws_save_page_pdf_menu_id" type="id" />
    <string name="raws_save_page_pdf_menu_title">Save page as PDF</string>
    <string name="raws_save_page_pdf_unavailable">Couldn’t open the PDF preview. Try again from the active page.</string>
</resources>''')
    ET.fromstring(s)
    return s

TRANSFORMS={PRINTER:printer,DELEGATE:delegate,ACTIVITY:activity,MENU:menu,STRINGS:strings}
if __name__=="__main__":
    if len(sys.argv)==1:
        patch=[]
        for rel, transform in TRANSFORMS.items():
            pre=(BASE/"upstream"/Path(rel).name).read_text()
            post=transform(pre)
            patch.extend(difflib.unified_diff(pre.splitlines(True),post.splitlines(True),
                                             "a/"+rel,"b/"+rel))
        (BASE/"save-page-pdf-reference.patch").write_text("".join(patch))
    else:
        # Stage only after exact postimage verification in the next normal checkout.
        root=Path(sys.argv[1])
        changes={}
        for rel, fn in TRANSFORMS.items():
            p=root/rel
            if not p.is_file() or p.is_symlink():
                raise ValueError(f"Missing production PDF shortcut file {rel}")
            changes[p]=fn(p.read_text())
        for p,s in changes.items(): p.write_text(s)
