"""Saved, origin-scoped color corrections in Lens Appearance."""
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

APP = "chrome/android/java/"
LENS = APP + "src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java"
LAYOUT = APP + "res/layout/raws_global_shield_sheet.xml"
STRINGS = APP + "res/values/raws_lens_strings.xml"
JAVA = APP + "src/org/chromium/chrome/browser/settings/RawsProtectionCopy.java"
JNI = "chrome/browser/chrome_browser_main_android.cc"
HDR = "chrome/browser/raws/raws_color_session.h"
CPP = "chrome/browser/raws/raws_color_session.cc"
# Native color mode/target stage must run first. Its ColorEligible check is
# deliberately independent of Dark Pages but observes forced-colors eligibility.
SESSION_PINS = {
    HDR: "30b32703763a48943b93853b3424aaa141382abe440ddd8c25f2b5756ad1f7b1",
    CPP: "1dcf11ac03df13c60e8c644723b889d4977449963258d2379effdb0a490d1e97",
}


def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError("Expected one color-reset anchor: " + a[:110])
    return s.replace(a, b, 1)


ROW = """            <LinearLayout android:id="@+id/raws_lens_color_corrections"
                android:layout_width="match_parent" android:layout_height="wrap_content"
                android:orientation="horizontal" android:gravity="center_vertical"
                android:baselineAligned="true" android:visibility="gone"
                android:paddingStart="8dp" android:paddingEnd="4dp">
                <TextView android:id="@+id/raws_lens_color_correction_count"
                    android:layout_width="0dp" android:layout_height="wrap_content"
                    android:layout_weight="1" android:paddingVertical="2dp"
                    android:textColor="@color/raws_shields_secondary" android:textSize="11sp"
                    android:accessibilityLiveRegion="polite" />
                <Button android:id="@+id/raws_lens_reset_color_corrections"
                    style="?android:attr/borderlessButtonStyle"
                    android:layout_width="wrap_content" android:layout_height="wrap_content"
                    android:background="?android:attr/selectableItemBackground"
                    android:minHeight="32dp" android:minWidth="72dp"
                    android:paddingHorizontal="8dp" android:paddingVertical="2dp"
                    android:text="@string/raws_lens_color_reset_action" android:textSize="11sp"
                    android:contentDescription="@string/raws_lens_color_reset_title"
                    android:textAllCaps="false" android:textColor="@color/raws_lens_inline_accent" />
            </LinearLayout>
"""

RULE_STRINGS = """    <plurals name="raws_lens_color_correction_count">
        <item quantity="one">%1$d color correction</item>
        <item quantity="other">%1$d color corrections</item>
    </plurals>
    <string name="raws_lens_color_reset_action">Reset</string>
    <string name="raws_lens_color_reset_title">Reset site corrections?</string>
    <string name="raws_lens_color_reset_message">Remove saved color corrections for %1$s?</string>
    <string name="raws_lens_color_reset_confirm">Reset corrections</string>
    <string name="raws_lens_color_reset_unavailable">Could not reset site corrections</string>
"""

LENS_METHODS = """    private void configureSavedColorCorrections() {
        View row = mContent.findViewById(R.id.raws_lens_color_corrections);
        row.setVisibility(View.GONE);
        var contents = mSiteWebContents;
        if (contents == null || !stillOwnsSite()) return;
        String document = RawsProtectionCopy.savedColorDocumentToken(contents);
        if (document.isEmpty()) return;
        int count = RawsProtectionCopy.countSavedColorCorrections(contents, document);
        if (count <= 0) return;
        TextView label = row.findViewById(R.id.raws_lens_color_correction_count);
        label.setText(row.getResources().getQuantityString(
                R.plurals.raws_lens_color_correction_count, count, count));
        row.findViewById(R.id.raws_lens_reset_color_corrections)
                .setOnClickListener(view -> showResetColorConfirmation(contents, document));
        row.setVisibility(View.VISIBLE);
    }

    private void showResetColorConfirmation(WebContents contents, String document) {
        var tab = mSiteTab;
        var url = mCommittedSiteUrl;
        Context context = mContent.getContext();
        var activity = ContextUtils.activityFromContext(context);
        if (!isCurrent() || !stillOwnsSite() || contents != mSiteWebContents || tab == null
                || url == null || activity == null || !ElementAction.isResumed(activity)
                || mResetColorConfirmation != null
                || RawsProtectionCopy.countSavedColorCorrections(contents, document) <= 0) {
            return;
        }
        // Same native alert/theme as Restore elements. No picker session.
        var dialog = new AlertDialog.Builder(context, R.style.ThemeOverlay_BrowserUI_AlertDialog)
                .setTitle(R.string.raws_lens_color_reset_title)
                .setMessage(context.getString(R.string.raws_lens_color_reset_message, url.getHost()))
                .setPositiveButton(R.string.raws_lens_color_reset_confirm, (ignored, which) -> {
                    if (!isCurrent() || !stillOwnsSite() || contents != mSiteWebContents
                            || !ElementAction.isResumed(activity)) return;
                    if (!RawsProtectionCopy.resetSavedColorCorrections(contents, document)) {
                        Toast.makeText(context, R.string.raws_lens_color_reset_unavailable,
                                Toast.LENGTH_SHORT).show();
                    }
                    configureSavedColorCorrections();
                })
                .setNegativeButton(android.R.string.cancel, null)
                .create();
        mResetColorConfirmation = dialog;
        dialog.setOnDismissListener(ignored -> {
            if (mResetColorConfirmation == dialog) mResetColorConfirmation = null;
        });
        dialog.show();
    }

"""

