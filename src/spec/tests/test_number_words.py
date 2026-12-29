import pytest

from kernel.models import Evidence, Insight
from spec.fakes import clm, fact, make_spec
from spec.ground import check_spec, ground_spec
from spec.number_words import NUMBER_WORDS, in_digits

pytestmark = pytest.mark.req("RS-10")

READ = [
    ("en", "it takes forty minutes", "it takes 40 minutes"),
    ("en", "forty-five or forty five", "45 or 45"),
    ("en", "two hundred and fifty files", "250 files"),
    ("en", "two thousand five hundred", "2500"),
    ("en", "a hundred", "a 100"),
    ("en", "one two three", "1 2 3"),
    ("en", "twenty, one of them", "20, 1 of them"),
    ("en", "seventeen and ninety", "17 and 90"),
    ("en", "3 thousand files", "3 thousand files"),
    ("en", "half of them", "50 % of them"),
    ("en", "two and a half", "2 and a half"),
    ("en", "a tender list, often done", "a tender list, often done"),
    ("sv", "det tar fyrtio minuter", "det tar 40 minuter"),
    ("sv", "fyrtiofem eller tvåhundra", "45 eller tvåhundra"),
    ("sv", "sex av tio", "6 av 10"),
    ("uk", "це коштує сорок доларів", "це коштує 40 доларів"),
    ("uk", "сорок п\u2019ять хвилин", "45 хвилин"),
    ("uk", "двісті п'ятдесят", "250"),
    ("uk", "дві тисячі", "2000"),
    ("en", "сорок sex tio", "сорок sex tio"),
    ("de", "vierzig ten", "vierzig ten"),
]


@pytest.mark.parametrize(("language", "line", "wanted"), READ)
def test_a_number_word_of_the_language_reads_as_digits(language, line, wanted):
    assert in_digits(line, language) == wanted


def test_each_language_gives_a_word_one_number():
    assert set(NUMBER_WORDS) == {"en", "sv", "uk"}
    assert all(number.isdigit() for words in NUMBER_WORDS.values() for number in words.values())


def pack(line, language, tag="[ASR 00:01]"):
    return Evidence(
        text=f"<evidence>\n[LANG] {language}\n{tag} {line}\n</evidence>", tags=["[LANG]", tag]
    )


def values(evidence, *facts):
    spec = make_spec(facts=list(facts), entities=[], claims=[], insights=[])
    done, notes = ground_spec(spec, evidence)
    return [f.value for f in done.facts], notes


@pytest.mark.parametrize(
    ("line", "language", "value", "unit"),
    [
        ("це коштує сорок доларів", "uk", "40", "USD"),
        ("пам'ять сорок гігабайт", "uk", "40 GB", ""),
        ("det tar fyrtio minuter", "sv", "40", "minuter"),
        ("it takes forty five minutes", "en", "45", "min"),
        ("half of the users", "en", "50", "%"),
    ],
)
def test_a_fact_that_the_speech_gives_as_a_word_stays(line, language, value, unit):
    assert values(pack(line, language), fact(value, "[ASR 00:01]", unit=unit)) == ([value], [])


@pytest.mark.parametrize(
    ("line", "language", "value", "unit"),
    [
        ("це коштує сорок доларів", "uk", "41", ""),
        ("це коштує сорок доларів", "uk", "4", ""),
        ("це коштує сорок доларів", "en", "40", ""),
        ("it takes forty five minutes", "en", "40", ""),
        ("it takes forty five minutes", "en", "5", ""),
        ("it takes forty minutes", "en", "40", "GB"),
        ("sex tools", "en", "6", ""),
        ("half an hour", "en", "50", "minutes"),
    ],
)
def test_a_number_that_the_speech_does_not_give_is_dropped(line, language, value, unit):
    kept, notes = values(pack(line, language), fact(value, "[ASR 00:01]", unit=unit))
    assert kept == []
    assert len(notes) == 1


def test_a_number_word_outside_the_speech_does_not_give_a_number():
    assert values(pack("forty", "en", "[OCR f1]"), fact("40", "[OCR f1]"))[0] == []


def test_a_row_a_claim_and_a_threshold_take_the_number_of_the_speech():
    evidence = pack("Orbix takes forty minutes", "en")
    claim = clm(claim="Orbix takes 40 minutes", source_tag="[ASR 00:01]", how_to_verify="Time it")
    row = Insight(
        kind="mapping", point="Time", details=["Orbix takes 40 minutes"], source_tag="[ASR 00:01]"
    )
    spec = make_spec(
        claims=[claim.model_copy(update={"pass_threshold": "40 min"})], insights=[row], entities=[]
    )
    done, notes = ground_spec(spec, evidence)
    assert done.insights[0].details == ["Orbix takes 40 minutes"]
    assert done.claims[0].pass_threshold == "40 min"
    assert notes == []
    assert not [line for line in check_spec(done, evidence) if "does not hold" in line]
