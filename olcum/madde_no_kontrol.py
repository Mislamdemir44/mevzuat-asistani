"""Madde numaralarını bağımsız bir kaynakla (mvdelibas/tr-mevzuat-sc, CC0) karşılaştırır."""
import json
import re

from mevzuat.metin import kucult
from mevzuat.veri import HF, KLASOR, indir, maddeleri_oku, sade

ADRES = f"{HF}mvdelibas/tr-mevzuat-sc/resolve/main/data/test.jsonl"


def ad(no: str) -> str:
    duz = kucult(no).replace("gecici", "geçici").replace("mukerrer", "mükerrer").replace("-", " ")
    on_ek = re.match(r"(ek|geçici|mükerrer)\s+", duz)
    return f"{on_ek[1]} madde {duz[on_ek.end():]}" if on_ek else f"madde {duz}"


def main() -> None:
    bizim: dict = {}
    for m in maddeleri_oku():
        if m["madde"]:
            anahtar = m["kanun_no"], kucult(m["madde"])
            bizim[anahtar] = bizim.get(anahtar, "") + sade(m["metin"])
    diger = {}
    with open(indir(ADRES, KLASOR / "ham" / "kontrol.jsonl"), encoding="utf-8") as dosya:
        for satir in map(json.loads, dosya):
            if satir["tur"] == "kanun":
                diger[satir["mevzuat_no"], ad(satir["madde_no"])] = satir["baglam"]

    dogru, yanlis, yok = 0, [], []
    for anahtar, metin in diger.items():
        parcalar = [sade(p)[:80] for p in metin.split("\n") if len(sade(p)) > 30]
        if anahtar not in bizim:
            yok.append(anahtar)
        elif parcalar:
            if sum(p in bizim[anahtar] for p in parcalar) * 2 >= len(parcalar):
                dogru += 1
            else:
                yanlis.append(anahtar)
    print(f"Karşılaştırılan {dogru + len(yanlis)} maddeden {dogru} tanesi aynı numarada (%{100 * dogru / (dogru + len(yanlis)):.1f}).")
    print(f"Bizde numarası bulunamayan: {len(yok)}. Farklı çıkan örnekler: {yanlis[:12]}. Bulunamayan örnekler: {yok[:12]}")


if __name__ == "__main__":
    main()
