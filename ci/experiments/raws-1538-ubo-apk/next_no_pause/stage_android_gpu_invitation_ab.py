"""Expose only stock GPU invitation as an Android experiment flag (default off).

Pinned to the reviewed Chromium 158.0.8127.42 shape at 52bdd21723d5db0c9ab11716d38feac74828cf84.
This stage belongs only in the isolated QA recipe, not the release recipe.
"""
from pathlib import Path
import sys


FLAG = 'sandium-qa-send-gpu-channel-early'
FLAGS = Path('chrome/browser/about_flags.cc')
METADATA = Path('chrome/browser/flag-metadata.json')
FEATURE = Path('gpu/config/gpu_finch_features.cc')
FLAGS_INCLUDE = '#include "gpu/config/gpu_finch_features.h"'
STOCK_DEFAULT = ('BASE_FEATURE(kSendGPUChannelEarly, base::FEATURE_DISABLED_BY_DEFAULT);')
FLAGS_ANCHOR = '''    {"enable-gpu-rasterization", flag_descriptions::kGpuRasterizationName,
     flag_descriptions::kGpuRasterizationDescription, kOsAll,
     MULTI_VALUE_TYPE(kEnableGpuRasterizationChoices)},
'''
FLAGS_BLOCK = '''#if BUILDFLAG(IS_ANDROID)
    {"sandium-qa-send-gpu-channel-early", "Sandium QA: Early GPU channel",
     "Test the Chromium GPU invitation path for new renderers. "
     "Defaults to off; restart after changing.",
     kOsAndroid, FEATURE_VALUE_TYPE(features::kSendGPUChannelEarly)},
#endif  // BUILDFLAG(IS_ANDROID)
'''
METADATA_ANCHOR = '''  {
    "name": "schedule-window-cleaning",
    "owners": [ "mfiaz@google.com", "clank-tab-dev@google.com" ],
    "expiry_milestone": 152
  },
'''
METADATA_BLOCK = '''  {
    "name": "sandium-qa-send-gpu-channel-early",
    "owners": [ "sandeepbimt@users.noreply.github.com" ],
    "expiry_milestone": 160
  },
'''


def inject(contents, anchor, block, *, after=False):
    if contents.count(anchor) != 1 or FLAG in contents:
        raise ValueError('Unexpected Chromium flag table or duplicate Sandium QA flag')
    return contents.replace(anchor, anchor + block if after else block + anchor, 1)


def stage(src):
    """Preflight both files, then insert; never override Chromium feature defaults."""
    src = Path(src)
    paths = [src / part for part in (FLAGS, METADATA, FEATURE)]
    if any(path.is_symlink() or not path.is_file() for path in paths):
        raise ValueError('QA stage requires ordinary Chromium source files')
    flags, metadata, feature = (path.read_bytes().decode('utf-8') for path in paths)
    if flags.count(FLAGS_INCLUDE) != 1 or feature.count(STOCK_DEFAULT) != 1:
        raise ValueError('Chromium early GPU channel defaults or feature table changed')
    changes = (
        inject(flags, FLAGS_ANCHOR, FLAGS_BLOCK, after=True),
        inject(metadata, METADATA_ANCHOR, METADATA_BLOCK),
    )
    for path, updated in zip(paths, changes):
        path.write_bytes(updated.encode('utf-8'))


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
