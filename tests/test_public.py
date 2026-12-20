"""Guest-tier live tests — run against the production API, no account or key needed.

These are the public subset of the SWATGenX two-doors QA gate. They exercise every
no-auth function in the package against https://www.swatgenx.com, so a green run
means both the client and the live service are healthy. Authenticated paths
(orders, downloads) are covered by a private gate on the server side.

Run: pip install pytest && pytest tests/ -v
"""
import os

import pytest
import requests

import swatgenx as sg

# groundwater_at needs an account's API key (the well-record endpoint is signed-in only since 2026-09-25). CI passes a
# dedicated test account's key as the SWATGENX_API_KEY secret; without it these two tests SKIP rather than fail.
needs_key = pytest.mark.skipif(not os.environ.get("SWATGENX_API_KEY"), reason="SWATGENX_API_KEY not set")


def test_catalog_unfiltered():
    # The public example list is curated and its size changes (51 to 42 on 2026-12-18). The floor catches an empty or
    # truncated list, not a curation change.
    models = sg.catalog()
    assert len(models) >= 30
    m = models[0]
    assert {"site_no", "vpuid", "state", "n_channels"} <= set(m)


def test_catalog_state_filter():
    models = sg.catalog(state="FL")
    assert models and all(m["state"] == "FL" for m in models)


def test_catalog_calibrated_only():
    """RATCHET: every model the filter returns is advertised as calibrated. The list may be empty
    (CAL-EXAMPLE-TEXT, Lane P 2026-10-27), and the old 'models and' turned that into a failure."""
    models = sg.catalog(calibrated_only=True)
    # 0.1.2: 'calibrated' means what the website shows (calibration_advertised), not 'a record exists'
    assert all(m.get("calibration_advertised") for m in models)


def test_catalog_channel_bounds():
    models = sg.catalog(min_channels=100, max_channels=600)
    assert models and all(100 <= m["n_channels"] <= 600 for m in models)


def test_a_calibrated_card_returns_its_record_and_another_returns_none():
    """Replaces the 2026-10-27 test that failed on purpose when cards carried calibration again (2026-12-17). It holds with no
    calibrated card and with many. CONTROL: Michigan's 04112500 is served. BROKEN: a client that returns None for every card, or a
    record for every card."""
    assert any(m["site_no"] == "04112500" for m in sg.catalog(state="MI"))
    models = sg.catalog()
    shown = [m for m in models if m.get("calibration_advertised")]
    bare = [m for m in models if not m.get("calibration")]
    assert shown or bare
    for m in shown[:3]:
        assert (sg.calibration(m["site_no"]) or {}).get("cal_daily_nse") is not None, m["site_no"]
    for m in bare[:3]:
        assert sg.calibration(m["site_no"]) is None, m["site_no"]


def test_the_readme_does_not_count_calibrated_cards():
    """The README is PyPI's page and changes only with a release, so it makes no claim that a catalog update can falsify.
    BROKEN (0.1.7): 'no example card carries one today', false since 2026-12-17."""
    with open(os.path.join(os.path.dirname(__file__), "..", "README.md"), encoding="utf-8") as f:
        text = f.read()
    assert "sg.calibration(site_no)" in text                     # the control: the line is there
    assert "no example card" not in text


def test_calibration_nonexistent_returns_none():
    assert sg.calibration("00000000") is None


@needs_key
def test_groundwater_at_michigan():
    well = sg.groundwater_at(42.73, -84.55)
    assert well.get("found") and well.get("well_id")


@needs_key
def test_groundwater_at_pennsylvania():
    well = sg.groundwater_at(40.602, -75.471)
    assert well.get("found") and well.get("well_id")


def test_groundwater_at_open_ocean_clean_error():
    with pytest.raises(sg.SwatGenXError):
        sg.groundwater_at(30.0, -60.0)


def test_groundwater_summary():
    s = sg.groundwater_summary()
    assert "by_state" in s


def test_pfas_summary():
    s = sg.pfas_summary()
    assert s.get("stations", 0) > 5000


# The server's two allowance refusals on the PFAS map routes for a keyed caller (one monthly set of distinct stations per
# account, shared by its API keys and its AI-agent sign-ins, plus a daily cap on stations new to the month). A refusal is
# the allowance working, not the client or the service failing: the row SKIPS and prints the counts.
PFAS_ALLOWANCE_CODES = {"distinct_station_ceiling", "daily_station_cap"}


