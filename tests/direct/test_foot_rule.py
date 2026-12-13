"""Direct-mode tests for FootRule. No network, no Studio: the GenVM runs in memory.

ASCII only.
"""

import pytest

PROMPT = r"(?s).*the sentence that states the total.*"

# s1 total / s2 s3 s4 parts, and the parts add up
FOOTED = (
    "The total for the year was 45,000. "
    "Product contributed 12,000. "
    "Services contributed 16,000. "
    "Support contributed 17,000."
)

# the same pack with one part missing its last thousand
SHORT = (
    "The total for the year was 45,000. "
    "Product contributed 12,000. "
    "Services contributed 16,000. "
    "Support contributed 16,000."
)

# a table with a negative line, as a profit and loss would have
SIGNED = (
    "Net total came to 30,000. "
    "Gross revenue was 40,000. "
    "Refunds of -10,000 were deducted."
)


def _helpers():
    """Load the pure helpers without the GenVM, so the reading rules are tested directly."""
    import pathlib

    source = pathlib.Path("contracts/foot_rule.py").read_text()
    head = source.split("# ------------------------------------------------------------------- contract")[0]
    head = head.split("from genlayer import *")[1]
    namespace = {}
    exec(compile(head, "foot_rule_helpers", "exec"), namespace)
    return namespace


def _run(direct_deploy, label="ledger"):
    return direct_deploy("contracts/foot_rule.py", label)


def _say(total, *parts):
    return (
        '{"total": '
        + str(total)
        + ', "parts": ['
        + ", ".join(str(item) for item in parts)
        + "]}"
    )


# ------------------------------------------------------------------ helpers only
def test_sentences_split_and_are_folded():
    units = _helpers()["_units"](
        "Total was 45,000. It grew 12.5 percent. Costs: 4,000!"
    )
    assert len(units) == 3
    assert units[0] == "total was 45,000"
    assert units[1] == "it grew 12.5 percent"
    assert units[2] == "costs 4,000"


def test_figures_are_read_whole_and_signed():
    _figures = _helpers()["_figures"]

    assert _figures("product contributed 12,000") == ([12000], False)
    assert _figures("refunds of -10,000 were deducted") == ([-10000], False)
    assert _figures("two lines of 4,000 and 5,000") == ([4000, 5000], False)
    assert _figures("costs were 12.5 in total") == ([], True)
    assert _figures("no numbers here") == ([], False)


def test_a_year_is_recognised_but_a_small_amount_is_not():
    _is_year = _helpers()["_is_year"]

    assert _is_year(2026) is True
    assert _is_year(1900) is True
    assert _is_year(1200) is False
    assert _is_year(999) is False
    assert _is_year(2100) is True
    assert _is_year(2101) is False


def test_a_minus_after_a_word_is_kept_as_a_sign():
    _flat = _helpers()["_flat"]

    assert _flat("Refunds of -10,000") == "refunds of -10,000"
    assert _flat("the - and the 4,000") == "the and the 4,000"


# ------------------------------------------------------------- the clean table
def test_parts_that_add_up_are_footed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("f1", FOOTED) == "FOOTS"
    assert gate.foots("f1") is True
    assert gate.total_of("f1") == "s1:45000"
    assert gate.parts_of("f1") == "s2:12000|s3:16000|s4:17000"
    assert gate.sum_of("f1") == "45000"
    assert gate.delta_of("f1") == "0"
    assert gate.counts_of("f1") == "3,0"
    assert gate.part_count_of("f1") == 3
    assert gate.unit_count_of("f1") == 4


