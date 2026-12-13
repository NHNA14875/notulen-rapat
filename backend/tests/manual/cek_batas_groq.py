"""Cek batas akun Groq TERBARU langsung dari header respons (memakai ±100 token kuota).

Mengirim satu permintaan mini ke GROQ_MODEL, lalu mencetak semua header `x-ratelimit-*` / `retry-after`
dan info model dari GET /models (gratis). API key tidak pernah dicetak; ID organisasi disensor.
Jalankan sebelum hari uji akhir untuk memastikan batas belum berubah:

    python -m tests.manual.cek_batas_groq

Arti header Groq (https://console.groq.com/docs/rate-limits):
  x-ratelimit-limit-requests / -remaining-requests / -reset-requests  → permintaan per HARI (RPD)
  x-ratelimit-limit-tokens   / -remaining-tokens   / -reset-tokens    → token per MENIT (TPM)
Batas token per hari (TPD) TIDAK dikirim lewat header; hanya terlihat di console atau di pesan 429 TPD.
"""
import json
import os
import sys

from app.llm import GroqProvider, _sensor, get_provider


def main() -> None:
    p = get_provider()
    if not isinstance(p, GroqProvider):
        raise SystemExit("LLM_PROVIDER di .env bukan groq.")

    r = p._http.get(f"{p.url}/models/{p.model}")
    print(f"GET /models/{p.model} → {r.status_code}")
    if r.status_code == 200:
        m = r.json()
        for k in ("id", "owned_by", "active", "context_window", "max_completion_tokens"):
            print(f"  {k}: {m.get(k)}")

    badan = {"model": p.model, "max_completion_tokens": 32, "reasoning_effort": "low",
             "messages": [{"role": "user", "content": "Balas satu kata: ok"}]}
    r = p._http.post(f"{p.url}/chat/completions", json=badan)
    print(f"\nPOST /chat/completions (permintaan mini) → {r.status_code}")
    header = {k: v for k, v in r.headers.items() if k.startswith("x-ratelimit") or k == "retry-after"}
    for k in sorted(header):
        print(f"  {k}: {header[k]}")
    if r.status_code >= 400:
        print("  pesan:", _sensor(r.text[:400]))
    else:
        print("  token dipakai:", (r.json().get("usage") or {}).get("total_tokens"))
    print("\nJSON:", json.dumps(header))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main()
