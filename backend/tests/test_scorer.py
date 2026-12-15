"""Tests for the hybrid scorer and its training/serving consistency."""
import sys
from pathlib import Path

import pytest

import scorer

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model"))
from train import clean_text  # noqa: E402


@pytest.mark.parametrize("text", [
    "I definitely KNOW this!",
    "Check https://example.com, maybe?",
    "It's   100% sure... I think",
])
def test_serving_cleaner_matches_training_cleaner(text):
    # The model is trained on clean_text(); serving must preprocess identically.
    assert scorer._clean(text) == clean_text(text)


def _rule(text):
    return scorer._rule_score(scorer.format_markers(text))


def test_rule_score_is_neutral_without_markers():
    assert _rule("The model takes text as input.") == pytest.approx(0.5)


def test_hedges_lower_and_boosters_raise_rule_score():
    assert _rule("Maybe it could work, I think.") < 0.5
    assert _rule("I am confident it definitely works.") > 0.5


def test_not_sure_is_a_hedge_not_a_booster():
    markers = scorer.format_markers("I'm not sure about this.")
    assert markers["low_count"] == 1
    assert markers["high_count"] == 0


def test_score_text_output_shape_and_range():
    res = scorer.score_text("I definitely know how to solve this problem.")
    assert 0 <= res["score_percent"] <= 100
    assert res["level"] in {"Low", "Medium", "High"}
    assert res["stats"]["high_count"] >= 1
    assert {m["word"] for m in res["markers"]["high"]} >= {"definitely"}


def test_hedged_text_scores_below_assertive_text():
    hedged = scorer.score_text("Maybe we could try it, perhaps it helps, I kind of guess.")
    assertive = scorer.score_text("We verified every step; the result is clearly correct.")
    assert hedged["score_percent"] < assertive["score_percent"]
