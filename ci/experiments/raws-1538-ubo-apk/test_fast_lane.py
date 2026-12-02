"""Exercise the production Fast Lane gate with simulated UI time."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest

import stage_fast_lane as f


class FastLaneTest(unittest.TestCase):
    def test_scheduler_ownership_deadline_and_window_isolation(self):
        source = """
import java.util.ArrayDeque;
import java.util.IdentityHashMap;
import java.util.ArrayList;
class Fixture {
    @interface Nullable {}
    static class WindowAndroid {}
    static class ThreadUtils {
        static final ArrayDeque<Runnable> timers = new ArrayDeque<>();
        static final ArrayDeque<Runnable> posted = new ArrayDeque<>();
        static void assertOnUiThread(){}
        static void postOnUiThread(Runnable item){posted.addLast(item);}
        static void postOnUiThreadDelayed(Runnable item,long delay){
            check(delay==350);timers.addLast(item);
        }
        static void runPosted(){while(!posted.isEmpty())posted.removeFirst().run();}
    }
""" + f.SCHEDULER + """
    static void check(boolean yes){if(!yes)throw new AssertionError();}
    public static void main(String[] args){
        WindowAndroid first=new WindowAndroid(), second=new WindowAndroid();
        ArrayList<Integer> seen=new ArrayList<>();
        RawSFastLane.postOptional(first,()->seen.add(1));
        Runnable old=RawSFastLane.begin(first);
        RawSFastLane.postOptional(first,()->seen.add(3));
        RawSFastLane.postOptional(second,()->seen.add(2));
        check(seen.equals(java.util.List.of(1,2)));
        check(RawSFastLane.isActive(first) && !RawSFastLane.isActive(second));
        Runnable current=RawSFastLane.begin(first);
        old.run();
        check(ThreadUtils.timers.size()==1 && ThreadUtils.posted.isEmpty());
        current.run(); current.run();
        check(!RawSFastLane.isActive(first) && ThreadUtils.posted.size()==1);
        ThreadUtils.runPosted();
        Runnable staleTimer=ThreadUtils.timers.removeFirst();
        RawSFastLane.begin(first);
        staleTimer.run();
        check(RawSFastLane.isActive(first));
        for(int i=4;i<14;i++){
            int value=i;
            RawSFastLane.postOptional(first,()->seen.add(value));
        }
        check(ThreadUtils.posted.size()==2 && seen.size()==3);
        ThreadUtils.timers.removeFirst().run();
        ThreadUtils.runPosted();
        check(!RawSFastLane.isActive(first));
        for(int i=0;i<13;i++)check(seen.get(i)==i+1);
    }
}
"""
        with tempfile.TemporaryDirectory() as where:
            fixture = Path(where) / "Fixture.java"
            fixture.write_text(source)
            subprocess.run(["java", str(fixture)], check=True)

    def test_replay_exact_pipeline_inputs(self):
        from wallpaper_preview_home import feed
        from stage_home_search_backing import stage as backing
        from stage_home_search_cover import stage as cover
        kit = Path(__file__).resolve().parent
        root = kit.parents[2]
        recipe = json.loads((root / "raws-adblock/production-restore-recipe.json")
                            .read_text())["files"]
        with tempfile.TemporaryDirectory() as where:
            where = Path(where)
            subprocess.run(["git", "init", "-q", where], check=True)
            for name in f.INPUTS:
                target = where / name
                target.parent.mkdir(parents=True)
                key = recipe[name]["after_sha256"]
                target.write_bytes((root / "raws-adblock/production-postimages" / key)
                                   .read_bytes())
            # These are the only earlier pipeline overlays touching the three
            # input files. The production stager independently seals all hashes.
            for patch in ("disable-home-wordmark-amber-glow.patch",
                          "raws-top-toolbar-glide-and-home-shortcuts.patch",
                          "raws-home-wallpaper-light-mode.patch",
                          "raws-pinned-shortcut-icon-after-history-delete.patch"):
                subprocess.run(["git", "-C", where, "apply", "--whitespace=error",
                                *["--include=" + name for name in f.INPUTS], kit / patch],
                               check=True)
            path = where / f.FEED
            path.write_text(feed(path.read_text()))
            backing(where)
            cover(where)
            f.stage(where)
            self.assertIn("rawsCommitFastLane(navigation);", (where / f.TAB).read_text())
            self.assertIn("RawSFastLane.isActive(mFastLaneWindow)", (where / f.NTP).read_text())
            self.assertIn("ui.post(() -> scheduleOptionalArtwork.accept(",
                          (where / f.FEED).read_text())
            with self.assertRaises(ValueError):
                f.stage(where)


if __name__ == "__main__":
    unittest.main()
