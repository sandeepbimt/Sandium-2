"""Host regression checks, no APK/CI. Pass the pinned Chromium TileGroup.java as argv[1]."""
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import stage_home_favicon_render_handoff as handoff
import stage_home_icon_durability as durability
import stage_home_shortcut_tiles as art

KIT = Path(__file__).resolve().parent
IMAGES = KIT.parents[2] / "raws-adblock" / "production-postimages"
RENDER_INPUT = "176bb605339e7e0b71c88be0d83ad6b8ba92a0851bf0ab358a3d964561bac6a9"


def section(text, begin, after):
    start = text.index(begin)
    return text[start:text.index(after, start)]


def replay(folder, group):
    for name, data in [
        (art.PATH, (IMAGES / art.BEFORE).read_bytes()),
        (handoff.RENDERER, (IMAGES / RENDER_INPUT).read_bytes()),
        (handoff.GROUP, group.read_bytes()),
    ]:
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
    for patch in (
        "raws-pinned-shortcut-icon-after-history-delete.patch",
        "raws-pinned-shortcut-read-saved-icon-first.patch",
    ):
        subprocess.run(
            ["git", "apply", f"--include={handoff.RENDERER}", str(KIT / patch)],
            cwd=folder, check=True,
        )
    p = folder / handoff.RENDERER
    p.write_text(durability.renderer(p.read_text()))
    handoff.stage(folder)
    art.stage(folder)


def run_java(folder, name, code):
    dest = folder / (name + ".java")
    dest.write_text(code)
    subprocess.run(["java", str(dest)], check=True)


def test_paint(folder, view):
    paint = section(view, "    private void updateRawSShortcutColor()", "    private static class RawSStarterArtwork")
    run_java(folder, "TilePaint", """class TilePaint {
        @interface Nullable {}
        static class Bitmap {
            enum Config { HARDWARE, ARGB }
            final int w,h,c;
            Bitmap(int w,int h,int c) { this.w=w;this.h=h;this.c=c; }
            int getWidth(){return w;}
            int getHeight(){return h;}
            boolean isRecycled(){return false;}
            Config getConfig(){return Config.ARGB;}
            int getPixel(int x,int y){return c;}
        }
        static class Color {
            static final int TRANSPARENT=0;
            static int alpha(int c){return c>>>24;}
            static int red(int c){return (c>>>16)&255;}
            static int green(int c){return (c>>>8)&255;}
            static int blue(int c){return c&255;}
        }
        record RoundedBitmapDrawable(Bitmap bitmap) {
            Bitmap getBitmap(){return bitmap;}
            void setCornerRadius(float r){check(r==12);}
            void setAntiAlias(boolean b){check(b);}
            void setFilterBitmap(boolean b){check(b);}
        }
        record BitmapDrawable(Bitmap bitmap){Bitmap getBitmap(){return bitmap;}}
        static class RoundedBitmapDrawableFactory {
            static RoundedBitmapDrawable create(Resources r,Bitmap b){return new RoundedBitmapDrawable(b);}
        }
        static class Resources {
            float density=1;
            Resources getDisplayMetrics(){return this;}
        }
        Resources getResources(){return new Resources();}
        static class GradientDrawable {
            int color;
            void setColors(int[] a){color=a[0];}
            void setStroke(int w,int c){}
        }
        static class View {
            Object background,drawable;
            float alpha=1;
            Object getDrawable(){return drawable;}
            void setBackground(Object b){background=b;}
            void setAlpha(float a){alpha=a;}
        }
        static class TileVisualType { static final int ICON_REAL=1; }
        static class Url {
            String spec;
            String getSpec(){return spec;}
        }
        static class Data {final Url url=new Url();}
        static class RawSStarterArtwork {
            static final Bitmap[] ICONS={
                new Bitmap(144,144,0xff0866ff),new Bitmap(144,144,0xfffd0966),
                new Bitmap(144,144,0xff000000),new Bitmap(144,144,0xffffffff)};
        }
        View mIconBackgroundView=new View(), mIconView=new View();
        Data mData=new Data();
        GradientDrawable mRawSShortcutBacking=new GradientDrawable();
        Bitmap mRawSLastShortcutArtwork;
        int mRawSLastShortcutType=-1, mRawSIconType=0;
    """ + paint + """
        static void check(boolean b){if(!b)throw new AssertionError();}
        public static void main(String[] args){
            String[] starters={"https://www.facebook.com/","https://www.instagram.com/",
                "https://x.com/","https://chromewebstore.google.com/category/extensions"};
            for(int i=0;i<4;i++){
                var t=new TilePaint();
                t.mData.url.spec=starters[i];t.updateRawSShortcutColor();
                check(t.mIconView.alpha==0);
                check(((RoundedBitmapDrawable)t.mIconBackgroundView.background).getBitmap()
                        ==RawSStarterArtwork.ICONS[i]);
            }
            for(String url:new String[]{"http://x.com/","https://x.com/a",
                "https://x.com.example/","https://x.com/?id=1"}){
                check(rawSStarterIndex(url)==-1);
            }
            var t=new TilePaint();
            t.mData.url.spec="https://example.test/";
            t.mRawSIconType=TileVisualType.ICON_REAL;
            Bitmap black=new Bitmap(72,72,0xff000000);
            var original=new RoundedBitmapDrawable(black);
            t.mIconView.drawable=original;t.updateRawSShortcutColor();
            check(t.mIconView.drawable==original && t.mIconView.alpha==0);
            check(((RoundedBitmapDrawable)t.mIconBackgroundView.background).getBitmap()==black);
            t.mIconView.drawable=new RoundedBitmapDrawable(new Bitmap(32,32,0xff0654fe));
            t.updateRawSShortcutColor();
            check(t.mIconView.alpha==1 && t.mRawSShortcutBacking.color==0xff0654fe);
            t.mIconView.drawable=new BitmapDrawable(new Bitmap(32,32,0xff000000));
            t.updateRawSShortcutColor();
            check(t.mRawSShortcutBacking.color==0xff000000);
            t.mIconView.drawable=new RoundedBitmapDrawable(new Bitmap(32,32,0xffffffff));
            t.updateRawSShortcutColor();
            check(t.mRawSShortcutBacking.color==0xffffffff);
            t.mIconView.drawable=new BitmapDrawable(new Bitmap(64,64,0));
            t.updateRawSShortcutColor();
            check(t.mIconView.alpha==1 && t.mRawSShortcutBacking.color==0xff30343b);
            t.mRawSIconType=0;
            t.mIconView.drawable=new BitmapDrawable(new Bitmap(64,64,0xffff0000));
            t.updateRawSShortcutColor();
            check(t.mRawSShortcutBacking.color==0xff30343b);
            System.out.println("Starter URLs, real rounded/monochrome art, fallback and re-render passed");
        }
    }""")