JAVA_WRAPPERS = """    /** Browser-derived document identity, independent of the ad blocker. */
    public static String savedColorDocumentToken(WebContents contents) {
        ThreadUtils.assertOnUiThread();
        return LibraryLoader.getInstance().isInitialized()
                ? RawsProtectionCopyJni.get().savedColorDocumentToken(contents) : "";
    }

    public static int countSavedColorCorrections(WebContents contents, String document) {
        ThreadUtils.assertOnUiThread();
        return LibraryLoader.getInstance().isInitialized()
                ? RawsProtectionCopyJni.get().countSavedColorCorrections(contents, document) : 0;
    }

    public static boolean resetSavedColorCorrections(WebContents contents, String document) {
        ThreadUtils.assertOnUiThread();
        return LibraryLoader.getInstance().isInitialized()
                && RawsProtectionCopyJni.get().resetSavedColorCorrections(contents, document);
    }

"""

JAVA_NATIVES = """        @JniType("std::string")
        String savedColorDocumentToken(@JniType("content::WebContents*") WebContents contents);
        int countSavedColorCorrections(@JniType("content::WebContents*") WebContents contents,
                @JniType("std::string") String document);
        boolean resetSavedColorCorrections(@JniType("content::WebContents*") WebContents contents,
                @JniType("std::string") String document);
"""

NATIVE_BRIDGE = """static std::string JNI_RawsProtectionCopy_SavedColorDocumentToken(
    content::WebContents* contents) {
  auto* session = ColorSession(contents);
  return session ? session->SavedRulesDocumentToken() : std::string();
}

static jint JNI_RawsProtectionCopy_CountSavedColorCorrections(
    content::WebContents* contents, const std::string& document) {
  auto* session = ColorSession(contents);
  return session ? session->CountSavedCurrentSite(document) : 0;
}

static bool JNI_RawsProtectionCopy_ResetSavedColorCorrections(
    content::WebContents* contents, const std::string& document) {
  auto* session = ColorSession(contents);
  return session && session->ResetSavedCurrentSite(document);
}

"""

NATIVE_METHODS = """content::RenderFrameHost* RawSColorSession::SavedRulesFrame() const {
  auto* contents = web_contents();
  if (!ColorEligible(contents) ||
      contents->GetVisibility() != content::Visibility::VISIBLE) {
    return nullptr;
  }
  auto* frame = contents->GetPrimaryMainFrame();
  auto* profile = Profile::FromBrowserContext(frame->GetBrowserContext());
  return profile && !profile->IsOffTheRecord() && !profile->ShutdownStarted()
             ? frame : nullptr;
}

std::string RawSColorSession::SavedRulesDocumentToken() const {
  auto* frame = SavedRulesFrame();
  return frame ? frame->GetEmbeddingToken()->ToString() : std::string();
}

int RawSColorSession::CountSavedCurrentSite(const std::string& document) const {
  auto* frame = SavedRulesFrame();
  if (!frame || document.empty() ||
      frame->GetEmbeddingToken()->ToString() != document) {
    return 0;
  }
  auto* profile = Profile::FromBrowserContext(frame->GetBrowserContext());
  const auto& store = ElementColorRuleStore::ForProfile(*profile);
  return static_cast<int>(store.Read(frame->GetLastCommittedOrigin()).size());
}

bool RawSColorSession::ResetSavedCurrentSite(const std::string& document) {
  auto* frame = SavedRulesFrame();
  // A chooser with an uncommitted preview/rollback owns its own lifecycle.
  if (!frame || request_ || document.empty() ||
      frame->GetEmbeddingToken()->ToString() != document) {
    return false;
  }
  auto* profile = Profile::FromBrowserContext(frame->GetBrowserContext());
  auto& store = ElementColorRuleStore::ForProfile(*profile);
  const auto origin = frame->GetLastCommittedOrigin();
  const auto weak_document = frame->GetWeakDocumentPtr();
  const auto embedding = *frame->GetEmbeddingToken();
  const auto weak_session = lifetime_.GetWeakPtr();
  // The existing store schedules persistence itself. Its pref observers can
  // synchronously tear down this session or replace the current document.
  if (store.Read(origin).empty() || !store.Reset(origin)) return false;
  if (!weak_session) return true;
  auto* current = weak_document.AsRenderFrameHostIfValid();
  if (current && current == weak_session->SavedRulesFrame() &&
      current->GetEmbeddingToken() == embedding) {
    weak_session->StopRestore();
    mojo::AssociatedRemote<wire::RawSColorCorrector> remote;
    current->GetRemoteAssociatedInterfaces()->GetInterface(&remote);
    remote->Clear(embedding, ++weak_session->store_generation_, base::DoNothing());
  }
  return true;
}

"""


