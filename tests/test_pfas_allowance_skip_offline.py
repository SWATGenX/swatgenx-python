"""Offline: the live row test_pfas_stations_huc8 SKIPS on the server's two allowance refusals and on nothing else.

2026-12-18 12:43 UTC the scheduled run went red: the test account had met its monthly allowance of distinct PFAS stations, and
the server answered 429 distinct_station_ceiling, its designed refusal. BROKEN BUILD (the row before this change): the 429
raised SwatGenXError and the row FAILED, so rows 1 and 2 below fail on it (the error escapes instead of a skip).
CONTROLS, which pass on both builds: another 429 (rate_limited), a 403 and a 503 still raise; an answer with stations passes;
an empty answer still fails. The HTTP layer is mocked; nothing touches the network.
"""
import importlib.util
import os

import pytest

import swatgenx as sg
import swatgenx.client as client

_spec = importlib.util.spec_from_file_location("live_public", os.path.join(os.path.dirname(__file__), "test_public.py"))
live = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(live)


class _Resp:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body
        self.text = ""

    def json(self):
        return self._body


def _answer(monkeypatch, status, body):
    monkeypatch.setenv("SWATGENX_API_KEY", "offline-test-key")
    monkeypatch.setattr(client.requests, "request", lambda *a, **k: _Resp(status, body))


def test_1_monthly_ceiling_refusal_skips_with_the_counts(monkeypatch):
    _answer(monkeypatch, 429, {"error_code": "distinct_station_ceiling", "message": "This month's distinct-station ceiling "
                               "for this account would be passed.", "distinct_stations": 990, "distinct_ceiling": 1000,
                               "new_in_request": 40, "plan_kind": "model_plan"})
    with pytest.raises(pytest.skip.Exception) as e:
        live.test_pfas_stations_huc8()
    assert "distinct_station_ceiling" in str(e.value) and "distinct_ceiling=1000" in str(e.value)


def test_2_daily_cap_refusal_skips(monkeypatch):
    _answer(monkeypatch, 429, {"error_code": "daily_station_cap", "message": "Daily cap.", "daily_new": 190,
                               "daily_ceiling": 200, "new_in_request": 40})
    with pytest.raises(pytest.skip.Exception) as e:
        live.test_pfas_stations_huc8()
    assert "daily_station_cap" in str(e.value)


@pytest.mark.parametrize("status,body", [
    (429, {"error_code": "rate_limited", "message": "Too many requests."}),
    (403, {"error_code": "forbidden", "message": "This account lacks map access."}),
    (503, {"error_code": "metering_unavailable", "message": "Usage metering is unavailable."}),
])
def test_control_other_errors_still_fail(monkeypatch, status, body):
    _answer(monkeypatch, status, body)
    with pytest.raises(sg.SwatGenXError) as e:
        live.test_pfas_stations_huc8()
    assert e.value.status == status


def test_control_an_answer_with_stations_passes(monkeypatch):
    _answer(monkeypatch, 200, {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}}]})
    live.test_pfas_stations_huc8()


def test_control_an_empty_answer_still_fails(monkeypatch):
    _answer(monkeypatch, 200, {"type": "FeatureCollection", "features": []})
    with pytest.raises(AssertionError):
        live.test_pfas_stations_huc8()
