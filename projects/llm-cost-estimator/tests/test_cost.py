import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cost  # noqa: E402


def test_cost_math_exact():
    # 1,000,000 input + 1,000,000 output on claude-sonnet-4 ($3 in, $15 out)
    e = cost.estimate("claude-sonnet-4", 1_000_000, 1_000_000)
    assert e["input_cost"] == 3.0
    assert e["output_cost"] == 15.0
    assert e["cost_per_call"] == 18.0
    # half a million tokens scales linearly
    e2 = cost.estimate("claude-sonnet-4", 500_000, 0)
    assert e2["cost_per_call"] == 1.5


def test_context_fit_logic():
    fits = cost.estimate("gpt-4o", 100_000, 20_000)   # ctx 128k, used 120k
    assert fits["fits"] is True
    assert fits["context_used_pct"] == round(100 * 120_000 / 128_000, 2)
    over = cost.estimate("gpt-4o", 130_000, 5_000)    # 135k > 128k
    assert over["fits"] is False


def test_scale_per_day_month():
    e = cost.with_scale(cost.estimate("claude-haiku-4", 1_000_000, 0), calls_per_day=10)
    # input cost $0.80/call * 10 = $8/day, *30 = $240/month
    assert e["cost_per_day"] == 8.0
    assert e["cost_per_month"] == 240.0


def test_compare_sorted_and_complete():
    rows = cost.compare(10_000, 1_000)
    assert len(rows) == len(cost.MODELS)
    costs = [r["cost_per_call"] for r in rows]
    assert costs == sorted(costs)              # ascending by cost
    # gpt-4o-mini should be among the cheapest here
    assert rows[0]["cost_per_call"] <= cost.estimate("gpt-4o", 10_000, 1_000)["cost_per_call"]


def test_unknown_model_raises():
    try:
        cost.estimate("not-a-model", 1, 1)
        assert False, "should have raised"
    except KeyError:
        pass


def test_token_estimate_reasonable():
    # ~4 chars/token: a 400-char string should be roughly 60-160 tokens.
    n = cost.est_tokens("word " * 80)  # 400 chars, 80 words
    assert 40 <= n <= 200
    assert cost.est_tokens("") == 0
