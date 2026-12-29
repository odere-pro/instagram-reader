import os

import pytest

from kernel.quiet import native_noise_hidden

pytestmark = pytest.mark.req("RS-19")


def test_native_stderr_is_hidden_inside_and_back_after(capfd) -> None:
    with native_noise_hidden():
        os.write(2, b"noise from a native library\n")
    os.write(2, b"real message\n")
    err = capfd.readouterr().err
    assert "noise" not in err
    assert "real message" in err


def test_an_error_inside_still_reaches_the_caller(capfd) -> None:
    with pytest.raises(RuntimeError), native_noise_hidden():
        raise RuntimeError("boom")
    os.write(2, b"after\n")
    assert "after" in capfd.readouterr().err
