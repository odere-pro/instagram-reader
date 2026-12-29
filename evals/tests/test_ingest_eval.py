from pathlib import Path
from subprocess import CompletedProcess
from types import SimpleNamespace

import pytest
import yaml

from config.fakes import fake_settings
from evals import ingest_eval
from evals.clips import ClipCase
from evals.ingest_eval import (
    MISSED_BAR,
    NO_VOICE,
    PASSED,
    CaseResult,
    evaluate,
    invented_words,
    main,
    run_case,
    text_recall,
    word_recall,
    words,
)

pytestmark = pytest.mark.req("RS-13")


def test_words_drops_case_and_punctuation():
    assert words("Hello, World! It's 5.") == ["hello", "world", "it's", "5"]


def test_word_recall_lists_misses():
    recall, misses = word_recall("one two three four", "One, two. five")
    assert recall == 0.5
    assert misses == ["three", "four"]


def test_word_recall_empty_expected_is_full():
    assert word_recall("", "anything") == (1.0, [])


def test_text_recall_ignores_spaces_lost_by_ocr():
    recall, misses = text_recall("Big Sale today", "BigSale, toda")
    assert misses == ["today"]
    assert abs(recall - 2 / 3) < 1e-9
    assert text_recall("", "x") == (1.0, [])


def test_invented_words_counts_words():
    assert invented_words("") == 0
    assert invented_words("Thanks for watching!") == 3


class FakeModel:
    def __init__(self, text: str) -> None:
        self.text = text

    def transcribe(self, path, vad_filter):
        seg = SimpleNamespace(start=0.0, end=1.0, text=self.text)
        return [seg] if self.text else [], SimpleNamespace(language="en")


def fake_engine(text: str):
    def engine(path):
        return [([[0, 0]], text, 0.99)], None

    return engine


def fake_media(monkeypatch, tmp_path: Path):
    def audio(video, out_dir):
        return tmp_path / "a.wav"

    def frames(video, out_dir, max_frames):
        return [tmp_path / "f1.jpg"]

    monkeypatch.setattr(ingest_eval, "extract_audio", audio)
    monkeypatch.setattr(ingest_eval, "extract_frames", frames)
    monkeypatch.setattr(ingest_eval, "make_clip", lambda case, out_dir, run: tmp_path / "c.mp4")


def say_lists(listing: str):
    def run(command, **kwargs):
        return CompletedProcess(command, 0, stdout=listing, stderr="")

    return run


installed = say_lists("Samantha en_US # hi\n")


def test_run_case_scores_speech_and_text(monkeypatch, tmp_path):
    fake_media(monkeypatch, tmp_path)
    case = ClipCase("en", "en", "Samantha", "hello brave world", "Big Sale")
    result = run_case(
        case,
        tmp_path,
        fake_settings(),
        model_factory=lambda name, compute_type: FakeModel("hello world"),
        engine=fake_engine("big sale"),
        run=installed,
    )
    assert result.status == "OK"
    assert abs(result.asr_recall - 2 / 3) < 1e-9
    assert result.ocr_recall == 1.0
    assert result.misses == ["asr: brave"]


def test_run_case_with_no_voice_of_the_language_has_no_scores(monkeypatch, tmp_path):
    fake_media(monkeypatch, tmp_path)
    case = ClipCase("uk", "uk", "Lesya", "привіт", "Текст")
    result = run_case(
        case, tmp_path, fake_settings(), model_factory=lambda n, c: FakeModel("x"),
        engine=fake_engine("x"), run=installed,
    )
    assert result.status == "NO VOICE"
    assert result.asr_recall is None
    assert result.ocr_recall is None


def test_run_case_tone_counts_invented(monkeypatch, tmp_path):
    fake_media(monkeypatch, tmp_path)
    case = ClipCase("tone", "en", None, "", "Tone")
    result = run_case(
        case, tmp_path, fake_settings(), model_factory=lambda n, c: FakeModel("thank you"),
        engine=fake_engine("tone"), run=installed,
    )
    assert result.invented == 2
    assert result.asr_recall is None
    assert result.misses == ["invented: thank", "invented: you"]


THRESHOLDS = {
    "asr_word_recall": {"min": 0.9},
    "ocr_text_recall": {"min": 0.9},
    "invented_words": {"max": 0},
}


def ok(id, asr=1.0, ocr=1.0, invented=None, misses=()):
    return CaseResult(id, "OK", asr, ocr, invented, list(misses))


