import argparse
import shutil
import sys
import tempfile
import time
from collections.abc import Callable, Iterable, Sequence
from datetime import datetime
from pathlib import Path
from typing import NoReturn

from cli.errors import (
    READ_FIX,
    SETTINGS_FIX,
    SETUP_ERRORS,
    STEP_ERRORS,
    BadFolder,
    MissingCookies,
    Problem,
    explain,
    is_there,
    tool_output,
)
from cli.exits import exit_code
from cli.report import (
    Outcome,
    Progress,
    hidden,
    settings_text,
    show,
    summary,
    warn_of_fallback,
)
from config.settings import Settings, UnreadableFile, home_path, load_settings
from fetch.reel import ID, reel_id, reel_url
from gateway.llm import Recorded
from gateway.ports import Provider
from gateway.runlog import LOG, run_log, safe_trace, utc_now
from pipeline.service import Steps, run

STEP_COUNT = 7
COOKIES_FLAG = "--cookies"


class Parser(argparse.ArgumentParser):
    def flags(self) -> list[str]:
        return list(self._option_string_actions)

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(3, f"{self.prog}: error: {message}\n")


def build_parser() -> Parser:
    parser = Parser(
        prog="reel2spec",
        description="Turn each Instagram Reel into a research spec.",
    )
    parser.add_argument(
        "reels", nargs="+", metavar="reel", help="ID or URL of a Reel; give one or more"
    )
    parser.add_argument(COOKIES_FLAG, type=Path, help="cookies file for login walls")
    model = parser.add_mutually_exclusive_group()
    model.add_argument(
        "--openrouter",
        action="store_true",
        help="ask OpenRouter first; the local model answers if OpenRouter fails",
    )
    model.add_argument(
        "--local", action="store_true", help="use the local Ollama model only (the default)"
    )
    parser.add_argument(
        "--no-comments", action="store_true", help="leave comments out of the evidence"
    )
    parser.add_argument(
        "--keep-media", action="store_true", help="do not delete the downloaded media"
    )
    parser.add_argument(
        "--verbose", action="store_true", help="show the full error when a step fails"
    )
    return parser


def with_reel_links(argv: Sequence[str], flags: Iterable[str]) -> list[str]:
    known = list(flags)
    words: list[str] = []
    for word in argv:
        is_value = bool(words) and words[-1] == COOKIES_FLAG
        is_id = word.startswith("-") and not word.startswith("--") and ID.fullmatch(word)
        is_flag = any(flag.startswith(f"-{word}") for flag in known)
        words.append(reel_url(word) if is_id and not is_flag and not is_value else word)
    return words


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = build_parser()
    words = sys.argv[1:] if argv is None else argv
    return parser.parse_args(with_reel_links(words, parser.flags()))


def run_reel(
    url: str,
    label: str,
    args: argparse.Namespace,
    steps: Steps,
    settings: Settings,
    base: Provider,
    secrets: Sequence[str],
    now: Callable[[], datetime],
) -> Outcome:
    reel = reel_id(url)
    progress = Progress(STEP_COUNT, label)
    provider = Recorded(base)
    started = time.perf_counter()
    with run_log(settings.log_dir, reel, secrets, now) as log_path:
        LOG.info(
            "start %s: openrouter=%s no_comments=%s keep_media=%s cookies=%s",
            reel,
            args.openrouter,
            args.no_comments,
            args.keep_media,
            settings.cookies_path is not None,
        )
        run_dir = Path(tempfile.mkdtemp(dir=settings.work_dir))
        try:
            spec_path = run(
                url,
                settings,
                run_dir,
                provider,
                progress,
                include_comments=not args.no_comments,
                steps=steps,
            )
        except STEP_ERRORS as error:
            progress.fail()
            LOG.error(
                "the step '%s' failed\n%s%s",
                progress.title,
                safe_trace(error),
                tool_output(error),
            )
            if args.verbose:
                print(hidden(safe_trace(error), secrets), file=sys.stderr)
            warn_of_fallback(provider)
            problem = explain(error, settings)
            show(f"the step '{progress.title}' failed.", problem, log_path, secrets)
            detail = hidden(f"{problem.cause}. Log: {log_path}", secrets)
            return Outcome(reel, exit_code(error), detail)
        finally:
            if args.keep_media:
                LOG.info("media: %s", run_dir)
                print(f"{label}Media: {run_dir}", file=sys.stderr)
            else:
                shutil.rmtree(run_dir, ignore_errors=True)
        warn_of_fallback(provider)
        LOG.info("done: %s", spec_path)
    seconds = round(time.perf_counter() - started)
    print(f"{label}Done in {seconds} s. Spec: {spec_path}", file=sys.stderr)
    return Outcome(reel, 0, str(spec_path))


def open_folder(path: Path) -> None:
    try:
        path.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=path):
            return
    except OSError as error:
        raise BadFolder(path) from error


def main(
    argv: Sequence[str] | None = None,
    steps: Steps | None = None,
    now: Callable[[], datetime] = utc_now,
) -> int:
    args = parse(argv)
    steps = steps or Steps()
    try:
        settings = load_settings()
    except ValueError as error:
        fix = READ_FIX if isinstance(error, UnreadableFile) else SETTINGS_FIX
        show("cannot start.", Problem(f"Bad settings: {settings_text(error)}", fix), None)
        return 3
    if args.cookies is not None:
        settings = settings.model_copy(update={"cookies_path": home_path(args.cookies)})
    key = settings.openrouter_api_key
    secrets = [key.get_secret_value()] if key is not None else []
    try:
        urls = list(dict.fromkeys(reel_url(value) for value in args.reels))
        if settings.cookies_path is not None and not is_there(settings.cookies_path):
            raise MissingCookies(settings.cookies_path)
        base = steps.build_provider(settings, openrouter=args.openrouter)
        for folder in (settings.log_dir, settings.work_dir, settings.specs_dir):
            open_folder(folder)
    except SETUP_ERRORS as error:
        show("cannot start.", explain(error, settings), None, secrets)
        return exit_code(error)
    outcomes = [
        run_reel(
            url,
            f"[{number}/{len(urls)} {reel_id(url)}] " if len(urls) > 1 else "",
            args,
            steps,
            settings,
            base,
            secrets,
            now,
        )
        for number, url in enumerate(urls, 1)
    ]
    if len(outcomes) == 1:
        return outcomes[0].code
    print(summary(outcomes), file=sys.stderr)
    return 0 if all(outcome.code == 0 for outcome in outcomes) else 1
