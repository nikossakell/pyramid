#!/usr/bin/env bash
# Krikri τοπικά μέσω Ollama (CPU ή GPU, ό,τι βρει το Ollama): κατεβάζει το ilsp/llama-krikri-8b-instruct:q4_k_m (~5 GB)
# και φτιάχνει το μοντέλο pyramid-krikri από το docs/results/krikri_v2/Modelfile. Ξεκινά το `ollama serve` αν δεν τρέχει.
# Μετά: LLM_BASE_URL=http://127.0.0.1:11434/v1 και LLM_MODEL=pyramid-krikri στο .env (το backend τρέχει στον host).
set -euo pipefail
cd "$(dirname "$0")/.."
command -v ollama >/dev/null || { echo "Το ollama δεν είναι εγκατεστημένο: https://ollama.com/download" >&2; exit 1; }
if ! ollama list >/dev/null 2>&1; then
  echo "Εκκίνηση ollama serve στο παρασκήνιο (log: /tmp/ollama.log)…"
  nohup ollama serve >/tmp/ollama.log 2>&1 &
  for _ in $(seq 1 30); do ollama list >/dev/null 2>&1 && break; sleep 1; done
fi
ollama pull ilsp/llama-krikri-8b-instruct:q4_k_m
ollama create pyramid-krikri -f docs/results/krikri_v2/Modelfile
echo "Δοκιμή:"
curl -s http://127.0.0.1:11434/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model":"pyramid-krikri","messages":[{"role":"user","content":"Πες γεια σε ένα παιδί."}],"max_tokens":40}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["choices"][0]["message"]["content"])'
