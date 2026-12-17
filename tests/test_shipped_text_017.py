"""Offline: 0.1.7 calls the build routes by their current names (API-NAMES-CLEANUP; Lane P's DECIDED
API-NAMES-FOUR-CLIENT-ALIASES-KEPT, 2026-12-14: 0.1.1 to 0.1.6 send the old four, which stay served as aliases for them).
order() POSTs to /api/model-builds/gauge or /api/model-builds/watershed, status() and orders() read /api/model-builds[/<id>]:
the same server endpoints as before, so the replies are unchanged.
BROKEN BUILD (0.1.6): the three methods send /api/model-settings, /api/model-settings/explorer-watershed and
/api/model-orders[/<id>]; client.py names old paths 5 times (the four calls and wait()'s docstring) and the new ones 0 times;
the version is 0.1.6; there is no 0.1.7 CHANGELOG entry.
CONTROL, green on both builds: the same source reader finds old and new paths in a fixture written in the client's call forms
(and the 0.1.6 entry stays below the new one)."""
import pathlib
import re

import swatgenx
import swatgenx.client as cm

_ROOT = pathlib.Path(swatgenx.__file__).resolve().parent.parent.parent
OLD = ("/api/model-settings/explorer-watershed", "/api/model-settings", "/api/model-orders")


def _sent(monkeypatch, call):
    seen = []
    monkeypatch.setattr(cm, "_request", lambda method, path, **kw: seen.append((method, path)) or {"status": "success"})
    call(cm.Client.__new__(cm.Client))
    return seen


def test_order_posts_to_the_current_build_routes(monkeypatch):
    def gauge(c):
        c.api_key = "k"
        c.order(usgs_station="01234567")

    def huc12(c):
        c.api_key = "k"
        c.order(huc12_outlet="040700070609")
    assert _sent(monkeypatch, gauge) == [("POST", "/api/model-builds/gauge")]          # BROKEN: /api/model-settings
    assert _sent(monkeypatch, huc12) == [("POST", "/api/model-builds/watershed")]      # BROKEN: .../explorer-watershed


def test_status_and_orders_read_the_current_build_routes(monkeypatch):
    def both(c):
        c.api_key = "k"
        c.status(" o1 ")
        c.orders()
    assert _sent(monkeypatch, both) == [("GET", "/api/model-builds/o1"), ("GET", "/api/model-builds")]   # BROKEN: model-orders


def _paths(src):
    return re.findall(r"/api/model-[a-z-]+(?:/[a-z-]+)?", src)


def test_the_client_names_no_old_build_route():
    src = (_ROOT / "src" / "swatgenx" / "client.py").read_text()
    assert [p for p in _paths(src) if p.startswith(OLD)] == []                          # BROKEN: 5 old paths
    assert {"/api/model-builds/gauge", "/api/model-builds/watershed", "/api/model-builds"} <= set(_paths(src))  # BROKEN: none


def test_control_the_same_reader_sees_old_and_new_paths_in_the_clients_call_forms():
    fixture = ('_request("POST", "/api/model-settings/explorer-watershed", key=k)\n'
               '_request("GET", f"/api/model-orders/{str(order_id).strip()}", key=k)\n'
               '_request("POST", "/api/model-builds/gauge", key=k)\n'
               '_request("GET", f"/api/model-builds/{str(order_id).strip()}", key=k)\n')
    found = _paths(fixture)
    assert [p for p in found if p.startswith(OLD)] == ["/api/model-settings/explorer-watershed", "/api/model-orders"]
    assert [p for p in found if not p.startswith(OLD)] == ["/api/model-builds/gauge", "/api/model-builds"]


def test_version_is_017_and_the_changelog_says_why():
    assert swatgenx.__version__ == "0.1.7" and 'version = "0.1.7"' in (_ROOT / "pyproject.toml").read_text()
    assert cm._UA["User-Agent"] == "swatgenx-python/0.1.7"
    changelog = (_ROOT / "CHANGELOG.md").read_text()
    assert "## 0.1.7" in changelog                                                       # BROKEN: no 0.1.7 entry
    assert changelog.index("## 0.1.7") < changelog.index("## 0.1.6")                    # CONTROL: the 0.1.6 entry is below
    entry = " ".join(changelog[changelog.index("## 0.1.7"):changelog.index("## 0.1.6")].split())   # the CHANGELOG wraps
    for words in ("/api/model-builds/gauge", "/api/model-builds/watershed", "/api/model-builds", "still answer for now",
                  "upgrade to 0.1.7"):
        assert words in entry, words
    assert "until you upgrade" not in entry   # Lane S SHOULD 12-14: a PyPI release is permanent, the aliases are reviewed
