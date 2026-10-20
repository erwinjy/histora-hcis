"""Query planner: multilingual/alias expansion and the LOCAL_ONLY privacy rule
(docs/24 §5, §15; gates A9/A10)."""
from __future__ import annotations

import pytest

from hcis.acquisition.query_planner import (
    ALIAS_KB, MAX_OUTBOUND_TERMS, PrivacyViolationError, alias_coverage,
    assert_minimal_outbound, derive_terms_from_source_text, knowledge_providers_for,
    lookup_entry, outbound_payload, plan_for_gap, plan_query, to_simplified,
)
from hcis.core.enums import PrivacyClass

PRIVATE_SOURCE_TEXT = (
    "崇祯二年五月，余祖居无锡，家中先人旧藏手札三通，皆言袁崇焕下狱之事。"
    "族人袁守仁尝语余曰：先祖与袁督师同里，往还甚密，其书中有‘元素’二字，即袁崇焕之表字也。"
    "今此札秘不示人，仅录于此，以备子孙考订。又余家田在城东，租入薄，崇祯十四年大疫，"
    "阖门染病，祖父卧病三月，里中无医，仅服乡间草药，遂得愈。此皆家事，不欲外人知之。"
)


def test_yuan_chonghuan_expands_across_names_scripts_and_romanisations():
    plan = plan_query("袁崇焕")
    expanded = {e.expanded_query for e in plan.expanded_queries}
    for expected in ("袁元素", "袁督师", "Yuan Chonghuan", "Yuen Chong-hwan"):
        assert expected in expanded, f"missing expansion {expected}: {expanded}"


def test_every_expansion_carries_the_five_audit_fields():
    plan = plan_query("袁崇焕")
    assert plan.expanded_queries, "expansion produced nothing"
    for entry in plan.expanded_queries:
        payload = entry.to_dict()
        assert payload["original_query"]
        assert payload["expanded_query"]
        assert payload["expansion_rule"], "rule/model must be recorded"
        assert payload["language"], "language must be recorded"
        assert payload["reason"], "reason must be recorded"
        assert payload["generated_by"].startswith("LOCAL_RULES")


def test_expansion_rules_are_distinguishable():
    plan = plan_query("袁崇焕")
    rules = {e.expansion_rule for e in plan.expanded_queries}
    assert "COURTESY_NAME" in rules, "表字 expansion must be labelled as such"
    assert "OFFICE_HONORIFIC" in rules, "督师 expansion must be labelled as such"
    assert "ROMANISATION_PINYIN" in rules and "ROMANISATION_WADE_GILES" in rules


def test_romanised_input_finds_the_same_entry():
    plan = plan_query("Yuan Chonghuan")
    assert any("袁" in e.expanded_query for e in plan.expanded_queries)
    entry = lookup_entry("Yuen Chong-hwan")
    assert entry and entry[0] == "袁崇焕"


def test_traditional_input_is_normalised_for_an_unknown_term():
    simplified, fully = to_simplified("中國")
    assert simplified == "中国"
    plan = plan_query("明實錄")
    assert any("录" in e.expanded_query for e in plan.expanded_queries)


def test_reign_to_ce_range_goes_into_scope_not_into_the_keywords():
    plan = plan_query("崇祯 1628-1644 辽东战事")
    assert plan.scope.get("time") == {"start": "1628", "end": "1644"}
    assert not any("1628-1644" == t for t in plan.outbound_terms)


def test_unknown_term_records_an_expansion_gap_instead_of_silence():
    plan = plan_query("王二 (农民军领袖)")
    assert plan.notes, "a coverage gap must be recorded"
    assert any(note.startswith("NO_ALIAS_ENTRY_FOR") for note in plan.notes)
    coverage = alias_coverage(["袁崇焕", "某个我们没有的词"])
    assert coverage["covered_by_alias_table"] == 1
    assert coverage["uncovered"]


def test_planned_providers_follow_the_languages_expanded():
    plan = plan_query("袁崇焕")
    providers = knowledge_providers_for(plan)
    assert "bnf_gallica" in providers or "europeana" in providers
    assert "sinica_ihp" in providers, "Chinese-language terms must reach Chinese collections"


