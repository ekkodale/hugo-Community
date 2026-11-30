"""Tests for the JSON log formatter.

Regression coverage for the empty-timestamp bug: the formatter previously used
`%f` in time.strftime (invalid), producing an empty/broken timestamp on Linux.
"""

import json
import logging
import re

from server import _JsonFormatter

_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}\+00:00$")


def _record(msg="hello", level=logging.INFO, exc_info=None):
    return logging.LogRecord(
        name="test", level=level, pathname=__file__, lineno=1,
        msg=msg, args=None, exc_info=exc_info,
    )


def test_output_is_valid_json():
    out = _JsonFormatter().format(_record())
    parsed = json.loads(out)
    assert parsed["message"] == "hello"
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "test"


def test_timestamp_is_populated_iso8601_utc():
    parsed = json.loads(_JsonFormatter().format(_record()))
    assert _TIMESTAMP_RE.match(parsed["timestamp"]), parsed["timestamp"]


def test_exception_included_when_present():
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        out = _JsonFormatter().format(_record(exc_info=sys.exc_info()))
    parsed = json.loads(out)
    assert "exception" in parsed
    assert "ValueError: boom" in parsed["exception"]


def test_unicode_message_not_escaped():
    parsed = json.loads(_JsonFormatter().format(_record(msg="Grüße über stdout")))
    assert parsed["message"] == "Grüße über stdout"
