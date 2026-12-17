"""Direct-mode tests for contracts/weathercheck-studionet.py.

Runs the real contract code in plain Python against the stub `genlayer`
module (tests/stubs/genlayer.py), which mocks the web fetch and the LLM
call. This tests:
  - submit_weather_check validation and storage (incl. the offset
    temperature encoding: stored = round(temp_celsius * 10) + 10000)
  - view methods (get_check / get_check_count / get_verdicts)
  - run_check happy paths (match and mismatch, extracted temp stored)
  - run_check guards (unknown id, double run)
  - consensus logic: validator rejects an off-list leader verdict and
    rejects when its own re-run disagrees with the leader
  - reasoning truncation

Run:  python3 tests/test_weathercheck_studionet_direct.py
Exit code 0 = all tests passed.
"""

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "stubs"))

spec = importlib.util.spec_from_file_location(
    "weathercheck", ROOT / "contracts" / "weathercheck-studionet.py"
)
weathercheck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weathercheck)

import genlayer as gl  # noqa: E402  (stub module)

PASSED = []
FAILED = []

CITY = "Singapore"
SOURCE_URL = "https://api.open-meteo.com/v1/forecast?latitude=1.35&longitude=103.82&current=temperature_2m"
# Singapore, 30.3 C -> 10303 (offset encoding). Tolerance 20 = +/-2.0 C.
CLAIMED = 10303
TOLERANCE = 20


def check(name, fn):
    try:
        fn()
    except Exception as exc:
        FAILED.append((name, repr(exc)))
        print(f"FAIL {name}: {exc!r}")
    else:
        PASSED.append(name)
        print(f"PASS {name}")


def fresh_contract():
    # Reset stub state between tests.
    gl.nondet.web.render_result = '{"current":{"temperature_2m":30.3}}'
    gl.nondet.web.calls.clear()
    gl.nondet.prompt_results.clear()
    gl.nondet.prompt_calls.clear()
    contract = weathercheck.WeatherCheck()
    # GenVM auto-initialises TreeMap fields to empty; plain Python does
    # not, so the harness does it explicitly.
    for field in (
        "check_city",
        "check_source_url",
        "check_submitter",
        "check_claimed_tenths",
        "check_tolerance_tenths",
        "check_extracted_tenths",
        "check_verdict",
        "check_reasoning",
        "check_status",
    ):
        setattr(contract, field, weathercheck.gl.storage.TreeMap())
    return contract


def expect_raises(fn, fragment=""):
    try:
        fn()
    except Exception as exc:
        if fragment and fragment not in str(exc):
            raise AssertionError(f"error {exc!r} does not mention {fragment!r}")
        return
    raise AssertionError("expected an exception, none was raised")


def test_submit_and_views():
    c = fresh_contract()
    assert c.get_check_count() == 0
    cid = c.submit_weather_check(CITY, SOURCE_URL, CLAIMED, TOLERANCE)
    assert cid == 0
    cid2 = c.submit_weather_check("London", "https://api.open-meteo.com/v1/forecast?latitude=51.5&longitude=-0.12&current=temperature_2m", 10071, 20)
    assert cid2 == 1
    assert c.get_check_count() == 2
    got = c.get_check(0)
    assert got["city"] == CITY
    assert got["source_url"] == SOURCE_URL
    assert got["submitter"] == "0x98D18249C80B2b928C8961C44d315E1470acbeE1"
    assert got["claimed_temp_tenths"] == 10303
    assert got["tolerance_tenths"] == 20
    assert got["extracted_temp_tenths"] == 0
    assert got["verdict"] == "" and got["status"] == "pending"
    assert c.get_verdicts() == {"0": "", "1": ""}
    # Offset encoding sanity: 7.1 C -> 10071, -5.0 C -> 9950.
    assert c.get_check(1)["claimed_temp_tenths"] == 10071
    c.submit_weather_check("Moscow", SOURCE_URL, 9950, 20)
    assert c.get_check(2)["claimed_temp_tenths"] == 9950


def test_submit_validation():
    c = fresh_contract()
    expect_raises(lambda: c.submit_weather_check("", SOURCE_URL, CLAIMED, TOLERANCE), "city")
    expect_raises(lambda: c.submit_weather_check("x" * 201, SOURCE_URL, CLAIMED, TOLERANCE), "city")
    expect_raises(lambda: c.submit_weather_check(CITY, "", CLAIMED, TOLERANCE), "source_url")
    expect_raises(lambda: c.submit_weather_check(CITY, "ftp://example.com/x", CLAIMED, TOLERANCE), "http")
    expect_raises(lambda: c.submit_weather_check(CITY, "example.com", CLAIMED, TOLERANCE), "http")
    expect_raises(lambda: c.submit_weather_check(CITY, SOURCE_URL, 9499, TOLERANCE), "claimed_temp_tenths")
    expect_raises(lambda: c.submit_weather_check(CITY, SOURCE_URL, 10601, TOLERANCE), "claimed_temp_tenths")
    expect_raises(lambda: c.submit_weather_check(CITY, SOURCE_URL, CLAIMED, 201), "tolerance_tenths")
    assert c.get_check_count() == 0


