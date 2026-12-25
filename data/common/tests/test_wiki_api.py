# Author: Boxuan Shan, with support from Claude (Anthropic)
# common/tests/test_wiki_api.py
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from common.wiki_api import api_get


class Resp:
    def __init__(self, data, status=200):
        self.status_code, self._data, self.headers = status, data, {}

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


class Session:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    def get(self, url, params, timeout):
        self.calls += 1
        return self.replies.pop(0)


LAG = Resp({"error": {"code": "maxlag", "lag": 12}})


def test_long_maxlag_does_not_use_up_retries():
    s = Session([LAG] * 20 + [Resp({"ok": 1})])
    assert api_get(s, {}, max_retries=3, sleep=lambda w: None) == {"ok": 1}
    assert s.calls == 21


def test_maxlag_gives_up_after_its_own_budget():
    waits = []
    s = Session([LAG] * 100)
    with pytest.raises(RuntimeError, match="lagged"):
        api_get(s, {}, max_lag_wait=120, sleep=waits.append)
    assert sum(waits) >= 120 and s.calls < 100


def test_other_api_errors_still_raise():
    s = Session([Resp({"error": {"code": "badvalue"}})])
    with pytest.raises(RuntimeError, match="badvalue"):
        api_get(s, {}, sleep=lambda w: None)
