"""Replace five tab grip positions with a fine left-to-right position slider."""
from pathlib import Path
import sys

CHROME = Path('chrome/android/java/src/org/chromium/chrome/browser')
ACTIVITY = CHROME / 'ChromeTabbedActivity.java'
SETTINGS = CHROME / 'appearance/settings/AppearanceSettingsFragment.java'
STRINGS = Path('chrome/android/java/res/values/raws_main_settings_strings.xml')


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Unexpected grip slider anchor: {old!r}')
    return source.replace(old, new, 1)


def activity(s):
    s = once(s, 'new RawSTabGripStyle(3, 3, 0xFFA8C7FA, 20);',
            'new RawSTabGripStyle(50, 3, 0xFFA8C7FA, 20);')
    s = once(s, '            position = Math.max(1, Math.min(5, position));',
            '            position = Math.max(0, Math.min(100, position));')
    s = once(s, '            return new RawSTabGripStyle(p.getInt("position", DEFAULT.position),',
            '''            int position = p.contains("position_percent")
                    ? p.getInt("position_percent", DEFAULT.position)
                    : RawSTabGripPolicy.legacyPercent(p.getInt("position", 3));
            return new RawSTabGripStyle(position,''')
    s = once(s, '                    .putInt("position", position).putInt("thickness", thickness)',
            '                    .putInt("position_percent", position).putInt("thickness", thickness)')
    return once(s, '''        static float center(float width, float left, float right, int position) {
            if (right <= left) return width / 2f;
            float middle = Math.max(left, Math.min(right, width / 2f));
            return position <= 3 ? left + (middle - left) * (position - 1) / 2f
                    : middle + (right - middle) * (position - 3) / 2f;
        }''', '''        static int legacyPercent(int position) {
            return 25 * (Math.max(1, Math.min(5, position)) - 1);
        }

        static float center(float width, float left, float right, int position) {
            if (right <= left) return width / 2f;
            float middle = Math.max(left, Math.min(right, width / 2f));
            int percent = Math.max(0, Math.min(100, position));
            return percent <= 50 ? left + (middle - left) * percent / 50f
                    : middle + (right - middle) * (percent - 50) / 50f;
        }''')


def settings(s):
    s = once(s, '        private final android.widget.Button[] positions = new android.widget.Button[5];',
            '        private final android.widget.SeekBar position;')
    s = once(s, '                    float cx = dp(22) + (width - dp(44)) * (style.position() - 1) / 4f;',
            '                    float cx = dp(22) + (width - dp(44)) * style.position() / 100f;')
    start = s.index('            label(R.string.raws_tab_grip_position);')
    end = s.index('            thickness = slider(', start)
    old = s[start:end]
    if 'rows.addView(positionRow);' not in old or 'positions[i] = button;' not in old:
        raise ValueError('Unexpected grip position picker')
    s = once(s, old, '''            position = slider(R.string.raws_tab_grip_position, 100, value -> {
                style = new org.chromium.chrome.browser.ChromeTabbedActivity.RawSTabGripStyle(
                        value, style.thickness(), style.color(), style.transparency());
                render();
            });
            // The slider tracks physical left to right, as the preview does, in RTL too.
            position.setLayoutDirection(android.view.View.LAYOUT_DIRECTION_LTR);
''')
    start = s.index('            for (int i = 0; i < positions.length; ++i) {')
    end = s.index('            thickness.setProgress(', start)
    return once(s, s[start:end], '            position.setProgress(style.position());\n')


def strings(s):
    return once(s, '    <string name="raws_tab_grip_position_number">Position %1$d</string>\n', '')


def stage(root):
    files = [(root / path, fn) for path, fn in
             ((ACTIVITY, activity), (SETTINGS, settings), (STRINGS, strings))]
    if any(path.is_symlink() for path, _ in files):
        raise ValueError('Unexpected symbolic link in grip slider sources')
    output = [(path, fn(path.read_text())) for path, fn in files]
    for path, data in output:
        path.write_text(data)
    print('SANDIUM_GRIP_POSITION_SLIDER_STAGED', flush=True)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
