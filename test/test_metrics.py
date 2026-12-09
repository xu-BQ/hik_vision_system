"""Unit tests for monitor metric summaries."""

import pytest

from hik_vision_system.vision_monitor_node import summarize


def test_empty_metrics_do_not_invent_zero_samples():
    result = summarize([])

    assert result == {
        "count": 0,
        "mean": None,
        "min": None,
        "max": None,
    }


def test_metric_summary_uses_real_values():
    result = summarize([2.0, 4.0, 6.0])

    assert result["count"] == 3
    assert result["mean"] == pytest.approx(4.0)
    assert result["min"] == pytest.approx(2.0)
    assert result["max"] == pytest.approx(6.0)
