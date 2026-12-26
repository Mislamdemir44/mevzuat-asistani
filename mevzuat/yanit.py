"""Bulunan maddelerden, bilgisayarda çalışan Ollama ile kısa bir cevap yazar. Ollama yoksa yalnızca maddeler gösterilir."""
import json
import os
import re
import urllib.request

ADRES = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.getenv("OLLAMA_MODEL")

YONERGE = """Aşağıdaki numaralı kanun maddelerine dayanarak soruyu Türkçe, en fazla dört cümleyle cevapla.
Kurallar: Yalnızca bu maddelerde yazanı kullan. Her cümlenin sonuna dayandığı maddenin numarasını [1] biçiminde yaz.
Maddelerde cevap yoksa yalnızca "Bulunan maddelerde bu sorunun cevabı yok." yaz."""


def _istek(yol: str, veri: dict | None = None, sure: float = 2):
    istek = urllib.request.Request(ADRES + yol, data=json.dumps(veri).encode() if veri else None,
                                   headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=sure) as cevap:
        return json.load(cevap)


def model_adi() -> str | None:
    """Kullanılacak model: OLLAMA_MODEL ya da kurulu ilk sohbet modeli. Ollama kapalıysa None."""
    try:
        kurulu = [m["name"] for m in _istek("/api/tags")["models"] if "embed" not in m["name"]]
    except (OSError, ValueError, KeyError):
        return None
    if MODEL:
        return MODEL if any(ad in (MODEL, MODEL + ":latest") for ad in kurulu) else None
    return kurulu[0] if kurulu else None


def yaz(soru: str, maddeler: list[dict]) -> str | None:
    model = model_adi()
    if not model or not maddeler:
        return None
    kaynak = "\n\n".join(f"[{i}] {m['kanun_adi']}, {m['madde'] or 'madde numarası bilinmiyor'}:\n{m['metin'][:2500]}"
                         for i, m in enumerate(maddeler, 1))
    try:
        cevap = _istek("/api/chat", {
            "model": model, "stream": False, "think": False, "options": {"temperature": 0},
            "messages": [{"role": "system", "content": YONERGE}, {"role": "user", "content": f"{kaynak}\n\nSoru: {soru}"}],
        }, sure=180)["message"]["content"]
    except (OSError, ValueError, KeyError):
        return None
    return denetle(cevap, len(maddeler))


def denetle(cevap: str, kaynak_sayisi: int) -> str | None:
    """Model, verilmeyen bir kaynağa atıf yaptıysa ya da hiç kaynak göstermediyse cevap gösterilmez."""
    cevap = re.sub(r"<think>.*?</think>", "", cevap, flags=re.S).strip()
    if cevap.startswith("Bulunan maddelerde"):
        return cevap
    atiflar = {int(n) for n in re.findall(r"\[(\d+)\]", cevap)}
    return cevap if atiflar and max(atiflar) <= kaynak_sayisi and min(atiflar) >= 1 else None
