"""Register the PDF action once in the page menu shared by both layouts."""
from pathlib import Path
import sys

DELEGATE = Path('chrome/android/java/src/org/chromium/chrome/browser/tabbed_mode/TabbedAppMenuPropertiesDelegate.java')
ID = 'R.id.raws_save_page_pdf_menu_id'

def transform(source):
    first = '        if ("io.github.sandeepbimt.raws".equals(mContext.getPackageName())\n'
    marker = '                        .canSaveSandiumPageAsPdf(currentTab)) {'
    if source.count(marker) != 1 or source.count(ID) != 1:
        raise ValueError('Unexpected PDF menu action')
    middle = source.index(marker)
    start = source.rindex(first, 0, middle)
    end = source.index('\n        }\n\n', middle) + len('\n        }\n\n')
    action = source[start:end]
    if ID not in action or not source.index('    private void populatePageModeMenuWithSubmenus(') < start:
        raise ValueError('PDF action is not in the expected legacy branch')
    shared = '''            populatePageModeMenuWithoutSubmenus(
                    modelList, currentTab, url, isNativePage, isFileScheme, isContentScheme);
        }
    }
'''
    if source.count(shared) != 1:
        raise ValueError('Unexpected page menu branch')
    return (source[:start] + source[end:]).replace(
        shared, shared[:-6] + '\n'
        + '        // The same native PDF action feeds both flat and submenu layouts.\n'
        + action.rstrip() + '\n    }\n', 1)

def stage(root):
    f = root / DELEGATE
    if f.is_symlink():
        raise ValueError('Unexpected menu source symlink')
    f.write_text(transform(f.read_text()))
    print('SANDIUM_PDF_FLAT_MENU_STAGED', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