def test_a_total_in_the_middle_is_read_from_its_number(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Product came to 12,000. The total was 28,000. Services came to 16,000."
    direct_vm.mock_llm(PROMPT, _say(2, 1, 3))

    assert gate.check("f2", text) == "FOOTS"
    assert gate.total_of("f2") == "s2:28000"
    assert gate.parts_of("f2") == "s1:12000|s3:16000"


# ------------------------------------------------------------- the broken table
def test_a_short_part_is_named_with_its_difference(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("f3", SHORT) == "OFF_FOOT"
    assert gate.foots("f3") is False
    assert gate.total_of("f3") == "s1:45000"
    assert gate.sum_of("f3") == "44000"
    assert gate.delta_of("f3") == "1000"
    assert gate.counts_of("f3") == "3,1000"


def test_parts_that_overshoot_give_a_negative_difference(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "The total for the year was 40,000. Product 12,000. Services 16,000. Support 17,000."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))

    assert gate.check("f4", text) == "OFF_FOOT"
    assert gate.sum_of("f4") == "45000"
    assert gate.delta_of("f4") == "-5000"


def test_a_negative_line_is_subtracted(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("f5", SIGNED) == "FOOTS"
    assert gate.parts_of("f5") == "s2:40000|s3:-10000"
    assert gate.sum_of("f5") == "30000"
    assert gate.delta_of("f5") == "0"


def test_several_figures_in_one_part_sentence_all_count(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "The total was 30,000. Product and services brought 12,000 and 18,000."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("f6", text) == "FOOTS"
    assert gate.parts_of("f6") == "s2:12000|s2:18000"
    assert gate.part_count_of("f6") == 2


def test_a_year_in_a_sentence_is_not_an_amount(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "The total for 2026 was 28,000. Product 12,000 in 2026. Services 16,000."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("f7", text) == "FOOTS"
    assert gate.total_of("f7") == "s1:28000"
    assert gate.parts_of("f7") == "s2:12000|s3:16000"


def test_a_thousand_separated_total_is_canonicalised(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue total: 1,200. Product 1,000. Support 200."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("f8", text) == "FOOTS"
    assert gate.total_of("f8") == "s1:1200"
    assert gate.sum_of("f8") == "1200"


# ---------------------------------------------------------------- the silence
def test_no_total_sentence_is_no_total(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Product contributed 12,000. Services contributed 16,000. The board met in March."
    direct_vm.mock_llm(PROMPT, _say(0, 1, 2))

    assert gate.check("f9", text) == "NO_TOTAL"
    assert gate.foots("f9") is False
    assert gate.total_of("f9") == ""
    assert gate.delta_of("f9") == ""


def test_a_total_sentence_without_a_figure_is_no_total(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "The total for the year was as stated above. Product 12,000."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("f10", text) == "NO_TOTAL"
    assert gate.counts_of("f10") == "0,0"


def test_no_component_figure_is_no_parts(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "The total for the year was 45,000. The components are listed in the appendix."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("f11", text) == "NO_PARTS"
    assert gate.foots("f11") is False
    assert gate.total_of("f11") == ""
    assert gate.parts_of("f11") == ""


def test_an_empty_part_list_is_no_parts(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1))

    assert gate.check("f12", FOOTED) == "NO_PARTS"
    assert gate.part_count_of("f12") == 0


# ---------------------------------------------------------------- unusable reads
def test_a_total_sentence_with_two_figures_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "The total for 2026 was 45,000 against 40,000 last year. Product 12,000."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("f13", text) == "UNUSABLE"
    assert gate.foots("f13") is False


def test_a_decimal_in_a_part_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "The total for the year was 45,000. Product 12,000. Services 16,000.50."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("f14", text) == "UNUSABLE"
    assert gate.counts_of("f14") == "0,0"


def test_a_decimal_in_the_total_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "The total for the year was 45,000.50. Product 12,000."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("f15", text) == "UNUSABLE"


def test_prose_instead_of_findings_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "The first sentence is the total and the rest are parts.")

    assert gate.check("u1", FOOTED) == "UNUSABLE"
    assert gate.counts_of("u1") == "0,0"


def test_a_payload_without_parts_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"total": 1}')

    assert gate.check("u2", FOOTED) == "UNUSABLE"


def test_a_total_given_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"total": "1", "parts": [2]}')

    assert gate.check("u3", FOOTED) == "UNUSABLE"


def test_a_total_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(9, 2))

    assert gate.check("u4", FOOTED) == "UNUSABLE"


def test_a_negative_total_number_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(-1, 2))

    assert gate.check("u5", FOOTED) == "UNUSABLE"


def test_a_part_given_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"total": 1, "parts": ["2"]}')

    assert gate.check("u6", FOOTED) == "UNUSABLE"


def test_a_part_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 99))

    assert gate.check("u7", FOOTED) == "UNUSABLE"


