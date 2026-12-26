"""Kanun maddelerinde arama: kelime eşleşmesi (BM25) ile anlam benzerliğini birleştirir."""
import math
import re
from collections import Counter, defaultdict

import numpy as np

from .metin import kucult, parcala, soruyu_parcala

K1, B = 1.2, 0.6
EK_AGIRLIK = 0.5        # eş anlamlıdan gelen kelimenin ağırlığı
AD_AGIRLIK = 0.35       # sorudaki kelimenin kanunun adında da geçmesi
ANLAM_AGIRLIK = 0.6     # anlam benzerliğinin son puandaki payı
TEMEL_KATKI = 0.2       # günlük hayatta en çok sorulan kanunlara küçük öncelik
TEMEL = {"6098", "4721", "5237", "4857", "6502", "634", "2004", "6698", "2918", "6100", "5271", "657", "5510", "6331", "2577", "4982", "2709"}
NUMARA = re.compile(r"\b(\d{3,4})\b\D*?((?:ek|geçici|mükerrer)\s+)?(?:madde|md\.?|m\.)\s*(\d+(?:/[a-zçğıöşü])?)")


class Arama:
    def __init__(self, maddeler: list[dict], vektorler: np.ndarray | None = None, soru_vektoru=None):
        """soru_vektoru: metni vektöre çeviren işlev. Verilmezse yalnızca kelime araması yapılır."""
        self.maddeler = maddeler
        self.vektorler = vektorler
        self.soru_vektoru = soru_vektoru if vektorler is not None else None
        self.numara = {(m["kanun_no"], kucult(m["madde"] or "")): i for i, m in reversed(list(enumerate(maddeler)))}

        gecisler: dict[str, list[tuple[int, int]]] = defaultdict(list)
        uzunluk = np.zeros(len(maddeler))
        for i, madde in enumerate(maddeler):
            kokler = parcala(madde["metin"])
            uzunluk[i] = len(kokler)
            for kok, adet in Counter(kokler).items():
                gecisler[kok].append((i, adet))
        ortalama = uzunluk.mean() or 1
        self.dizin, self.idf = {}, {}
        for kok, liste in gecisler.items():
            yer, adet = np.array(liste).T
            self.idf[kok] = math.log(1 + (len(maddeler) - len(yer) + 0.5) / (len(yer) + 0.5))
            self.dizin[kok] = yer, self.idf[kok] * adet * (K1 + 1) / (adet + K1 * (1 - B + B * uzunluk[yer] / ortalama))

        self.kanun_maddeleri = defaultdict(list)
        self.ad_kokleri = {}
        self.katsayi = np.ones(len(maddeler))
        for i, madde in enumerate(maddeler):
            no, ad = madde["kanun_no"], madde["kanun_adi"]
            self.kanun_maddeleri[no].append(i)
            self.ad_kokleri.setdefault(no, set(parcala(ad)) - {"kanun"})
            # Değişiklik kanunları ve geçici maddeler genel sorularda geride kalsın
            if "değişiklik yapılması" in kucult(ad):
                self.katsayi[i] *= 0.6
            if (madde["madde"] or "Geçici").startswith("Geçici"):
                self.katsayi[i] *= 0.75
        self.temel = np.array([TEMEL_KATKI if m["kanun_no"] in TEMEL else 0.0 for m in maddeler])

    def ara(self, soru: str, adet: int = 5) -> list[dict]:
        puan = self._kelime_puani(soru)
        if puan.max(initial=0) > 0:
            puan = puan / puan.max()
        if self.soru_vektoru:
            benzerlik = self.vektorler @ self.soru_vektoru(soru)
            # e5 benzerlikleri dar bir aralıktadır; en iyi 200 aday arasında 0-1'e yayılır
            esik = np.partition(benzerlik, -min(200, len(benzerlik)))[-min(200, len(benzerlik))]
            anlam = ((benzerlik - esik) / ((benzerlik.max() - esik) or 1)).clip(0)
            puan = (1 - ANLAM_AGIRLIK) * puan + ANLAM_AGIRLIK * anlam
        puan = np.where(puan > 0, (puan + self.temel) * self.katsayi, 0)

        dogrudan = self._dogrudan(soru)
        if dogrudan is not None:
            puan[dogrudan] = 9
        sira = np.argsort(-puan, kind="stable")[:adet]
        return [{**self.maddeler[i], "puan": round(float(min(puan[i], 1)), 3)} for i in sira if puan[i] > 0]

    def _kelime_puani(self, soru: str) -> np.ndarray:
        asil, ek = soruyu_parcala(soru)
        puan = np.zeros(len(self.maddeler))
        for kokler, agirlik in ((asil, 1.0), (ek, EK_AGIRLIK)):
            for kok in dict.fromkeys(kokler):
                if kok in self.dizin:
                    yer, deger = self.dizin[kok]
                    puan[yer] += agirlik * deger
        for no, ad in self.ad_kokleri.items():
            ortak = [k for k in dict.fromkeys(asil + ek) if k in ad or k == no]
            if ortak:
                yerler = self.kanun_maddeleri[no]
                puan[yerler] += np.where(puan[yerler] > 0, AD_AGIRLIK * sum(self.idf.get(k, 3) for k in ortak), 0)
        return puan

    def _dogrudan(self, soru: str) -> int | None:
        """'4857 sayılı kanun madde 17' ya da '6098 m. 342' gibi doğrudan başvurular."""
        bulunan = NUMARA.search(kucult(soru))
        if not bulunan:
            return None
        return self.numara.get((bulunan[1], f"{(bulunan[2] or '').strip()} madde {bulunan[3]}".strip()))
