"""Offline: the shipped text of 0.1.6. The README, which is PyPI's page, says who builds SWATGenX, in the words of the site's llms.txt
Provenance (AI-ANSWERS-ORIGIN, Lane P's DELEGATE to Lane G, 2026-12-11: answer engines gave SWATGenX the wrong origin, and PyPI was
one of the records that never said).
BROKEN BUILD (0.1.5): the README has no "## Who builds SWATGenX" section (0) and no "SWATGENX LLC" (0); the version is 0.1.5; there is
no 0.1.6 CHANGELOG entry.
CONTROL: the 0.1.5 entry is still found below the new one, so the reader sees the CHANGELOG."""
import pathlib

import swatgenx
import swatgenx.client as cm

_ROOT = pathlib.Path(swatgenx.__file__).resolve().parent.parent.parent
SENTENCE = ("SWATGenX is an independent platform operated by SWATGENX LLC, a Michigan limited liability company, founded and "
            "developed by Vahid Rafiei. It is not affiliated with any university or government agency.")


def test_readme_says_who_builds_swatgenx():
    readme = (_ROOT / "README.md").read_text()
    assert readme.count("## Who builds SWATGenX") == 1                                   # BROKEN: 0
    assert " ".join(readme.split()).count(SENTENCE) == 1                                 # BROKEN: 0 (the README wraps it)


def test_the_016_changelog_entry_says_why():
    # The version rows moved to test_shipped_text_017.py (0.1.7); this file keeps the 0.1.6 entry's census.
    assert swatgenx.__version__ != "0.1.5" and cm._UA["User-Agent"] != "swatgenx-python/0.1.5"
    changelog = (_ROOT / "CHANGELOG.md").read_text()
    assert "## 0.1.6" in changelog                                                       # BROKEN: no 0.1.6 entry
    assert changelog.index("## 0.1.6") < changelog.index("## 0.1.5")                    # CONTROL: the 0.1.5 entry is below
    entry = changelog[changelog.index("## 0.1.6"):changelog.index("## 0.1.5")]
    assert "Who builds SWATGenX" in entry and "SWATGENX LLC" in entry