def test_more_parts_than_the_cap_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    pieces = ["The total was 20,000."]
    for index in range(45):
        pieces.append("Line " + str(index) + " was 100.")
    text = " ".join(pieces)
    direct_vm.mock_llm(PROMPT, _say(1, *range(2, 47)))

    assert gate.check("u8", text) == "UNUSABLE"


# -------------------------------------------------------------------- validator
def test_validator_agrees_on_the_derived_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("v1", FOOTED)

    assert direct_vm.run_validator() is True


def test_validator_rejects_a_part_the_leader_invented(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("v2", FOOTED)

    assert direct_vm.run_validator(leader_result={"signal": "OK:t=1|p=s2+s3+s4"}) is False


def test_validator_rejects_a_total_the_leader_changed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("v3", FOOTED)

    assert direct_vm.run_validator(leader_result={"signal": "OK:t=2|p=s2+s3"}) is False


def test_validator_rejects_a_reading_reported_as_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("v4", FOOTED)

    assert direct_vm.run_validator(leader_result={"signal": "UNUSABLE"}) is False


def test_validator_rejects_a_payload_without_a_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("v5", FOOTED)

    assert direct_vm.run_validator(leader_result={"parts": "t=1|p=s2"}) is False


def test_validator_rejects_a_leader_that_errored(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("v6", FOOTED)

    assert direct_vm.run_validator(leader_error=RuntimeError("boom")) is False


def test_duplicate_part_rows_are_folded(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 3, 2, 3))

    assert gate.check("v7", SHORT) == "OFF_FOOT"
    assert gate.parts_of("v7") == "s2:12000|s3:16000"
    assert gate.part_count_of("v7") == 2


# --------------------------------------------------------------------- refusals
def test_an_unknown_case_fails_closed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.foots("never-seen") is False
    assert gate.verdict_of("never-seen") == ""
    assert gate.total_of("never-seen") == ""
    assert gate.parts_of("never-seen") == ""
    assert gate.delta_of("never-seen") == ""
    assert gate.sum_of("never-seen") == ""
    assert gate.part_count_of("never-seen") == 0


def test_a_case_is_checked_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("x1", FOOTED)
    with direct_vm.expect_revert("CASE_EXISTS"):
        gate.check("x1", FOOTED)


def test_a_case_id_with_spaces_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CASE_ID"):
        gate.check("bad id", FOOTED)


def test_a_short_document_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("x2", "too short")


def test_a_document_with_no_words_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("NO_UNITS"):
        gate.check("x3", "." * 24)


def test_a_document_with_too_many_sentences_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    pieces = []
    for index in range(61):
        pieces.append("Item " + str(index) + " was noted in the review.")
    with direct_vm.expect_revert("TOO_MANY_UNITS"):
        gate.check("x4", " ".join(pieces))


# ----------------------------------------------------------------------- views
def test_the_views_describe_the_deployment(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.site_name() == "ledger"
    assert gate.case_count() == 0
    assert gate.config() == "ledger|0 cases"


def test_the_sentences_are_readable_after_the_check(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("y1", SHORT)

    assert gate.unit_count_of("y1") == 4
    assert gate.unit_text("y1", 1) == "the total for the year was 45,000"
    assert gate.unit_text("y1", 4) == "support contributed 16,000"
    assert gate.unit_text("y1", 5) == ""
    assert gate.case_count() == 1
    assert gate.config() == "ledger|1 cases"


def test_two_cases_are_independent(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3, 4))
    gate.check("y2", FOOTED)
    gate.check("y3", SHORT)

    assert gate.verdict_of("y2") == "FOOTS"
    assert gate.verdict_of("y3") == "OFF_FOOT"
    assert gate.foots("y2") is True
    assert gate.foots("y3") is False
    assert gate.case_count() == 2
    assert gate.config() == "ledger|2 cases"


def test_the_site_label_is_the_deployed_value(direct_vm, direct_deploy):
    gate = _run(direct_deploy, "cast")

    assert gate.site_name() == "cast"
    assert gate.config() == "cast|0 cases"


def test_a_short_site_label_is_refused(direct_vm, direct_deploy):
    with pytest.raises(Exception, match="BAD_SITE_LABEL"):
        direct_deploy("contracts/foot_rule.py", "ab")
