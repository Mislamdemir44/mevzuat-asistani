"""Maddelerin anlam vektörleri. Hazır dosya depoda gelir; yeniden üretmek için: python -m mevzuat.vektor"""
import hashlib
from pathlib import Path

import numpy as np

MODEL = "intfloat/multilingual-e5-small"
DOSYA = Path(__file__).resolve().parents[1] / "vektorler.npz"


def ozet(madde: dict) -> int:
    """Metin değişirse eski vektör kullanılmasın diye her vektör metnin özetiyle saklanır."""
    return int.from_bytes(hashlib.sha256((madde["kanun_adi"] + "\n" + madde["metin"]).encode()).digest()[:8], "big")


class Vektorlestirici:
    def __init__(self):
        from transformers import AutoModel, AutoTokenizer
        self.bolucu = AutoTokenizer.from_pretrained(MODEL)
        self.model = AutoModel.from_pretrained(MODEL).eval()

    def cevir(self, metinler: list[str]) -> np.ndarray:
        import torch
        girdi = self.bolucu(metinler, padding=True, truncation=True, max_length=200, return_tensors="pt")
        with torch.inference_mode():
            cikti = self.model(**girdi).last_hidden_state
        maske = girdi["attention_mask"].unsqueeze(-1)
        v = ((cikti * maske).sum(1) / maske.sum(1)).numpy()
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def soru(self, metin: str) -> np.ndarray:
        return self.cevir(["query: " + metin])[0]


def uret(maddeler: list[dict]) -> None:
    v = Vektorlestirici()
    metinler = [f"passage: {m['kanun_adi'][:120]}. {m['metin'][:1000]}" for m in maddeler]
    sira = sorted(range(len(metinler)), key=lambda i: len(metinler[i]))   # benzer uzunluklar birlikte: daha hızlı
    sonuc = np.zeros((len(metinler), 384), dtype="float32")
    for i in range(0, len(sira), 32):
        grup = sira[i:i + 32]
        sonuc[grup] = v.cevir([metinler[j] for j in grup])
        if i % 3200 == 0:
            print(f"{i}/{len(sira)}", flush=True)
    np.savez_compressed(DOSYA, ozet=np.array([ozet(m) for m in maddeler], dtype="uint64"), vektor=np.round(sonuc * 400).clip(-127, 127).astype("int8"))


def yukle(maddeler: list[dict]) -> np.ndarray | None:
    """Maddelerle aynı sırada vektörler; vektörü olmayan maddenin satırı sıfırdır."""
    if not DOSYA.exists():
        return None
    veri = np.load(DOSYA)
    yer = {int(o): i for i, o in enumerate(veri["ozet"])}
    satirlar = np.array([yer.get(ozet(m), -1) for m in maddeler])
    v = veri["vektor"].astype("float32")[satirlar]
    v[satirlar < 0] = 0
    return v / np.linalg.norm(v, axis=1, keepdims=True).clip(1e-9)


if __name__ == "__main__":
    from .veri import maddeleri_oku
    uret(maddeleri_oku())
