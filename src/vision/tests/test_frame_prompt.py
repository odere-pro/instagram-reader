import hashlib

import pytest

from vision.frames import FRAME_PROMPT, FRAME_PROMPT_VERSION

pytestmark = pytest.mark.req("RS-09")

PROMPT_SHA256 = "a3d71de79b3b03ac3eccba6f8f7c09c0ffca5ca6779825f0cc418255c60c6543"


def test_the_frame_prompt_hash_is_pinned_to_its_version() -> None:
    assert FRAME_PROMPT_VERSION == "frame-v1"
    assert hashlib.sha256(FRAME_PROMPT.encode("utf-8")).hexdigest() == PROMPT_SHA256
