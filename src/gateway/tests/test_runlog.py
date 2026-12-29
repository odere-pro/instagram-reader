import re
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from gateway.runlog import LOG, run_log, safe_trace
from kernel.models import Segment

pytestmark = pytest.mark.req("RS-19")

FIXED = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
KEY = "sk-log-secret-41"
ANSWER = {"start_s": "private words of the reel"}


def fixed() -> datetime:
    return FIXED


def boom() -> Exception:
    try:
        raise RuntimeError(f"boom with {KEY}")
    except RuntimeError as error:
        return error


def bad_answer() -> ValidationError:
    with pytest.raises(ValidationError) as caught:
        Segment.model_validate(ANSWER)
    return caught.value


def test_the_file_name_holds_the_utc_time_and_the_reel(tmp_path: Path) -> None:
    with run_log(tmp_path / "logs", "abc123", now=fixed) as path:
        assert path == tmp_path / "logs" / "20260102T030405Z-abc123.log"
        assert path.is_file()


def test_a_local_clock_is_written_as_utc(tmp_path: Path) -> None:
    plus_two = timezone(timedelta(hours=2))
    with run_log(tmp_path, "abc123", now=lambda: FIXED.astimezone(plus_two)) as path:
        assert path.name == "20260102T030405Z-abc123.log"


def test_a_second_run_in_the_same_second_gets_its_own_file(tmp_path: Path) -> None:
    with run_log(tmp_path, "abc123", now=fixed) as first:
        pass
    with run_log(tmp_path, "abc123", now=fixed) as second:
        pass
    assert first != second
    assert first.is_file() and second.is_file()


def test_each_line_holds_a_utc_time_a_level_and_the_text(tmp_path: Path) -> None:
    with run_log(tmp_path, "abc123", now=fixed) as path:
        LOG.info("step %s done", "Fetch the Reel")
        LOG.warning("careful")
    lines = path.read_text().splitlines()
    assert re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ INFO step Fetch the Reel done", lines[0]
    )
    assert lines[1].endswith("Z WARNING careful")


def test_a_secret_never_reaches_the_file(tmp_path: Path) -> None:
    with run_log(tmp_path, "abc123", secrets=[KEY, ""], now=fixed) as path:
        LOG.info("header Bearer %s", KEY)
        LOG.error("failed\n%s", safe_trace(boom()))
    text = path.read_text()
    assert KEY not in text
    assert "[hidden]" in text
    assert "RuntimeError" in text


def test_nothing_is_written_after_the_run(tmp_path: Path) -> None:
    with run_log(tmp_path, "abc123", now=fixed) as path:
        LOG.info("inside")
    LOG.info("outside")
    assert path.read_text().count("\n") == 1


def test_a_log_line_with_no_open_run_prints_nothing(capsys) -> None:
    LOG.warning("nobody listens")
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""


def test_the_trace_names_the_file_and_the_error(tmp_path: Path) -> None:
    trace = safe_trace(boom())
    assert "test_runlog.py" in trace
    assert trace.splitlines()[-1].startswith("RuntimeError: boom with")


def test_the_trace_of_a_bad_answer_holds_no_text_of_the_answer() -> None:
    trace = safe_trace(bad_answer())
    assert "private words" not in trace
    assert "ValidationError" in trace
    assert "end_s" in trace and "missing" in trace