def test_evaluate_passes_when_every_bar_holds():
    results = [ok("en"), ok("tone", asr=None, invented=0)]
    lines, code = evaluate(results, THRESHOLDS)
    assert code == PASSED
    assert any("asr_word_recall" in line and "PASS" in line for line in lines)


def test_evaluate_fails_below_bar_and_prints_miss():
    results = [ok("en", asr=0.5, misses=["asr: x"]), ok("tone", asr=None, invented=0)]
    lines, code = evaluate(results, THRESHOLDS)
    assert code == MISSED_BAR
    text = "\n".join(lines)
    assert "FAIL" in text
    assert "asr: x" in text


def test_evaluate_fails_invented_over_max():
    results = [ok("en"), ok("tone", asr=None, invented=2)]
    assert evaluate(results, THRESHOLDS)[1] == MISSED_BAR


def test_evaluate_bar_with_no_data_fails():
    results = [CaseResult("tone", "NO DATA", None, None, None, [])]
    lines, code = evaluate(results, THRESHOLDS)
    assert code == MISSED_BAR
    assert "NO DATA" in "\n".join(lines)


def test_main_returns_exit_code(monkeypatch, tmp_path, capsys):
    cases = tmp_path / "cases.yaml"
    cases.write_text(
        yaml.safe_dump(
            [{"id": "en", "lang": "en", "voice": "Samantha", "speech": "hi", "screen_text": "Hi"}]
        )
    )
    bars = tmp_path / "thresholds.yaml"
    bars.write_text(yaml.safe_dump(THRESHOLDS))
    monkeypatch.setattr(ingest_eval, "run_case", lambda case, out_dir, settings: ok(case.id))
    argv = ["--cases", str(cases), "--thresholds", str(bars), "--work", str(tmp_path)]
    assert main(argv) == 1
    assert "invented_words" in capsys.readouterr().out
    monkeypatch.setattr(
        ingest_eval,
        "run_case",
        lambda case, out_dir, settings: ok("tone", asr=None, invented=0),
    )
    assert main(argv) == 1


def test_main_passes_with_all_data(monkeypatch, tmp_path):
    cases = tmp_path / "cases.yaml"
    cases.write_text(
        yaml.safe_dump(
            [
                {"id": "en", "lang": "en", "voice": "S", "speech": "hi", "screen_text": "Hi"},
                {"id": "tone", "lang": "en", "voice": None, "speech": "", "screen_text": "T"},
            ]
        )
    )
    bars = tmp_path / "thresholds.yaml"
    bars.write_text(yaml.safe_dump(THRESHOLDS))

    def fake(case, out_dir, settings):
        return ok("tone", asr=None, invented=0) if case.id == "tone" else ok("en")

    monkeypatch.setattr(ingest_eval, "run_case", fake)
    argv = ["--cases", str(cases), "--thresholds", str(bars), "--work", str(tmp_path)]
    assert main(argv) == 0


def test_shipped_data_files_match_the_spec():
    root = Path(__file__).parent.parent.parent / "evals" / "ingest"
    cases = yaml.safe_load((root / "cases.yaml").read_text())
    assert [case["id"] for case in cases] == ["en", "sv", "uk", "tone"]
    bars = yaml.safe_load((root / "thresholds.yaml").read_text())
    assert bars == THRESHOLDS


def test_evaluate_names_each_case_with_no_data():
    results = [ok("en", invented=0), CaseResult("uk", "NO DATA", None, None, None, [])]
    assert "case uk: NO DATA" in evaluate(results, THRESHOLDS)[0]


def test_a_case_with_no_data_fails_the_run_when_each_bar_passes():
    results = [ok("en", invented=0), CaseResult("uk", "NO DATA", None, None, None, [])]
    lines, code = evaluate(results, THRESHOLDS)
    assert not any("FAIL" in line for line in lines if not line.startswith("case"))
    assert code == MISSED_BAR


def no_voice(id):
    return CaseResult(id, "NO VOICE", None, None, None, [], f"no {id} voice is installed")


def test_no_voice_has_its_own_exit_code_and_one_line_for_each_case():
    results = [ok("en"), no_voice("sv"), no_voice("uk"), ok("tone", asr=None, invented=0)]
    lines, code = evaluate(results, THRESHOLDS)
    assert code == NO_VOICE
    assert code not in (PASSED, MISSED_BAR)
    assert [line for line in lines if line.startswith(("case", "miss", "voice"))] == [
        "case sv: NO VOICE, no sv voice is installed",
        "case uk: NO VOICE, no uk voice is installed",
    ]
    fixes = [line for line in lines if "System Settings" in line]
    assert fixes == lines[-1:]
    assert "Accessibility > Read & Speak > System voice > Manage Voices" in fixes[0]
    assert "Spoken Content" in fixes[0]


