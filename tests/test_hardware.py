"""The VRAM planner - the arithmetic must be checkable by hand."""
from carecompanion.hardware import (
    MODELS,
    QUANTS,
    biggest_model_for,
    build_plan,
    fits,
    report,
    split_across,
)


def test_weight_maths_is_plain_arithmetic():
    m = MODELS["mid-7b"]                       # 7.5B parameters
    expected = 7.5e9 * QUANTS["Q4_K_M"] / 1024 ** 3
    assert abs(m.weights_gb("Q4_K_M") - expected) < 0.01
    assert m.weights_gb("F16") > m.weights_gb("Q8_0") > m.weights_gb("Q4_K_M")


def test_kv_cache_grows_with_the_conversation():
    m = MODELS["mid-7b"]
    assert abs(m.kv_gb(8192) - 2 * m.kv_gb(4096)) < 0.01
    assert m.kv_gb(16384) > m.kv_gb(8192)


def test_kv_cache_maths_by_hand():
    m = MODELS["mid-7b"]                       # 32 layers, 8 kv heads, dim 128
    by_hand = 2 * 32 * 8 * 128 * 2 * 8192 / 1024 ** 3
    assert abs(m.kv_gb(8192, 16) - by_hand) < 0.001


def test_speech_costs_less_when_offloaded_to_cpu():
    on_gpu = build_plan(preset="balanced", cpu_offload=False)
    on_cpu = build_plan(preset="balanced", cpu_offload=True)
    assert on_cpu.speech_gb < on_gpu.speech_gb


def test_bigger_cards_allow_bigger_models():
    small = biggest_model_for(6)
    medium = biggest_model_for(12)
    large = biggest_model_for(32)
    order = ["none", "tiny-1b", "small-3b", "mid-7b", "large-14b", "xl-32b"]
    assert order.index(small) <= order.index(medium) <= order.index(large)


def test_a_tiny_card_is_told_the_truth():
    assert not fits(build_plan("xl-32b"), 8)


def test_one_machine_layout():
    plan = split_across([12])
    assert len(plan["layout"]) == 1
    assert "speech" in plan["layout"][0]["runs"]


def test_two_machines_put_speech_next_to_the_microphone():
    plan = split_across([12, 6])
    speech_machine = plan["layout"][0]
    assert "microphone" in speech_machine["machine"]
    assert speech_machine["gpu_gb"] == 6          # the smaller card does speech
    assert "language model" in " ".join(plan["layout"][1]["runs"])


def test_report_mentions_the_api_option_when_nothing_fits():
    text = report([2], preset="best-voice")
    assert "openai" in text.lower() or "anthropic" in text.lower()


def test_report_is_readable_without_gpus():
    text = report([])
    assert "NO GPU AT ALL" in text