def test_upgrade(folder, renderer, group):
    edge = section(renderer, "    private static int rawSIconEdge(", "    private @Nullable Profile")
    upgrade = section(renderer, "        private void requestShortcutIconUpgrade(", "        private void requestHistoryIcon")
    publish = section(group, "                public void maybePublishRawSShortcutIcon(", "                @Override\n                public Runnable createIconLoadCallback")
    run_java(folder, "Upgrade", """
    import java.lang.ref.WeakReference;
    import java.util.List;
    import java.util.function.BooleanSupplier;
    class Upgrade {
        record Bitmap(int edge) {
            int getWidth(){return edge;}
            int getHeight(){return edge;}
            boolean isRecycled(){return false;}
        }
        static class Profile {}
        record Drawable(Bitmap bitmap){}
        static class Tile {
            Drawable icon=new Drawable(new Bitmap(16));
            Drawable getIcon(){return icon;}
            record Url(String spec) {String getSpec(){return spec;}}
            Url url=new Url("https://example.test/");
            Url getUrl(){return url;}
            void setIconType(int iconType){}
        }
        static class SuggestionsTileView {
            static int rawSStarterIndex(String url){return "https://x.com/".equals(url)?2:-1;}
        }
        static class TileGroup {
            interface TileSetupDelegate {
                void maybePublishRawSShortcutIcon(Tile tile, BooleanSupplier apply);
            }
        }
        interface Callback {void result(Bitmap b,int c,boolean f,int type);}
        static class ImageFetcher {
            Callback pending;
            void makeLargeIconRequest(Tile.Url url,int size,Callback callback){
                if(size!=48)throw new AssertionError();pending=callback;
            }
        }
        static class MostVisitedSitesBridge {
            static int wrote;
            static void saveRawSManualFavicon(Profile p, Tile.Url u, String t, String png){
                if(!"ticket".equals(t))throw new AssertionError();
                wrote=Integer.parseInt(png);
            }
        }
        Profile mRawSManualShortcutProfile=new Profile();
        String mRawSFaviconTicket="ticket";
        Bitmap latest=new Bitmap(16);
        int overrideEncoded=-1;
        Bitmap readSavedManualShortcutIcon(Tile t){return latest;}
        String encodeRawSManualFavicon(Bitmap b){return ""+(overrideEncoded < 0 ? b.edge : overrideEncoded);}
        Bitmap decodeRawSManualFavicon(String png){return new Bitmap(Integer.parseInt(png));}
        void setTileIconFromBitmap(Tile t,Bitmap b){t.icon=new Drawable(b);}
        ImageFetcher mImageFetcher=new ImageFetcher();
        Tile active=new Tile();
        boolean mRawSShortcutIconsDestroyed=false;
        int count;
        interface Observer {void onTileIconChanged(Tile tile);}
        Observer mObserver=(tile)->count++;
        List<Tile> findTilesForUrl(Tile.Url url){return active==null ? List.of() : List.of(active);}
        TileGroup.TileSetupDelegate delegate=new TileGroup.TileSetupDelegate(){
    """ + publish + """
        };
    """ + edge + upgrade + """
        static void check(boolean b){if(!b)throw new AssertionError();}
        void go(int candidate){
            Tile old=active;
            requestShortcutIconUpgrade(old,new Bitmap(16),delegate);
            check(old.icon.bitmap.edge==16);
            mImageFetcher.pending.result(candidate==0?null:new Bitmap(candidate),0,false,1);
        }
        public static void main(String[] args){
            var a=new Upgrade();a.go(0);check(a.count==0 && a.active.icon.bitmap.edge==16);
            a.go(32);check(a.count==0 && a.active.icon.bitmap.edge==16);
            a.latest=null;a.go(96);check(a.count==0);
            a.latest=new Bitmap(16);a.mRawSShortcutIconsDestroyed=true;a.go(96);check(a.count==0);
            a.mRawSShortcutIconsDestroyed=false;
            var old=a.active;
            a.requestShortcutIconUpgrade(old,old.icon.bitmap,a.delegate);
            a.active=new Tile();
            a.mImageFetcher.pending.result(new Bitmap(96),0,false,1);
            check(a.count==0 && old.icon.bitmap.edge==16);
            a.active=old;
            a.requestShortcutIconUpgrade(old,old.icon.bitmap,a.delegate);
            old.icon=new Drawable(new Bitmap(56));
            a.mImageFetcher.pending.result(new Bitmap(96),0,false,1);
            check(a.count==0 && old.icon.bitmap.edge==56);
            old.icon=new Drawable(new Bitmap(16));
            a.latest=new Bitmap(96);a.go(64);check(a.count==0);
            a.latest=new Bitmap(16);a.overrideEncoded=12;
            a.go(96);check(a.count==1 && old.icon.bitmap.edge==96 && MostVisitedSitesBridge.wrote==0);
            var b=new Upgrade();b.go(96);
            check(b.count==1 && b.active.icon.bitmap.edge==96 && MostVisitedSitesBridge.wrote==96);
            b.mImageFetcher.pending=null;b.requestShortcutIconUpgrade(b.active,new Bitmap(96),b.delegate);
            check(b.mImageFetcher.pending==null);
            b.active.url=new Tile.Url("https://x.com/");
            b.requestShortcutIconUpgrade(b.active,new Bitmap(16),b.delegate);
            check(b.mImageFetcher.pending==null);
            System.out.println("Saved-first, sharper local art, missed/late callbacks and no downgrade passed");
        }
    }""")


def main():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        replay(folder, Path(sys.argv[1]))
        view, renderer, group = [(folder / p).read_text() for p in (art.PATH, handoff.RENDERER, handoff.GROUP)]
        assert "title.setMaxLines(2);" in view
        assert "mRawSShortcutIconsDestroyed = true;" in group
        assert renderer.index("setTileIconFromBitmap(current, saved);") < renderer.index("requestShortcutIconUpgrade(current, saved, setupDelegate);")
        test_paint(folder, view)
        test_upgrade(folder, renderer, group)


if __name__ == "__main__":
    main()
