END_SHARE = 0.25


def in_end_part(frame: int, frame_count: int) -> bool:
    return frame > frame_count * (1 - END_SHARE)
