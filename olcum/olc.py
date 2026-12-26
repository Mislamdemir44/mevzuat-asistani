"""Aramanın doğruluğunu ölçer: python -m olcum.olc [--yalniz-kelime] [--ayrinti]"""
import json
import re
import sys
import time
from pathlib import Path

from mevzuat import vektor
from mevzuat.arama import Arama
from mevzuat.metin import kucult
from mevzuat.veri import maddeleri_oku


def beklenen_ad(no: str) -> str:
    return f"Ek Madde {no[3:]}" if no.startswith("Ek ") else f"Madde {no}"


def main() -> None:
    maddeler = maddeleri_oku()
    sorular = json.loads((Path(__file__).parent / "sorular.json").read_text(encoding="utf-8"))

    # Cevap anahtarını doğrula: beklenen madde gerçekten o ifadeyi içermeli
    for soru, kanun, nolar, ifade in sorular["ayar"] + sorular["test"]:
        metin = " ".join(kucult(m["metin"]) for m in maddeler if m["kanun_no"] == kanun and m["madde"] in map(beklenen_ad, nolar))
        if not re.search(kucult(ifade), metin):
            print("CEVAP ANAHTARI ŞÜPHELİ:", soru, kanun, nolar)

    if "--yalniz-kelime" in sys.argv:
        arama = Arama(maddeler)
    else:
        arama = Arama(maddeler, vektor.yukle(maddeler), vektor.Vektorlestirici().soru)
    for ad, liste in sorular.items():
        yerler, sureler = [], []
        for soru, kanun, nolar, _ in liste:
            once = time.perf_counter()
            sonuc = arama.ara(soru, adet=10)
            sureler.append(time.perf_counter() - once)
            hedef = {(kanun, beklenen_ad(n)) for n in nolar}
            yer = next((i for i, m in enumerate(sonuc, 1) if (m["kanun_no"], m["madde"]) in hedef), None)
            yerler.append(yer)
            if "--ayrinti" in sys.argv and yer != 1:
                print(f"  [{yer}] {soru} -> beklenen {kanun}/{nolar}; ilk: {sonuc[0]['kanun_no']} {sonuc[0]['madde']}" if sonuc else f"  [yok] {soru}")
        oran = lambda n: sum(y is not None and y <= n for y in yerler)
        print(f"{ad}: {len(liste)} soru | ilk sırada {oran(1)} | ilk 3'te {oran(3)} | ilk 5'te {oran(5)} | ilk 10'da {oran(10)}"
              f" | ortanca {1000 * sorted(sureler)[len(sureler) // 2]:.0f} ms")


if __name__ == "__main__":
    main()
