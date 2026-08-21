## Step 0 — one-time installs

Windows needs only Python 3.10+ (you have 3.14) — text mode has zero dependencies. WSL Ubuntu (where the GPU work happens) needs:

bash
sudo apt install -y git build-essential cmake
curl -LsSf https://astral.sh/uv/install.sh | sh     # then open a new terminal
nvidia-smi    # should show your RTX 3080 Ti - if yes, CUDA in WSL is ready
## Step 1 — the companion itself (2 minutes, Windows)
powershell
cd C:\Users\PC_NAME\Desktop\Copy\GitHub_dementia
python care.py setup     # answer the questions; pick brain 1 (local) since you'll run a model
python care.py talk      # works immediately - offline replies until the brain is up
python care.py doctor    # the health check
## Step 2 — fix brain local (local-model) [not reachable]

That line means: .env says CARE_BRAIN=local, so the companion looks for a model server at http://127.0.0.1:8080/v1 — and nothing is listening yet. It is not an error in the app; reminders and orientation work regardless. To make it [ok], start a model server in WSL:

bash
# in WSL - build llama.cpp once
cd ~ && git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
cmake -B build -DGGML_CUDA=ON && cmake --build build --config Release -j

# download a model (the sweet spot for warm conversation on your card)
uv tool install "huggingface_hub[cli]"
mkdir -p ~/models && hf download bartowski/Qwen2.5-7B-Instruct-GGUF \
  Qwen2.5-7B-Instruct-Q4_K_M.gguf --local-dir ~/models

# start it (this script has the calm-wording sampler settings built in)
cd /mnt/c/Users/PC_NAME/Desktop/Copy/GitHub_dementia
CARE_MODEL_PATH=~/models/Qwen2.5-7B-Instruct-Q4_K_M.gguf bash scripts/start_model_server.sh

Windows reaches WSL at 127.0.0.1 automatically, so on the Windows side python care.py doctor now shows brain local [ok], and talk gets properly conversational. (No GPU mood today? Setup's other options work too: CARE_BRAIN=openai/anthropic with a key in .env, or CARE_BRAIN=offline.)

## Step 3 — the voice server (second WSL window)
bash
cd /mnt/c/Users/PC_NAME/Desktop/Copy/GitHub_dementia
CARE_STT_MODEL=openai/whisper-small bash scripts/start_voice_server.sh

First run installs the HF speech-to-speech server into ~/speech-to-speech by itself and downloads models — give it several minutes. It speaks with the repo's original Aiden voice (change via CARE_VOICE_SPEAKER in .env).

About fitting your 12 GB card — real numbers from python care.py hardware --gpus 12: the warm Qwen3-TTS voice takes 4.5 GB and whisper-small ~1 GB, which beside the 7B brain (6.1 GB) is tight but fits; if VRAM complains, either swap the voice for the light one (CARE_TTS=kokoro, 0.4 GB — then even whisper-large-v3-turbo fits comfortably) or drop the brain to Qwen2.5-3B-Instruct (3.0 GB). And if listening ever misbehaves with quiet voices, the battle-tested English model: CARE_STT=parakeet CARE_STT_MODEL=nvidia/parakeet-tdt-0.6b-v3.

## Step 4 — talk to it out loud (Windows)
powershell
cd C:\Users\PC_NAME\Desktop\Copy\GitHub_dementia
pip install -e ".[voice]"
python care.py doctor     # should now show: voice server 127.0.0.1:8765 [reachable]
python care.py listen

Daily start order: brain (WSL) → voice (WSL) → listen (Windows). python care.py dashboard gives the family page at http://127.0.0.1:8770, and docs/DEMO.md is the seven-stop tour for your video.