def pfas_allowance_refusal(e):
    """The refusal's counts when `e` is one of the two allowance refusals, else None (so the error is raised)."""
    d = e.detail if isinstance(e.detail, dict) else {}
    if e.status != 429 or d.get("error_code") not in PFAS_ALLOWANCE_CODES:
        return None
    keys = ("error_code", "distinct_stations", "distinct_ceiling", "new_in_request", "daily_new", "daily_ceiling")
    return ", ".join(f"{k}={d[k]}" for k in keys if k in d)


@needs_key
def test_pfas_stations_huc8():
    # 2026-12-18 12:43 UTC: the test account met its monthly allowance and this row went red on the service's own designed
    # refusal. It SKIPS on that refusal only; any other error, and an empty answer, still fail.
    try:
        fc = sg.pfas_stations(huc8="04050006")
    except sg.SwatGenXError as e:
        counts = pfas_allowance_refusal(e)
        if counts is None:
            raise
        pytest.skip(f"test account at its PFAS station allowance ({counts}); the refusal is the server's designed answer")
    assert len(fc.get("features") or []) > 0


def test_pfas_stations_without_a_key_says_a_key_is_needed(monkeypatch):
    """0.1.3: /api/pfas/stations answers 401 to a keyless call since 2026-11-01 15:00 UTC. BROKEN BUILD (0.1.2): the
    keyless call returned a 25-station preview, so this row did not raise; against today's server 0.1.2 raises 401 too, which
    is why the offline file test_pfas_stations_key.py carries the evidence (it fails on 0.1.2: no api_key parameter)."""
    monkeypatch.delenv("SWATGENX_API_KEY", raising=False)
    with pytest.raises(sg.SwatGenXError) as e:
        sg.pfas_stations(huc8="04050006")
    assert e.value.status == 401 and "needs an API key" in str(e.value)


def test_access_info_ladder():
    # 0.1.4: the site is invitation only since 2026-11-07 and its plans API answers 404; access_info() returns the rules, never raises
    # (0.1.3 raised SwatGenXError('not_found') here, the scheduled run of 2026-11-07 12:58 UTC).
    info = sg.access_info()
    assert {"source", "paid_plans", "free_account", "api_key"} <= set(info), info


def test_client_requires_key(monkeypatch):
    # Client falls back to SWATGENX_API_KEY, which CI sets; clear it so this still tests the no-key path.
    monkeypatch.delenv("SWATGENX_API_KEY", raising=False)
    with pytest.raises(sg.SwatGenXError, match="API key"):
        sg.Client(api_key="")


def test_client_bad_key_auth_guidance():
    with pytest.raises(sg.SwatGenXError):
        sg.Client(api_key="not-a-real-key").whoami()


def test_access_info_reads_the_live_plans():
    """0.1.2: the plans come from /api/billing/plans. BROKEN BUILD (0.1.1): a typed ladder with a
    'guest' tier and 'extended access'; no paid_plans key."""
    a = sg.access_info()
    names = {p["plan"] for p in a["paid_plans"]}
    # 0.1.3: compared with the live payload itself, never with typed names (the plans were renamed on 2026-11-01:
    # 'Starter'/'MAX' -> 'Developer'/'Developer Pro', and 0.1.2's typed control failed daily from then on).
    r = requests.get(f"{sg.client.BASE}/api/billing/plans", timeout=60)
    if r.status_code == 404:
        # 0.1.4: invitation only, plans not sold online. CONTROL: the live API really answers 404 (read above), so the empty list is
        # the site's state and not a reader that saw nothing.
        # 0.1.5 re-pin (was startswith("Plans are not sold online")): the MCP server's get_access_info source.
        assert names == set() and a["source"].startswith("Accounts are by invitation"), a
    else:
        assert r.status_code == 200, r.status_code
        want = {x.get("display_name") or x.get("plan_name") for x in r.json().get("plans") or []}
        assert want and names == want, (names, want)      # CONTROL: the live payload was read, and non-empty
    text = str(a).lower()
    assert "extended access" not in text and "guest" not in text and "$" not in text and "price" not in str(a["paid_plans"])


def test_groundwater_at_without_a_key_says_a_key_is_needed(monkeypatch):
    """A keyless call must say the endpoint needs a key, never 'invalid or revoked' (no key was sent)."""
    monkeypatch.delenv("SWATGENX_API_KEY", raising=False)
    with pytest.raises(sg.SwatGenXError) as e:
        sg.groundwater_at(42.73, -84.55)
    assert e.value.status == 401 and "needs an API key" in str(e.value)