def test_a_missed_bar_wins_over_no_voice_and_keeps_the_fix():
    lines, code = evaluate([ok("en", asr=0.5, invented=0), no_voice("uk")], THRESHOLDS)
    assert code == MISSED_BAR
    assert "System Settings" in lines[-1]


def test_a_bar_with_no_data_and_no_voice_for_any_speech_is_no_voice():
    results = [no_voice("en"), ok("tone", asr=None, invented=0)]
    lines, code = evaluate(results, THRESHOLDS)
    assert code == NO_VOICE
    assert "asr_word_recall: NO DATA (min 0.9) FAIL" in lines


def test_a_run_with_each_voice_gives_no_fix():
    assert "System Settings" not in "\n".join(evaluate([ok("en", invented=0)], THRESHOLDS)[0])


@pytest.mark.parametrize(
    ("listing", "spoken", "note"),
    [
        ("Alva (Swedish (Sweden)) sv_SE # Hej\n", "Alva (Swedish (Sweden))", ""),
        ("Klara sv_SE # Hej\n", "Klara", "Klara stands in for Alva"),
    ],
)
def test_run_case_speaks_with_a_voice_of_the_language(
    monkeypatch, tmp_path, listing, spoken, note
):
    fake_media(monkeypatch, tmp_path)
    voices = []

    def clip(case, out_dir, run):
        voices.append(case.voice)
        return tmp_path / "c.mp4"

    monkeypatch.setattr(ingest_eval, "make_clip", clip)
    result = run_case(
        ClipCase("sv", "sv", "Alva", "hej", "Hej"), tmp_path, fake_settings(),
        model_factory=lambda n, c: FakeModel("hej"), engine=fake_engine("hej"),
        run=say_lists(listing),
    )
    assert voices == [spoken]
    assert result.note == note
    lines = evaluate([result], THRESHOLDS)[0]
    assert [line for line in lines if line.startswith("voice")] == (
        [f"voice sv: {note}"] if note else []
    )


@pytest.mark.parametrize("listing", ["", "Samantha en_US # hi\n", "Lesya ru_RU # hi\n"])
def test_main_ends_with_the_voice_code_when_the_language_has_no_voice(
    monkeypatch, tmp_path, capsys, listing
):
    fake_media(monkeypatch, tmp_path)
    cases = tmp_path / "cases.yaml"
    cases.write_text(
        yaml.safe_dump(
            [
                {"id": "uk", "lang": "uk", "voice": "Lesya", "speech": "a", "screen_text": "Tone"},
                {"id": "tone", "lang": "en", "voice": None, "speech": "", "screen_text": "Tone"},
            ]
        )
    )

    def case_with_fakes(case, out_dir, settings):
        return run_case(
            case, out_dir, settings, model_factory=lambda n, c: FakeModel(""),
            engine=fake_engine("tone"), run=say_lists(listing),
        )

    monkeypatch.setattr(ingest_eval, "run_case", case_with_fakes)
    assert main(["--cases", str(cases), "--work", str(tmp_path)]) == NO_VOICE
    out = capsys.readouterr().out
    assert "case uk: NO VOICE, no uk voice is installed (preferred: Lesya)" in out


def test_a_frame_of_an_earlier_run_is_not_read(monkeypatch, tmp_path):
    fake_media(monkeypatch, tmp_path)
    folder = tmp_path / "tone_frames"
    folder.mkdir()
    (folder / "frame_009.jpg").write_text("Sale")

    def frames(video, out_dir, max_frames):
        out_dir.mkdir(exist_ok=True)
        (out_dir / "frame_001.jpg").write_text("Big")
        return sorted(out_dir.glob("frame_*.jpg"))

    monkeypatch.setattr(ingest_eval, "extract_frames", frames)
    result = run_case(
        ClipCase("tone", "en", None, "", "Big Sale"),
        tmp_path,
        fake_settings(),
        model_factory=lambda name, compute_type: FakeModel(""),
        engine=lambda path: ([([[0, 0]], Path(path).read_text(), 0.99)], None),
        run=installed,
    )
    assert result.ocr_recall == 0.5
    assert result.misses == ["ocr: sale"]
