#!/usr/bin/env bash
# The ears and the mouth: a speech-to-speech realtime server (HuggingFace
# `speech-to-speech`), speaking with one of its ORIGINAL, standard voices.
#
# No cloning, no character - deliberately. A person with dementia is best
# served by a clear, calm, slightly slow voice that never pretends to be
# someone they know.
#
# First run installs everything by itself (needs git + uv + a CUDA GPU).
# Works on Linux and on Windows via WSL Ubuntu; on WSL the Windows side
# reaches it at 127.0.0.1:8765 automatically.
set -e

S2S_DIR="${S2S_DIR:-$HOME/speech-to-speech}"
VOICE_PORT="${VOICE_PORT:-8765}"
SPEAKER="${CARE_VOICE_SPEAKER:-Aiden}"       # an original, natural speaker
STT="${CARE_STT:-whisper}"
STT_MODEL="${CARE_STT_MODEL:-openai/whisper-large-v3-turbo}"
DEVICE="${CARE_DEVICE:-cuda}"                # use 'cpu' if you have no GPU
TTS="${CARE_TTS:-qwen3}"

# On a small card (6 GB or less) use the light setup instead:
#   CARE_STT_MODEL=openai/whisper-small CARE_TTS=kokoro ./start_voice_server.sh
# If speech recognition ever misbehaves with quiet or older voices, the
# English-only alternative below is rock-solid (extra install per the
# speech-to-speech README):
#   CARE_STT=parakeet CARE_STT_MODEL=nvidia/parakeet-tdt-0.6b-v3 ./start_voice_server.sh

command -v uv >/dev/null 2>&1 || {
  echo "uv is not installed. Install it once with:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
  exit 1; }

if [ ! -d "$S2S_DIR" ]; then
  echo "First run: installing the speech server into $S2S_DIR ..."
  git clone https://github.com/huggingface/speech-to-speech "$S2S_DIR"
  (cd "$S2S_DIR" && uv sync)
fi

# Never fight another server for the port - say so plainly instead.
if command -v ss >/dev/null 2>&1 && ss -ltn 2>/dev/null | grep -q ":$VOICE_PORT "; then
  echo "Port $VOICE_PORT is already in use - a voice server may already be running."
  echo "Stop it first, or start this one elsewhere with VOICE_PORT=8766."
  exit 1
fi

echo "Care Companion voice server"
echo "  speech to text : $STT ($STT_MODEL)"
echo "  voice          : $TTS, speaker $SPEAKER"
echo "  device         : $DEVICE     port: $VOICE_PORT"
echo

cd "$S2S_DIR"

# The watchdog: if the speech engine ever stops, bring it back within seconds.
# Someone may be relying on this at three in the morning.
while true; do
  if [ "$TTS" = "kokoro" ]; then
    uv run --no-sync speech-to-speech \
      --mode realtime --device "$DEVICE" \
      --stt "$STT" --stt_model_name "$STT_MODEL" \
      --tts kokoro \
      --llm_backend chat-completions \
      --responses_api_base_url "${CARE_BRAIN_URL:-http://127.0.0.1:8080/v1}" \
      --responses_api_api_key "not-needed" --responses_api_stream \
      --thresh 0.5 --min_speech_ms 500 --live_transcription_min_silence_ms 1200 \
      --ws_host 0.0.0.0 --ws_port "$VOICE_PORT"
  else
    uv run --no-sync speech-to-speech \
      --mode realtime --device "$DEVICE" \
      --stt "$STT" --stt_model_name "$STT_MODEL" \
      --tts qwen3 \
      --qwen3_tts_model_name "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice" \
      --qwen3_tts_speaker "$SPEAKER" \
      --llm_backend chat-completions \
      --responses_api_base_url "${CARE_BRAIN_URL:-http://127.0.0.1:8080/v1}" \
      --responses_api_api_key "not-needed" --responses_api_stream \
      --thresh 0.5 --min_speech_ms 500 --live_transcription_min_silence_ms 1200 \
      --ws_host 0.0.0.0 --ws_port "$VOICE_PORT"
  fi
  code=$?
  echo "[watchdog] voice server stopped (code $code) - restarting in 3s"
  sleep 3
done
