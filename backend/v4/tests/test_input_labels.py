"""Every price-based input research checks ("Same inputs as in testing?" on the Brain page) has a plain name in
frontend/src/lib/luck.js INPUT_LABEL. Live 2026-12-11 the page read "most often atv and how late it follows the S&P":
a new input (atv) was added to research.FEATS without a label, so the raw code reached the screen."""
import re
from pathlib import Path

from backend.v4 import research

LUCK = Path(__file__).resolve().parents[3] / "frontend" / "src" / "lib" / "luck.js"


def test_every_market_input_has_a_plain_label():
    src = LUCK.read_text()
    block = re.search(r"const INPUT_LABEL = \{(.*?)\n\};", src, re.S)
    assert block, "INPUT_LABEL not found in luck.js"
    keys = set(re.findall(r"(?:^|[\s,{])([a-z][a-z0-9_]*):\s*'", block.group(1)))
    missing = [k for k in research.MARKET_KEYS if k not in keys]
    assert not missing, f"add plain names to INPUT_LABEL in luck.js for: {missing}"
