"""How much GPU memory does this need, and how do I split it across machines?

Every figure below is either arithmetic you can check, or a measured number
from a real deployment of this stack (noted as MEASURED). Nothing is invented.

Three questions this answers:
  1. Can my machine run the companion at all?
  2. Which model size should I choose for the GPU I have?
  3. I have two or three computers - what should go where?
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------- LLM weights
# Effective bytes per parameter for llama.cpp GGUF quantisations. These are the
# well-known ratios (bits-per-weight / 8) including the small per-block scales.
QUANTS: dict[str, float] = {
    "F16":     2.00,
    "Q8_0":    1.06,
    "Q6_K":    0.82,
    "Q5_K_M":  0.72,
    "Q4_K_M":  0.60,
    "Q4_0":    0.56,
    "IQ4_XS":  0.53,
    "Q3_K_M":  0.48,
}


@dataclass
class ModelShape:
    """What the KV cache costs depends on the architecture, not just size."""
    name: str
    params_b: float          # billions of parameters
    layers: int
    kv_heads: int            # grouped-query attention: KV heads, not all heads
    head_dim: int
    note: str = ""

    def weights_gb(self, quant: str = "Q4_K_M") -> float:
        bpp = QUANTS.get(quant.upper(), QUANTS["Q4_K_M"])
        return self.params_b * 1e9 * bpp / 1024 ** 3

    def kv_gb(self, ctx_tokens: int = 8192, kv_bits: int = 16) -> float:
        """2 (K and V) x layers x kv_heads x head_dim x tokens x bytes."""
        per_token = 2 * self.layers * self.kv_heads * self.head_dim * (kv_bits / 8)
        return per_token * ctx_tokens / 1024 ** 3

    def total_gb(self, quant: str = "Q4_K_M", ctx_tokens: int = 8192,
                 kv_bits: int = 16, overhead_gb: float = 0.9) -> float:
        return self.weights_gb(quant) + self.kv_gb(ctx_tokens, kv_bits) + overhead_gb


# A few common shapes. Sizes are approximate but the arithmetic is transparent -
# check any model's config.json (num_hidden_layers, num_key_value_heads,
# hidden_size / num_attention_heads) and add your own with --custom.
MODELS: dict[str, ModelShape] = {
    "tiny-1b":   ModelShape("small 1B class", 1.0, 16, 8, 64,
                            "fits anywhere, simple replies"),
    "small-3b":  ModelShape("3B class", 3.0, 28, 4, 128,
                            "good enough for reminders and short chat"),
    "mid-7b":    ModelShape("7-8B class", 7.5, 32, 8, 128,
                            "the sweet spot for warm conversation"),
    "large-14b": ModelShape("13-14B class", 14.0, 40, 8, 128,
                            "noticeably better wording"),
    "xl-32b":    ModelShape("32B class", 32.0, 64, 8, 128,
                            "needs a big card; excellent"),
}

# ------------------------------------------------------- speech + vision parts
# MEASURED on the reference deployment (RTX 3050 6 GB and RTX 3080 Ti 12 GB).
@dataclass
class Component:
    key: str
    label: str
    vram_gb: float
    cpu_ok: bool
    note: str


SPEECH_PARTS: dict[str, Component] = {
    "vad":            Component("vad", "voice activity detection", 0.05, True,
                                "Silero VAD - tiny, runs fine on CPU"),
    "stt_small":      Component("stt_small", "speech to text (small)", 0.6, True,
                                "Whisper small - good for quiet rooms"),
    "stt_accurate":   Component("stt_accurate", "speech to text (accurate)", 1.8, False,
                                "Whisper large-v3-turbo - best for older voices"),
    "stt_fast_en":    Component("stt_fast_en", "speech to text (fast, English)", 2.0, False,
                                "Parakeet TDT - lowest latency, English only"),
    "tts_light":      Component("tts_light", "voice (light)", 0.4, True,
                                "Kokoro 82M - clear, natural, very small"),
    "tts_natural":    Component("tts_natural", "voice (natural)", 4.5, False,
                                "Qwen3-TTS 1.7B - warmest, most human"),
    "faces":          Component("faces", "face recognition", 0.0, True,
                                "OpenCV YuNet + SFace - CPU only, ~40 MB of RAM"),
}

PRESETS: dict[str, list[str]] = {
    "text-only":  ["vad"],
    "light":      ["vad", "stt_small", "tts_light"],
    "balanced":   ["vad", "stt_accurate", "tts_light", "faces"],
    "best-voice": ["vad", "stt_fast_en", "tts_natural", "faces"],
}


@dataclass
class Plan:
    llm_gb: float
    speech_gb: float
    parts: list[Component] = field(default_factory=list)
    model: ModelShape | None = None
    quant: str = "Q4_K_M"
    ctx: int = 8192

    @property
    def total_gb(self) -> float:
        return self.llm_gb + self.speech_gb


def build_plan(model_key: str = "mid-7b", quant: str = "Q4_K_M",
               ctx_tokens: int = 8192, preset: str = "balanced",
               kv_bits: int = 16, cpu_offload: bool = False) -> Plan:
    model = MODELS.get(model_key)
    llm_gb = model.total_gb(quant, ctx_tokens, kv_bits) if model else 0.0
    parts = [SPEECH_PARTS[k] for k in PRESETS.get(preset, PRESETS["balanced"])]
    speech_gb = sum(p.vram_gb for p in parts
                    if not (cpu_offload and p.cpu_ok))
    return Plan(llm_gb, speech_gb, parts, model, quant, ctx_tokens)


def fits(plan: Plan, gpu_gb: float, headroom_gb: float = 0.8) -> bool:
    """Leave headroom: the desktop, the display and drivers all take a slice."""
    return plan.total_gb + headroom_gb <= gpu_gb


def biggest_model_for(gpu_gb: float, preset: str = "balanced",
                      quant: str = "Q4_K_M", ctx_tokens: int = 8192) -> str:
    """The largest model that still leaves room for speech on this card."""
    best = "none"
    for key in ("tiny-1b", "small-3b", "mid-7b", "large-14b", "xl-32b"):
        if fits(build_plan(key, quant, ctx_tokens, preset), gpu_gb):
            best = key
    return best


def split_across(gpus: list[float], preset: str = "balanced",
                 quant: str = "Q4_K_M", ctx_tokens: int = 8192) -> dict:
    """Put the pieces on the machines you actually have.

    The rule is simple and it is about latency, not tidiness: SPEECH must sit
    on the machine with the microphone (every network hop is delay the person
    hears as a pause). The language model can live anywhere on the LAN, because
    it already speaks over HTTP.
    """
    if not gpus:
        return {"ok": False, "why": "no GPUs given"}
    gpus = sorted(gpus, reverse=True)
    speech = build_plan("tiny-1b", quant, ctx_tokens, preset).speech_gb
    layout: list[dict] = []
    if len(gpus) == 1:
        card = gpus[0]
        room = card - speech - 0.8
        model = "none"
        for key in ("tiny-1b", "small-3b", "mid-7b", "large-14b", "xl-32b"):
            m = MODELS[key]
            if m.total_gb(quant, ctx_tokens) <= room:
                model = key
        layout.append({"machine": "this computer", "gpu_gb": card,
                       "runs": ["speech", f"language model ({model})"],
                       "uses_gb": round(speech + (MODELS[model].total_gb(quant, ctx_tokens)
                                                  if model in MODELS else 0), 1)})
        return {"ok": model != "none", "layout": layout, "model": model,
                "advice": ("Everything on one machine. Keep an eye on free VRAM "
                           "if you also use this computer for other things.")}

    # two or more machines: speech next to the microphone, model on the biggest card
    speech_card = gpus[-1]      # the smaller card is plenty for speech
    model_card = gpus[0]
    model = biggest_model_for(model_card, preset="text-only", quant=quant,
                              ctx_tokens=ctx_tokens)
    layout.append({"machine": "care computer (microphone + speaker)",
                   "gpu_gb": speech_card, "runs": ["speech", "face recognition"],
                   "uses_gb": round(speech, 1)})
    layout.append({"machine": "model computer (anywhere on the network)",
                   "gpu_gb": model_card, "runs": [f"language model ({model})"],
                   "uses_gb": round(MODELS[model].total_gb(quant, ctx_tokens), 1)
                   if model in MODELS else 0})
    if len(gpus) > 2:
        layout.append({"machine": "spare computer", "gpu_gb": gpus[1],
                       "runs": ["nothing needed - keep as a backup"], "uses_gb": 0})
    return {"ok": model != "none", "layout": layout, "model": model,
            "advice": ("Speech stays beside the microphone so replies feel "
                       "instant; the language model can be in another room.")}


def report(gpus: list[float] | None = None, preset: str = "balanced",
           quant: str = "Q4_K_M", ctx_tokens: int = 8192) -> str:
    """A plain-language plan, printed for the person setting this up."""
    lines: list[str] = []
    add = lines.append
    add("CARE COMPANION - what your hardware can do")
    add("=" * 52)
    add("")
    add(f"speech setting: {preset}   model quality: {quant}   memory of the "
        f"conversation: {ctx_tokens} tokens")
    add("")
    add("PARTS THAT LISTEN AND SPEAK")
    plan = build_plan("mid-7b", quant, ctx_tokens, preset)
    for p in plan.parts:
        where = "GPU or CPU" if p.cpu_ok else "GPU"
        add(f"  {p.label:<28} {p.vram_gb:>5.2f} GB  ({where})  {p.note}")
    add(f"  {'speech total':<28} {plan.speech_gb:>5.2f} GB")
    add("")
    add("LANGUAGE MODEL SIZES")
    add(f"  {'model':<14}{'weights':>9}{'memory':>9}{'total':>9}   {'note'}")
    for key, m in MODELS.items():
        add(f"  {key:<14}{m.weights_gb(quant):>8.1f}G{m.kv_gb(ctx_tokens):>8.1f}G"
            f"{m.total_gb(quant, ctx_tokens):>8.1f}G   {m.note}")
    add("")
    add("  (total = weights + conversation memory + about 0.9 GB of working room)")
    add("")
    if gpus:
        add("YOUR MACHINES")
        for g in gpus:
            best = biggest_model_for(g, preset, quant, ctx_tokens)
            label = MODELS[best].note if best in MODELS else "too small for a model"
            add(f"  {g:>5.0f} GB card  ->  best model: {best:<10} {label}")
        add("")
        result = split_across(list(gpus), preset, quant, ctx_tokens)
        add("SUGGESTED LAYOUT")
        for item in result["layout"]:
            add(f"  {item['machine']} ({item['gpu_gb']:.0f} GB): "
                f"{', '.join(item['runs'])}  [uses about {item['uses_gb']} GB]")
        add("")
        add(f"  {result['advice']}")
        if not result["ok"]:
            add("")
            add("  NOTE: no language model fits comfortably. Two good options:")
            add("    - use the 'light' speech setting to free memory, or")
            add("    - set CARE_BRAIN=openai / anthropic and use an API instead "
                "(then you need no GPU at all).")
    else:
        add("Tell me your cards to get a layout, e.g.  --gpus 12 8")
    add("")
    add("NO GPU AT ALL? Set CARE_BRAIN=openai or anthropic in .env and use the")
    add("'light' speech setting - a modern laptop CPU handles it.")
    return "\n".join(lines)
