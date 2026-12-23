import argparse, hashlib, json
from pathlib import Path
EDITS=json.loads(r'''[["    private static final Object REBIND = new Object();","    private static final Object REBIND = new Object();\n    private static final Object ORDINAL_ONLY = new Object();"],["            // What can change inside a card while the drawer is open is its selection, which the\n            // adapter rebinds itself.\n            return true;\n        }\n    }","            // Selection is rebound by the adapter. Moves can change the visible rank.\n            return oldPosition == newPosition;\n        }\n\n        @Override\n        public Object getChangePayload(int oldPosition, int newPosition) {\n            return ORDINAL_ONLY;\n        }\n    }"],["            notifyItemRemoved(index);\n            return true;","            notifyItemRemoved(index);\n            int shifted = mTabs.size() - index;\n            if (shifted > 0 && mGrid) notifyItemRangeChanged(index, shifted, ORDINAL_ONLY);\n            return true;"],["            holder.bind(mTabs.get(position), mTabs.get(position).getId() == mSelectedId);\n        }","            holder.bind(mTabs.get(position), mTabs.get(position).getId() == mSelectedId);\n            holder.bindOrdinal(position);\n        }\n\n        @Override\n        public void onBindViewHolder(Holder holder, int position, List<Object> payloads) {\n            if (!payloads.isEmpty()) {\n                boolean ordinalOnly = true;\n                for (Object payload : payloads) ordinalOnly &= payload == ORDINAL_ONLY;\n                if (ordinalOnly) {\n                    holder.bindOrdinal(position);\n                    return;\n                }\n            }\n            onBindViewHolder(holder, position);\n        }"],["            private final TextView mUrl;\n","            private final TextView mUrl;\n            private final @Nullable TextView mOrdinal;\n"],["                mUrl = row.findViewWithTag(\"url\");\n","                mUrl = row.findViewWithTag(\"url\");\n                mOrdinal = row.findViewWithTag(\"ordinal\");\n"],["            void bind(Tab tab, boolean selected) {","            void bindOrdinal(int position) {\n                if (mOrdinal != null) mOrdinal.setText(Integer.toString(position + 1));\n            }\n\n            void bind(Tab tab, boolean selected) {"]]''')
CARD=json.loads(r'''[["top.setPadding(dp(9), 0, dp(1), 0);","top.setPadding(dp(7), 0, 0, 0);"],["title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);","title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);"],["titleParams.setMarginStart(dp(7));","titleParams.setMarginStart(dp(5));"],["        close.setTag(\"close\");\n","        close.setTag(\"close\");\n        close.setScaleType(ImageView.ScaleType.FIT_CENTER);\n        close.setPadding(dp(10), dp(10), dp(10), dp(10));\n"],["        return card;","        // Overlay the rank without changing card, picture, or footer geometry.\n        TextView ordinal = new TextView(mActivity);\n        ordinal.setTag(\"ordinal\");\n        ordinal.setTextColor(0xFFB7B7BD);\n        ordinal.setTextSize(TypedValue.COMPLEX_UNIT_SP, 9);\n        ordinal.setSingleLine(true);\n        ordinal.setIncludeFontPadding(false);\n        ordinal.setPadding(dp(4), dp(2), dp(4), dp(2));\n        ordinal.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);\n        GradientDrawable badge = new GradientDrawable();\n        badge.setCornerRadius(dp(4));\n        badge.setColor(0xD9212125);\n        ordinal.setBackground(badge);\n        FrameLayout.LayoutParams ordinalParams = new FrameLayout.LayoutParams(\n                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,\n                Gravity.BOTTOM | Gravity.RIGHT);\n        ordinalParams.rightMargin = dp(9);\n        ordinalParams.bottomMargin = dp(8);\n        card.addView(ordinal, ordinalParams);\n        return card;"]]''')

REL=Path("chrome/android/java/src/org/chromium/chrome/browser/SandiumFrostedTabsDrawer.java")
BEFORE="491572bd2eaf2ae1324fc1873a94368f49e0c174e00aeb875dba2669cb8888f6"
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def apply(s, edits):
    for old,new in edits:
        if s.count(old)!=1: raise ValueError("Unexpected anchor: "+old)
        s=s.replace(old,new,1)
    return s
def transform(s):
    if digest(s)!=BEFORE: raise ValueError("Unexpected Frosted source SHA-256")
    s=apply(s,EDITS)
    i=s.index("    private FrameLayout newCard() {")
    j=s.index("\n    }\n",i)+7
    return s[:i]+apply(s[i:j],CARD)+s[j:]
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--check", action="store_true")
    args=p.parse_args()
    path=args.root/REL
    if path.is_symlink() or not path.is_file(): raise ValueError("Expected regular source")
    data=transform(path.read_bytes().decode("utf-8"))
    if not args.check: path.write_bytes(data.encode())
    print("SANDIUM_FROSTED_CARD_POLISH_STAGED",digest(data))