def test_run_check_match():
    c = fresh_contract()
    gl.nondet.prompt_results = [
        {"verdict": "match", "extracted_temp_tenths": 10303, "reasoning": "The API returns 30.3 C, within 2.0 C of the claimed 30.3 C."},
        {"verdict": "match", "extracted_temp_tenths": 10303, "reasoning": "Same conclusion, different words."},
    ]
    c.submit_weather_check(CITY, SOURCE_URL, CLAIMED, TOLERANCE)
    verdict = c.run_check(0)
    assert verdict == "match"
    got = c.get_check(0)
    assert got["status"] == "checked"
    assert got["verdict"] == "match"
    assert got["extracted_temp_tenths"] == 10303
    assert "30.3" in got["reasoning"]
    assert c.get_verdicts() == {"0": "match"}
    # Web page was fetched (leader + validator re-run = 2 calls).
    assert len(gl.nondet.web.calls) == 2
    assert gl.nondet.web.calls[0][0] == SOURCE_URL


def test_run_check_mismatch():
    c = fresh_contract()
    gl.nondet.prompt_results = [
        {"verdict": "mismatch", "extracted_temp_tenths": 10303, "reasoning": "The API returns 30.3 C, far outside 1.0 C of the claimed 0.0 C."},
        {"verdict": "mismatch", "extracted_temp_tenths": 10303, "reasoning": "Agreed, outside tolerance."},
    ]
    c.submit_weather_check(CITY, SOURCE_URL, 10000, 10)
    assert c.run_check(0) == "mismatch"
    assert c.get_check(0)["verdict"] == "mismatch"
    assert c.get_check(0)["extracted_temp_tenths"] == 10303


def test_run_check_guards():
    c = fresh_contract()
    expect_raises(lambda: c.run_check(0), "does not exist")
    expect_raises(lambda: c.get_check(7), "does not exist")
    c.submit_weather_check(CITY, SOURCE_URL, CLAIMED, TOLERANCE)
    gl.nondet.prompt_results = [
        {"verdict": "match", "extracted_temp_tenths": 10303, "reasoning": "Matches."},
        {"verdict": "match", "extracted_temp_tenths": 10303, "reasoning": "Matches."},
    ]
    c.run_check(0)
    expect_raises(lambda: c.run_check(0), "already been run")
    assert c.get_check(0)["status"] == "checked"  # failed re-run changed nothing


def test_validator_rejects_disagreement():
    c = fresh_contract()
    # Reviewer scenario: claim 10303 +/-20. Leader extracts 10353 but
    # (wrongly) labels it match; validator extracts 10303, match.
    # Derived verdicts are mismatch vs match, so consensus must reject
    # instead of finalizing match with a reported difference of 50.
    gl.nondet.prompt_results = [
        {"verdict": "match", "extracted_temp_tenths": 10353, "reasoning": "Leader view."},
        {"verdict": "match", "extracted_temp_tenths": 10303, "reasoning": "Validator view."},
    ]
    c.submit_weather_check(CITY, SOURCE_URL, CLAIMED, TOLERANCE)
    expect_raises(lambda: c.run_check(0), "disagreed")
    assert c.get_check(0)["status"] == "pending"
    assert c.get_check(0)["verdict"] == ""


def test_mislabeled_extraction_is_corrected():
    c = fresh_contract()
    # Both extract 10353 (diff 50 > tolerance 20) but label it match;
    # derived verdict must be mismatch.
    gl.nondet.prompt_results = [
        {"verdict": "match", "extracted_temp_tenths": 10353, "reasoning": "Wrong label."},
        {"verdict": "match", "extracted_temp_tenths": 10353, "reasoning": "Wrong label too."},
    ]
    c.submit_weather_check(CITY, SOURCE_URL, CLAIMED, TOLERANCE)
    assert c.run_check(0) == "mismatch"
    assert c.get_check(0)["extracted_temp_tenths"] == 10353


def test_validator_rejects_off_list_verdict():
    c = fresh_contract()
    gl.nondet.prompt_results = [
        {"verdict": "hacked", "extracted_temp_tenths": 1, "reasoning": "Not an allowed label."},
        {"verdict": "match", "extracted_temp_tenths": 10303, "reasoning": "Validator would say match."},
    ]
    c.submit_weather_check(CITY, SOURCE_URL, CLAIMED, TOLERANCE)
    expect_raises(lambda: c.run_check(0), "consensus failed")
    assert c.get_check(0)["status"] == "pending"


def test_reasoning_is_truncated():
    c = fresh_contract()
    long_reasoning = "x" * 500
    gl.nondet.prompt_results = [
        {"verdict": "unclear", "extracted_temp_tenths": 0, "reasoning": long_reasoning},
        {"verdict": "unclear", "extracted_temp_tenths": 0, "reasoning": long_reasoning},
    ]
    c.submit_weather_check(CITY, SOURCE_URL, CLAIMED, TOLERANCE)
    assert c.run_check(0) == "unclear"
    assert len(c.get_check(0)["reasoning"]) == 280
    assert c.get_check(0)["extracted_temp_tenths"] == 0


if __name__ == "__main__":
    for name, fn in [
        ("submit_and_views", test_submit_and_views),
        ("submit_validation", test_submit_validation),
        ("run_check_match", test_run_check_match),
        ("run_check_mismatch", test_run_check_mismatch),
        ("run_check_guards", test_run_check_guards),
        ("validator_rejects_disagreement", test_validator_rejects_disagreement),
        ("mislabeled_extraction_is_corrected", test_mislabeled_extraction_is_corrected),
        ("validator_rejects_off_list_verdict", test_validator_rejects_off_list_verdict),
        ("reasoning_is_truncated", test_reasoning_is_truncated),
    ]:
        check(name, fn)
    print(f"\n{PASSED.__len__()} passed, {FAILED.__len__()} failed")
    sys.exit(1 if FAILED else 0)
