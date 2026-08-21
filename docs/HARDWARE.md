# What hardware do I need?

Short answer: **anything, including nothing**. There are three ways to run the
companion, and only the first needs a graphics card.

Run this on the machine you are thinking of using:

```bash
care hardware --gpus 12 6      # the GB of each card you have
care hardware                  # or with no cards at all
```

Everything below is what that command is doing.

---

## The three parts

| part | what it does | GPU memory | can it use the CPU? |
|---|---|---|---|
| voice activity detection | notices when someone is speaking | 0.05 GB | yes |
| speech to text | turns speech into words | 0.6–2.0 GB | yes (slower) |
| the voice | turns words into speech | 0.4–4.5 GB | small model only |
| face recognition | names who is in the room | 0 GB | yes, always |
| the language model | the conversation itself | 1–20 GB | yes (slowly) |

Speech figures are measured on a real deployment (an RTX 3050 6 GB and an
RTX 3080 Ti 12 GB). The language model figure is arithmetic — see below.

### Speech presets

| preset | what you get | GPU memory |
|---|---|---|
| `text-only` | no speech at all | 0.05 GB |
| `light` | small speech-to-text, small clear voice | ~1.05 GB |
| `balanced` | accurate speech-to-text, small clear voice | ~2.25 GB |
| `best-voice` | fastest listening, warmest voice | ~6.5 GB |

`balanced` is the right default for most homes. `best-voice` is worth it only
if the person's speech is quiet or slurred, or the room is noisy.

---

## The language model arithmetic

You can check every number by hand:

```
memory = weights + conversation memory + about 0.9 GB of working room

weights            = parameters x bytes-per-parameter
conversation memory = 2 x layers x kv-heads x head-size x tokens x 2 bytes
```

Bytes per parameter, for the usual GGUF quantisations:

| quality | bytes/parameter | note |
|---|---|---|
| `F16` | 2.00 | full size, rarely needed |
| `Q8_0` | 1.06 | excellent |
| `Q6_K` | 0.82 | excellent |
| `Q5_K_M` | 0.72 | very good |
| `Q4_K_M` | 0.60 | **the usual choice** |
| `IQ4_XS` | 0.53 | when memory is tight |

So a 7.5-billion-parameter model at `Q4_K_M`:

```
weights  = 7.5e9 x 0.60 / 1024^3   = 4.2 GB
memory   = 2 x 32 x 8 x 128 x 8192 x 2 / 1024^3 = 1.0 GB
working room                        = 0.9 GB
total                               = 6.1 GB
```

Add the speech preset on top if they share a card.

### What fits

| your card | with `balanced` speech | good enough for? |
|---|---|---|
| 4 GB | a 1B model, or none | reminders and orientation — genuinely useful |
| 6 GB | a 3B model | short warm conversation |
| 8 GB | a 7B model | comfortable, natural conversation |
| 12 GB | a 7–14B model | very good |
| 16 GB+ | a 14B model with a long memory | excellent |
| 24–32 GB | a 32B model | as good as local gets |

**A smaller model is not a failure.** The parts that matter most for someone
with dementia — the reminder at the right time, the day and date, the calm
voice — do not need a big model at all.

---

## Splitting across two computers

If you have an old desktop and a laptop, this is the layout to use:

```
care computer (the one in the room)        model computer (anywhere on the LAN)
  microphone + speaker                       the language model
  voice activity detection                   port 8080
  speech to text
  the voice
  face recognition
```

**Speech must live next to the microphone.** Every network hop between the
person and the sound is delay they hear as an awkward pause. The language model
can be in another room, or in a cupboard, because it already talks over HTTP.

Set it up by pointing one setting at the other machine:

```bash
# in .env on the care computer
CARE_BRAIN_URL=http://192.168.0.50:8080/v1
```

`care hardware --gpus 12 6` prints the exact split for the cards you have.

---

## No GPU at all

Two good options, both fully supported:

**1. Use an API.** Put this in `.env`:

```bash
CARE_BRAIN=anthropic
ANTHROPIC_API_KEY=sk-...
# or
CARE_BRAIN=openai
OPENAI_API_KEY=sk-...
```

The conversation then happens in the cloud (read the privacy note in
[SAFETY.md](SAFETY.md)), and the computer in the room only needs to listen and
speak — a modern laptop CPU manages that with the `light` preset.

**2. Use no model at all.** Set `CARE_BRAIN=offline`. Reminders, the day and
date, where they are, and reassurance all keep working. For many people this is
already most of the value.