def lens(s):
    s = once(s, "    private @Nullable AlertDialog mClearConfirmation;\n",
             "    private @Nullable AlertDialog mClearConfirmation;\n"
             "    private @Nullable AlertDialog mResetColorConfirmation;\n")
    anchor = "        if (mOpeningTab != null) mOpeningTab.addObserver(mOpeningTabLifetime);\n"
    s = once(s, "        configureColorCorrection();\n" + anchor,
             "        configureColorCorrection();\n        configureSavedColorCorrections();\n" + anchor)
    s = once(s, "    private void configureColorCorrection() {\n",
             LENS_METHODS + "    private void configureColorCorrection() {\n")
    return once(s, "        mClearConfirmation = null;\n        if (confirmation != null) confirmation.dismiss();\n",
                "        mClearConfirmation = null;\n        if (confirmation != null) confirmation.dismiss();\n"
                "        var resetColors = mResetColorConfirmation;\n"
                "        mResetColorConfirmation = null;\n"
                "        if (resetColors != null) resetColors.dismiss();\n")


def transform(name, s):
    if name == LENS:
        return lens(s)
    if name == LAYOUT:
        anchor = '        </LinearLayout>\n        <Button android:id="@+id/raws_lens_more"'
        return once(s, anchor, ROW + anchor)
    if name == STRINGS:
        return once(s, "</resources>", RULE_STRINGS + "</resources>")
    if name == JAVA:
        s = once(s, "    /** Starts non-mutating preview. Callback contains only an opaque native session. */",
                 JAVA_WRAPPERS + "    /** Starts non-mutating preview. Callback contains only an opaque native session. */")
        return once(s, "    interface Natives {\n", "    interface Natives {\n" + JAVA_NATIVES)
    if name == JNI:
        anchor = "static void JNI_RawSElementColorController_OnDarkPolicyChanged("
        return once(s, anchor, NATIVE_BRIDGE + anchor)
    if name == HDR:
        s = once(s, "  ~RawSColorSession() override;\n", "  ~RawSColorSession() override;\n"
                 "  std::string SavedRulesDocumentToken() const;\n"
                 "  int CountSavedCurrentSite(const std::string& document) const;\n"
                 "  bool ResetSavedCurrentSite(const std::string& document);\n")
        return once(s, "  explicit RawSColorSession(content::WebContents*);\n",
                    "  explicit RawSColorSession(content::WebContents*);\n"
                    "  content::RenderFrameHost* SavedRulesFrame() const;\n")
    if name == CPP:
        s = once(s, "#include <vector>\n",
                 '#include <vector>\n\n#include "base/functional/callback_helpers.h"\n')
        anchor = "RawSColorSession::~RawSColorSession() = default;\n\n"
        return once(s, anchor, anchor + NATIVE_METHODS)
    raise ValueError("Unexpected color reset file: " + name)


def stage(src):
    src = Path(src)
    result = {}
    for name in (LENS, LAYOUT, STRINGS, JAVA, JNI, HDR, CPP):
        path = src / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Expected regular color-reset owner: " + name)
        raw = path.read_bytes()
        if name in SESSION_PINS and sha256(raw).hexdigest() != SESSION_PINS[name]:
            raise ValueError("Run the exact #1671 native color mode stage before color reset: " + name)
        if name == STRINGS and sha256(raw).hexdigest() != "281d2d31b62733553d4d0946bb938f949fa7b1c61ce5318b686ad0a195bb3372":
            raise ValueError("Expected reviewed Lens resources before site reset")
        result[path] = transform(name, raw.decode())
        if name == STRINGS and sha256(result[path].encode()).hexdigest() != "5fc01f5e59c15fad28e381e807187dd82494e6bc0b7673e432190b17be641f66":
            raise ValueError("Wrong reviewed saved-color reset resource result")
        if name in (LAYOUT, STRINGS):
            ET.fromstring(result[path])
    for path, data in result.items():
        path.write_text(data)
