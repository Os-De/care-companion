#!/usr/bin/env bash
# The words: a local language model, served on port 8080.
#
# Needs llama.cpp built with your GPU:
#   git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
#   cmake -B build -DGGML_CUDA=ON && cmake --build build --config Release -j
#
# Pick a model with:  care hardware --gpus 12
set -e

MODEL="${CARE_MODEL_PATH:?set CARE_MODEL_PATH to a .gguf file}"
CTX="${CARE_CTX:-8192}"
PORT="${CARE_MODEL_PORT:-8080}"
LLAMA="${LLAMA_SERVER:-$HOME/llama.cpp/build/bin/llama-server}"

[ -f "$MODEL" ] || { echo "model not found: $MODEL"; exit 1; }
[ -x "$LLAMA" ] || { echo "llama-server not found: $LLAMA"; exit 1; }

# Settings chosen for calm, consistent wording rather than creative variety.
exec "$LLAMA" -m "$MODEL" -c "$CTX" -ngl 99 -fa on \
  --host 0.0.0.0 --port "$PORT" --alias care \
  --temp 0.6 --top-p 0.9 --min-p 0.05 --repeat-penalty 1.05