# --------------------------------------------------------------------------- #
# privacy (gate A10)
# --------------------------------------------------------------------------- #
def test_local_only_derived_query_sends_terms_not_paragraphs():
    plan = derive_terms_from_source_text(PRIVATE_SOURCE_TEXT,
                                        privacy_class=PrivacyClass.LOCAL_ONLY.value)
    payload = outbound_payload(plan)
    assert payload["has_source_text"] is False
    assert len(payload["query"]) <= MAX_OUTBOUND_TERMS
    for term in payload["query"]:
        assert len(term) <= 64
        assert "\n" not in term
        # nothing longer than a name may leave the machine
        assert len(term) <= 12 or term.isascii()
    assert any("袁崇焕" in t or "袁督师" in t for t in payload["query"]), \
        "the known person is the searchable subject"
    assert_minimal_outbound(plan, source_text=PRIVATE_SOURCE_TEXT)


def test_local_only_never_sends_a_private_family_detail():
    plan = derive_terms_from_source_text(PRIVATE_SOURCE_TEXT,
                                        privacy_class=PrivacyClass.LOCAL_ONLY.value)
    joined = "|".join(plan.outbound_terms)
    for private_fragment in ("无锡", "袁守仁", "田在城东", "草药", "卧病", "秘不示人"):
        assert private_fragment not in joined, f"private detail leaked: {private_fragment}"


def test_local_only_refuses_model_based_expansion():
    plan = plan_query("袁崇焕", privacy_class=PrivacyClass.LOCAL_ONLY.value,
                     allow_model_expansion=True)
    assert "MODEL_EXPANSION_SKIPPED_FOR_LOCAL_ONLY" in plan.notes
    assert plan.generated_by.startswith("LOCAL_RULES")


def test_a_sentence_shaped_outbound_term_is_rejected():
    plan = plan_query("袁崇焕", privacy_class=PrivacyClass.LOCAL_ONLY.value)
    plan.outbound_terms = ["崇祯二年五月余祖居无锡家中先人旧藏手札三通皆言袁崇焕下狱之事"
                           "族人袁守仁尝语余曰"]
    with pytest.raises(PrivacyViolationError):
        assert_minimal_outbound(plan, source_text=PRIVATE_SOURCE_TEXT)


def test_term_budget_is_enforced():
    plan = plan_query("袁崇焕")
    plan.outbound_terms = [f"term{i}" for i in range(MAX_OUTBOUND_TERMS + 3)]
    with pytest.raises(PrivacyViolationError):
        assert_minimal_outbound(plan)


# --------------------------------------------------------------------------- #
# gap search bias guard (gate A9)
# --------------------------------------------------------------------------- #
def test_gap_plans_are_always_three_sided():
    plans = plan_for_gap({"id": "g-1", "gap_type": "SINGLE_SOURCE",
                          "subject": "袁崇焕", "description": "袁崇焕下狱only one source"})
    intents = [p.intent for p in plans]
    assert sorted(intents) == ["CONFIRMING", "CONTRADICTING", "INDEPENDENT"]
    for plan in plans:
        assert plan.source_gap_ref == "g-1"
        assert "intent=" in plan.reason


def test_contradicting_plan_states_what_it_is_looking_for():
    plans = {p.intent: p for p in plan_for_gap({"subject": "李自成", "gap_type": "DISPUTED_FACT"})}
    assert any("COUNTER_EVIDENCE_QUERY" in n for n in plans["CONTRADICTING"].notes)
    assert any("INDEPENDENT_QUERY" in n for n in plans["INDEPENDENT"].notes)


def test_empty_query_is_refused_rather_than_searching_everything():
    from hcis.acquisition.query_planner import ExpansionError

    with pytest.raises(ExpansionError):
        plan_query("   ")
    with pytest.raises(ExpansionError):
        plan_for_gap({"subject": ""})


def test_plan_serialises_for_the_acquisition_queries_table():
    plan = plan_query("孙承宗", privacy_class=PrivacyClass.LOCAL_PREFERRED.value)
    payload = plan.to_dict()
    assert payload["user_query"] == "孙承宗"
    assert payload["expanded_queries"]
    assert payload["privacy_json"]["raw_source_text_sent"] is False
    assert payload["privacy_json"]["outbound_terms"] == plan.outbound_terms
    assert payload["language"].startswith("zh")
