# Quick start on one 12 GB card

Everything — brain, ears and voice — on a single 12 GB GPU (an RTX 3080 Ti,
4070, or similar). On a Windows PC the GPU pieces run in **WSL Ubuntu** and
the companion itself runs on Windows; on a Linux machine, run it all in one
place. `care hardware --gpus 12` prints the arithmetic behind these choices.

## Step 0 — one-time installs

Windows needs only Python 3.10+ — text mode has zero dependencies. WSL
Ubuntu (where the GPU work happens) needs:

```bash
sudo apt install -y git build-essential cmake
curl -LsSf https://astral.sh/uv/install.sh | sh     # then open a new terminal
nvidia-smi    # should list your GPU - if yes, CUDA in WSL is ready
```

## Step 1 — the companion itself (2 minutes, Windows)

```powershell
cd <the project folder>
python care.py setup     # answer the questions; pick brain 1 (local)
python care.py talk      # works immediately - offline replies until the brain is up
python care.py doctor    # the health check
```

## Step 2 — fix `brain local (local-model) [not reachable]`

That line means: `.env` says `CARE_BRAIN=local`, so the companion looks for
a model server at `http://127.0.0.1:8080/v1` — and nothing is listening yet.
It is not an error; reminders and orientation work regardless. To make it
`[ok]`, start a model server in WSL:

```bash
# build llama.cpp once
cd ~ && git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
cmake -B build -DGGML_CUDA=ON && cmake --build build --config Release -j

# download a model (the sweet spot for warm conversation on 12 GB)
uv tool install "huggingface_hub[cli]"
mkdir -p ~/models && hf download bartowski/Qwen2.5-7B-Instruct-GGUF \
  Qwen2.5-7B-Instruct-Q4_K_M.gguf --local-dir ~/models
# (older installs name the command:  huggingface-cli download ...)

# start it - this script has the calm-wording sampler settings built in
cd <the project folder>
CARE_MODEL_PATH=~/models/Qwen2.5-7B-Instruct-Q4_K_M.gguf bash scripts/start_model_server.sh
```

Windows reaches WSL at `127.0.0.1` automatically, so on the Windows side
`python care.py doctor` now shows `brain local [ok]`. No GPU today? Setup's
other options work too: `CARE_BRAIN=openai` / `anthropic` with a key in
`.env`, or `CARE_BRAIN=offline`.

## Step 3 — the voice server (second WSL window)

```bash
cd <the project folder>
CARE_STT_MODEL=openai/whisper-small bash scripts/start_voice_server.sh
```

First run installs the [HF speech-to-speech](https://github.com/huggingface/speech-to-speech)
server into `~/speech-to-speech` by itself and downloads models — give it
several minutes. It speaks with one of that project's original voices
(*Aiden* by default; change `CARE_VOICE_SPEAKER` in `.env`).

**Fitting 12 GB:** the warm Qwen3-TTS voice (4.5 GB) + whisper-small (~1 GB)
+ the 7B brain (6.1 GB) is tight but fits. If VRAM complains, either use the
light voice (`CARE_TTS=kokoro`, 0.4 GB) or a smaller brain
(`Qwen2.5-3B-Instruct`, 3.0 GB). If listening misbehaves with quiet or older
voices, the rock-solid English-only alternative:

```bash
CARE_STT=parakeet CARE_STT_MODEL=nvidia/parakeet-tdt-0.6b-v3 bash scripts/start_voice_server.sh
```

## Step 4 — talk to it out loud (Windows)

```powershell
cd <the project folder>
pip install -e ".[voice]"
python care.py doctor     # should show: voice server 127.0.0.1:8765 [reachable]
python care.py listen
```

Daily start order: brain (WSL) → voice (WSL) → `listen` (Windows).
`python care.py dashboard` gives the family page at http://127.0.0.1:8770,
and [DEMO.md](DEMO.md) is a seven-stop tour of every behaviour.
