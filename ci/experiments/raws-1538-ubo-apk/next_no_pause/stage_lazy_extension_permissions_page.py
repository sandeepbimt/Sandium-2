#!/usr/bin/env python3
"""Defer only the hidden extension site-permission view until first opening."""
import argparse
import hashlib
import json
from pathlib import Path

SPEC = json.loads(r'''[{"p":"chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/extensions/ExtensionsMenuCoordinator.java","b":"421f4e517adcfda9dd51cb89e96a578b49d35326f823f50e2b536eb81f37e06e","a":"4cccc9d1cb1b87cc6109ab7b8dd792ef50509a6532a9c7e33570f45b11319d4f","e":[["import android.view.View;\n","import android.view.View;\nimport android.view.ViewStub;\n"],["    private final PropertyModelChangeProcessor mSitePermissionsPageChangeProcessor;\n","    private @Nullable PropertyModelChangeProcessor mSitePermissionsPageChangeProcessor;\n"],["        // Create the main page property model and bind it to its view.\n        mMainPageModel = new PropertyModel.Builder(ExtensionsMenuProperties.ALL_KEYS).build();\n        setupMainPageModel();\n        mMainPageChangeProcessor =\n                PropertyModelChangeProcessor.create(\n                        mMainPageModel, mContentView, ExtensionsMenuViewBinder::bind);\n\n        // Create the site permissions page property model and bind it to its view.\n        mSitePermissionsPageModel =\n                new PropertyModel.Builder(SitePermissionsPageProperties.ALL_KEYS).build();\n        setupSitePermissionsPageModel();\n        View sitePermissionsView =\n                mContentView.findViewById(R.id.extensions_menu_site_permissions_page);\n        mSitePermissionsPageChangeProcessor =\n                PropertyModelChangeProcessor.create(\n                        mSitePermissionsPageModel,\n                        sitePermissionsView,\n                        SitePermissionsPageViewBinder::bind);\n","        mSitePermissionsPageModel =\n                new PropertyModel.Builder(SitePermissionsPageProperties.ALL_KEYS).build();\n        setupSitePermissionsPageModel();\n\n        // Keep the main menu eager, but build the hidden permissions view only when selected.\n        mMainPageModel = new PropertyModel.Builder(ExtensionsMenuProperties.ALL_KEYS).build();\n        setupMainPageModel();\n        mMainPageChangeProcessor =\n                PropertyModelChangeProcessor.create(\n                        mMainPageModel,\n                        mContentView,\n                        (model, view, key) -> {\n                            if (key == ExtensionsMenuProperties.CURRENT_PAGE\n                                    && model.get(ExtensionsMenuProperties.CURRENT_PAGE)\n                                            == ExtensionsMenuProperties.Page.SITE_PERMISSIONS) {\n                                ensureSitePermissionsPageView();\n                            }\n                            ExtensionsMenuViewBinder.bind(model, view, key);\n                        });\n"],["    private void setupSitePermissionsPageModel() {\n","    private void ensureSitePermissionsPageView() {\n        if (mSitePermissionsPageChangeProcessor != null) return;\n\n        ViewStub stub = mContentView.findViewById(R.id.extensions_menu_site_permissions_page);\n        View sitePermissionsView = stub.inflate();\n        var setProperties = mSitePermissionsPageModel.getAllSetProperties();\n        // Replay the existing model before showing the view. The schema places checked states\n        // before the radio listener, so hydration cannot write a permission or trigger reload.\n        for (var key : SitePermissionsPageProperties.ALL_KEYS) {\n            if (setProperties.contains(key)) {\n                SitePermissionsPageViewBinder.bind(\n                        mSitePermissionsPageModel, sitePermissionsView, key);\n            }\n        }\n        mSitePermissionsPageChangeProcessor =\n                PropertyModelChangeProcessor.create(\n                        mSitePermissionsPageModel,\n                        sitePermissionsView,\n                        SitePermissionsPageViewBinder::bind,\n                        /* performInitialBind= */ false);\n    }\n\n    private void setupSitePermissionsPageModel() {\n"],["        mSitePermissionsPageChangeProcessor.destroy();\n","        if (mSitePermissionsPageChangeProcessor != null) {\n            mSitePermissionsPageChangeProcessor.destroy();\n        }\n"]]},{"p":"chrome/browser/ui/android/extensions/java/res/layout/extensions_menu.xml","b":"5e1fa9f9db4976e72e9ac99f606b18b5645ea8677ec0e28eef87ca1354450ee2","a":"2fcb8d435d743040c720fb16673627d75cab1b5669dbef2960c739b100a8c997","e":[["        <include\n            android:id=\"@+id/extensions_menu_site_permissions_page\"\n            layout=\"@layout/extensions_menu_site_permissions_page\"\n","        <ViewStub\n            android:id=\"@+id/extensions_menu_site_permissions_page\"\n            android:inflatedId=\"@id/extensions_menu_site_permissions_page\"\n            android:layout=\"@layout/extensions_menu_site_permissions_page\"\n"]]}]''')

def digest(data):
    return hashlib.sha256(data).hexdigest()

def transform(source_root):
    result = []
    for entry in SPEC:
        path = source_root / entry["p"]
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected reviewed regular source: {path}")
        raw = path.read_bytes()
        if digest(raw) != entry["b"]:
            raise ValueError(f"Unexpected source hash: {path}")
        source = raw.decode("utf-8")
        for old, new in entry["e"]:
            if source.count(old) != 1:
                raise ValueError(f"Expected exactly one reviewed edit anchor: {path}")
            source = source.replace(old, new, 1)
        reviewed = source.encode("utf-8")
        if digest(reviewed) != entry["a"]:
            raise ValueError(f"Unexpected postimage hash: {path}")
        result.append((path, reviewed))
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("source_root", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    confirmed = transform(args.source_root)
    if not args.check:
        for path, reviewed in confirmed:
            path.write_bytes(reviewed)
    print("SANDIUM_EXTENSION_PERMISSIONS_PAGE_LAZY=1")
    for path, reviewed in confirmed:
        print(digest(reviewed), path)

if __name__ == "__main__":
    main()
