# Setting it up

Three levels. Start at the first one — it takes five minutes and is already
useful.

---

## 1. Text only (five minutes, no GPU, no accounts)

```bash
git clone https://github.com/Os-De/care-companion
cd care-companion
python care.py setup
```

No pip and no install needed - `care.py` runs straight from the folder, on
Windows, Mac and Linux alike (write `python3` on Mac/Linux). If you prefer an
installed `care` command:

```bash
pip install -e .
care setup
```

`care setup` asks who the companion is for, who you are, and helps add the
first few reminders. Then:

```bash
care talk        # try a conversation
care dashboard   # the family's page: http://127.0.0.1:8770
```

With no language model configured, replies come from the built-in offline
brain: reminders, the day and time, where they are, and reassurance. Set
`CARE_BRAIN=offline` in `.env` to keep it that way deliberately.

### If `care` is "not recognized" (Windows, usually)

pip put `care.exe` in a Scripts folder that is not on your PATH. It warns
about this during install. There is nothing to repair — use this form instead,
which works everywhere:

```
python -m carecompanion setup
python -m carecompanion talk
python -m carecompanion dashboard
```

If you would rather have the short `care` command, add the folder pip named in
its warning to your PATH:

```powershell
# the exact path is in the pip warning - this is an example
$scripts = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\Scripts"
[Environment]::SetEnvironmentVariable(
    "Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$scripts", "User")
```

Then open a **new** terminal for it to take effect.

### Linux and WSL (Ubuntu)

`python3 care.py setup` works with nothing else installed. Two Ubuntu-specific
traps if you go the pip route instead:

- **Ubuntu 22.04's bundled pip is too old** for modern editable installs and
  fails with *"its build backend is missing the 'build_editable' hook"*.
  Upgrade it once, then install:

  ```bash
  python3 -m pip install --upgrade pip setuptools
  python3 -m pip install -e .
  ```

- **Do not `apt install care`.** If the `care` command is missing, Ubuntu
  suggests it - but that package is an unrelated Linux archiving tool that
  happens to share the name. (`sudo apt remove care` undoes it.) Use
  `python3 care.py ...` or `python3 -m carecompanion ...` instead.

---

## 2. Add a language model

### Option A — an API key (easiest)

Put one of these in `.env`:

```bash
CARE_BRAIN=anthropic
ANTHROPIC_API_KEY=sk-ant-...

# or
CARE_BRAIN=openai
OPENAI_API_KEY=sk-...
CARE_BRAIN_MODEL=gpt-4o-mini
```

Check it: `care doctor`

### Option B — a local model (private, free, needs a GPU)

Find out what fits:

```bash
care hardware --gpus 12
```

Then build llama.cpp and download a GGUF model of the recommended size:

```bash
git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
cmake -B build -DGGML_CUDA=ON && cmake --build build --config Release -j
```

Start it:

```bash
CARE_MODEL_PATH=~/models/your-model-Q4_K_M.gguf ./scripts/start_model_server.sh
```

And point the companion at it (this is the default):

```bash
CARE_BRAIN=local
CARE_BRAIN_URL=http://127.0.0.1:8080/v1
```

---

## 3. Add the voice

The companion speaks through the [HuggingFace speech-to-speech](https://github.com/huggingface/speech-to-speech)
realtime server, using one of its **original, standard voices** (the default
speaker is *Aiden*; change it with `CARE_VOICE_SPEAKER` in `.env`). There is
deliberately no voice cloning: a machine speaking in a familiar person's
voice is confusing and unkind to someone who is disoriented.

The launch scripts install the server by themselves on first run (they need
`git` and [`uv`](https://docs.astral.sh/uv/)).

### Linux — or Windows via WSL (recommended on a Windows PC)

```bash
./scripts/start_voice_server.sh

# on a small card (6 GB or less)
CARE_STT_MODEL=openai/whisper-small CARE_TTS=kokoro ./scripts/start_voice_server.sh

# no GPU at all
CARE_DEVICE=cpu CARE_STT_MODEL=openai/whisper-small CARE_TTS=kokoro ./scripts/start_voice_server.sh
```

On a Windows PC with an NVIDIA card, run that same script inside **WSL
Ubuntu** — the GPU works there, and Windows reaches the server at
`127.0.0.1:8765` automatically. So: server in WSL, and `care listen` (the
microphone and speakers) on the Windows side.

If speech recognition ever misbehaves with quiet or older voices, an
English-only model that is rock-solid in long-running use:

```bash
CARE_STT=parakeet CARE_STT_MODEL=nvidia/parakeet-tdt-0.6b-v3 ./scripts/start_voice_server.sh
```

### Native Windows (best effort)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_voice_server.ps1
```

Some of the speech dependencies are Linux-first; if this route argues with
you, WSL above is the proven one.

### Then, on the care computer

```bash
pip install -e ".[voice]"
care listen        # or:  python care.py listen
```

`care doctor` shows at a glance whether the voice server is reachable.

---

## Everything at once

```bash
care doctor
```

It checks the data folder, the database, the language model and the audio, and
tells you in plain words what to do about anything that is not working.

---

## Making it start by itself

The companion should be running before anyone needs it.

**Linux (systemd):**

```bash
sudo tee /etc/systemd/system/care-dashboard.service > /dev/null <<'EOF'
[Unit]
Description=Care Companion dashboard
After=network-online.target

[Service]
User=YOURUSER
WorkingDirectory=/home/YOURUSER/care-companion
ExecStart=/usr/bin/python3 -m carecompanion.cli dashboard
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now care-dashboard
```

**Windows:** Task Scheduler → Create Task → trigger *At log on* → action
`python -m carecompanion.cli dashboard`, starting in the project folder.

---

## All the settings

Copy `.env.example` to `.env` and change what you need. Every setting has a
sensible default; nothing must be set for the companion to run.

The ones people actually reach for: `CARE_PERSON_NAME`, `CARE_PLACE` (said
aloud: "You are at ..."), `CARE_QUIET_HOURS`, `CARE_MEMORY_MINUTES` (how often
a remembered detail is offered back; 0 = off), `CARE_VOICE_SPEAKER` (one of
the speech server's original voices; default Aiden) and `CARE_BRAIN`
(local / openai / anthropic / offline). The full list with comments is in
[.env.example](../.env.example).
