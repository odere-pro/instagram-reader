import json
import sys
from pathlib import Path

LOWEST_PERCENT = 90.0


def low_modules(report: dict) -> list[str]:
    shares = {
        path: file["summary"]["percent_covered"]
        for path, file in report["files"].items()
        if file["summary"]["num_statements"]
    }
    return [
        f"{path}: {share:.1f}% of the lines"
        for path, share in sorted(shares.items())
        if share < LOWEST_PERCENT
    ]


def main(argv: list[str]) -> int:
    report = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    if not report["files"]:
        print("module coverage: the report holds no file")
        return 1
    low = low_modules(report)
    print("\n".join([*low, f"module coverage: {len(low)} modules under {LOWEST_PERCENT:.0f}%"]))
    return int(bool(low))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
