"""Every test runs on an empty data folder of its own (GA_DATA), set before the package is imported."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="ga-test-"))
os.environ["GA_DATA"] = str(TMP)
for name in ("BOL_CLIENT_ID", "BOL_CLIENT_SECRET", "BOL_SITE_ID", "CF_LIVE_BASE_URLS", "AWIN_FEED", "DAISYCON_FEED"):
    os.environ.pop(name, None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def clean_data():
    for x in TMP.iterdir():
        shutil.rmtree(x) if x.is_dir() else x.unlink()
    yield TMP
