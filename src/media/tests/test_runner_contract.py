import os
import subprocess
import sys

import pytest

from media.fakes import FakeRunner
from media.ports import Runner
from media.runner import SubprocessRunner

pytestmark = pytest.mark.req("RS-25")

ARGS = [sys.executable, "-c", "print('hi')"]


@pytest.fixture(params=["fake", "real"])
def runner(request: pytest.FixtureRequest) -> Runner:
    if request.param == "fake":
        return FakeRunner([subprocess.CompletedProcess(ARGS, 0, stdout="hi\n", stderr="")])
    return SubprocessRunner()


def test_run_gives_a_completed_process_with_text_output(runner: Runner) -> None:
    result = runner.run(ARGS)
    assert isinstance(result, subprocess.CompletedProcess)
    assert result.returncode == 0
    assert result.stdout.strip() == "hi"


def test_a_failed_run_gives_a_code_and_does_not_raise() -> None:
    failing = [sys.executable, "-c", "raise SystemExit(3)"]
    fake = FakeRunner([subprocess.CompletedProcess(failing, 3, stdout="", stderr="")])
    for runner in (fake, SubprocessRunner()):
        assert runner.run(failing).returncode == 3


def test_the_fake_records_each_call_and_runs_out() -> None:
    fake = FakeRunner([subprocess.CompletedProcess(ARGS, 0, stdout="", stderr="")])
    fake.run(ARGS)
    assert fake.calls == [ARGS]
    with pytest.raises(IndexError):
        fake.run(ARGS)


def test_output_that_is_not_utf8_does_not_raise() -> None:
    noisy = [sys.executable, "-c", "import sys; sys.stderr.buffer.write(bytes([255, 254]))"]
    result = SubprocessRunner().run(noisy)
    assert result.returncode == 0
    assert len(result.stderr) == 2


def test_a_tool_never_reads_the_input_of_the_caller() -> None:
    reader, writer = os.pipe()
    os.write(writer, b"next reel id")
    os.close(writer)
    kept = os.dup(0)
    os.dup2(reader, 0)
    try:
        result = SubprocessRunner().run(
            [sys.executable, "-c", "import sys; print(len(sys.stdin.read()))"]
        )
    finally:
        os.dup2(kept, 0)
        os.close(kept)
        os.close(reader)
    assert result.stdout.strip() == "0"
