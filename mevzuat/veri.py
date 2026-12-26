"""Kanun metinlerini indirir, güncel metni madde numaralarıyla birleştirir ve SQLite'a yazar.

İki açık kaynak birleştirilir:
  * Güncel metin: mvdelibas/tr-mevzuat-kulliyat. Metin yenidir ama madde numaraları yoktur.
  * Numaralı metin: muhammetakkurt/mevzuat-gov-dataset. Madde numaraları vardır ama metin eskidir.
Güncel metnin her paragrafı, eski metindeki yerine bakılarak maddesine bağlanır.
"""
import json
import re
import sqlite3
import urllib.request
from bisect import bisect_right
from difflib import SequenceMatcher
from pathlib import Path

from .metin import kucult, parcala

KLASOR = Path(__file__).resolve().parents[1] / "veri"
VERITABANI = KLASOR / "mevzuat.db"
# Sürümler sabittir; hazır vektörler (vektorler.npz) bu sürümlerle üretildi.
HF = "https://huggingface.co/datasets/"
GUNCEL = [f"{HF}mvdelibas/tr-mevzuat-kulliyat/resolve/b8832a8e2dbe59c37461d47839e878c9aaced3be/data/train-0000{i}.parquet" for i in range(3)]
NUMARALI = f"{HF}muhammetakkurt/mevzuat-gov-dataset/resolve/3bf298d984aefe7154d89094ecb4c045de6f96e9/mevzuat_parsed.json"


def indir(adres: str, hedef: Path) -> Path:
    if hedef.exists():
        return hedef
    hedef.parent.mkdir(parents=True, exist_ok=True)
    print(f"İndiriliyor: {hedef.name}")
    gecici = hedef.with_suffix(".indiriliyor")
    with urllib.request.urlopen(adres, timeout=60) as kaynak, open(gecici, "wb") as dosya:
        while parca := kaynak.read(1 << 20):
            dosya.write(parca)
    gecici.replace(hedef)
    return hedef


def sade(metin: str) -> str:
    return re.sub(r"[\W_]+", "", kucult(metin))


def madde_adi(ham: str) -> str:
    """'GEÇİCİ MADDE 3' -> 'Geçici Madde 3', 'Madde 5/A' -> 'Madde 5/A'"""
    ham = " ".join((ham or "").split()).strip(" -–.")
    parcalar = [p if any(c.isdigit() for c in p) else p[:1].replace("i", "İ").upper() + kucult(p[1:]) for p in ham.split()]
    return " ".join(parcalar)


def maddeleri_adlandir(ham: list[dict]) -> list[tuple[str | None, str]]:
    """Kaynaktaki madde adlarını düzeltir.

    Kaynak, "Ek Madde 1" başlığının "Ek" kısmını önceki maddenin sonunda, "Madde 5/A"nın "/A" kısmını ise
    metnin başında bırakmıştır. Açıklanamayan bir numara için yanlış atıf yerine None verilir.
    """
    sonuc: list[tuple[str | None, str]] = []
    onceki_metin, onceki_no = "", 0
    for madde in ham:
        metin = madde.get("text") or ""
        ad = madde_adi(madde["madde_numarasi"])
        if ad.startswith("Madde"):
            harf = re.match(r"\s*/\s*([A-ZÇĞİÖŞÜ])\b", metin)
            if harf:
                ad += "/" + harf[1]
            on_ek = re.search(r"\b(ek|geçici|mükerrer)\W*$", kucult(onceki_metin[-40:]))
            sayi = re.search(r"\d+", ad)
            no = int(sayi[0]) if sayi else 0
            if on_ek:
                ad = f"{on_ek[1].capitalize()} {ad}"
            elif no < onceki_no:
                ad = None
            else:
                onceki_no = no
        sonuc.append((ad, metin))
        onceki_metin = metin
    return sonuc


def paragraflari_bagla(paragraflar: list[str], maddeler: list[tuple[str | None, str]]) -> list[int | None]:
    """Her güncel paragraf için maddenin sırasını bulur; bulunamazsa None verir."""
    birlesik, baslar = "", []
    for _, metin in maddeler:
        baslar.append(len(birlesik))
        birlesik += sade(metin) + "|"

    yerler: list[int | None] = []
    son = 0
    for paragraf in paragraflar:
        anahtar = sade(paragraf)[:120]
        # Aynı cümle birden çok maddede geçebilir; önce kaldığımız yerden sonrasına bakılır.
        konum = -1 if len(anahtar) < 8 else birlesik.find(anahtar, son)
        if konum < 0 or konum - son > 60_000:
            ilk = birlesik.find(anahtar) if len(anahtar) >= 40 else -1
            konum = ilk if ilk >= 0 and birlesik.find(anahtar, ilk + 1) < 0 else -1
        if konum >= 0:
            yerler.append(bisect_right(baslar, konum) - 1)
            son = konum
        else:
            yerler.append(None)

    dolu = {y for y in yerler if y is not None}

    # Sonradan değişen paragraflar: iki yandaki maddeler aynıysa oraya, değilse metni en çok benzeyene ait.
    for i, yer in enumerate(yerler):
        if yer is not None:
            continue
        once = next((y for y in reversed(yerler[:i]) if y is not None), None)
        sonra = next((y for y in yerler[i + 1:] if y is not None), None)
        if once is None or sonra is None or not 0 <= sonra - once <= 4:
            continue
        if once == sonra:
            yerler[i] = once
            continue
        yeni = parcala(paragraflar[i])
        puanlar = [(SequenceMatcher(None, yeni, parcala(maddeler[m][1]), autojunk=False).ratio() if len(yeni) > 3 else 0, -m)
                   for m in range(once, sonra + 1)]
        puan, eksi_sira = max(puanlar)
        # Madde baştan yazılmışsa benzerlik düşüktür; aralarında tek boş madde varsa yeri bellidir.
        bos = [m for m in range(once + 1, sonra) if m not in dolu and maddeler[m][0]]
        if puan >= 0.3:
            yerler[i] = -eksi_sira
        elif len(bos) == 1:
            yerler[i] = bos[0]
    return yerler


def guncel_kanunlar(dosyalar: list[Path]) -> dict[str, dict]:
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    kanunlar: dict[str, dict] = {}
    for dosya in dosyalar:
        tablo = pq.read_table(dosya, columns=["metin", "baslik", "belge_id", "paragraf_no", "url", "mevzuat_tur"])
        # 1.x: yürürlükteki kanunlar. 5.x mülga hükümlerdir, alınmaz.
        maske = pc.and_(pc.equal(tablo["mevzuat_tur"], "kanun"), pc.starts_with(tablo["belge_id"], "mevzuat:1."))
        for satir in tablo.filter(maske).to_pylist():
            no = satir["belge_id"].rsplit(".", 1)[-1]
            kanun = kanunlar.setdefault(no, {"ad": satir["baslik"], "url": satir["url"], "paragraflar": []})
            kanun["paragraflar"].append((satir["paragraf_no"], satir["metin"]))
    for kanun in kanunlar.values():
        kanun["paragraflar"] = [metin for _, metin in sorted(kanun["paragraflar"])]
    return kanunlar


def olustur(yol: Path = VERITABANI) -> Path:
    dosyalar = [indir(adres, KLASOR / "ham" / adres.rsplit("/", 1)[-1]) for adres in GUNCEL]
    numarali_dosya = indir(NUMARALI, KLASOR / "ham" / "numarali.json")
    print("Veritabanı hazırlanıyor (yaklaşık bir dakika)...")

    numarali: dict[str, list[tuple[str | None, str]]] = {}
    for kanun in json.loads(numarali_dosya.read_text(encoding="utf-8")):
        no = re.sub(r"\D", "", str(kanun.get("kanun_numarasi") or ""))
        numarali.setdefault(no, []).extend(maddeleri_adlandir(kanun["maddeler"]))

    kayitlar, toplam, bagli = [], 0, 0
    for no, kanun in guncel_kanunlar(dosyalar).items():
        maddeler = numarali.get(no, [])
        yerler = paragraflari_bagla(kanun["paragraflar"], maddeler) if maddeler else [None] * len(kanun["paragraflar"])
        toplam += len(yerler)
        bagli += sum(y is not None for y in yerler)
        gruplar: dict = {}
        for sira, (paragraf, yer) in enumerate(zip(kanun["paragraflar"], yerler)):
            # Maddesi bulunamayan paragraf kaybolmaz, numarasız olarak aranabilir kalır.
            gruplar.setdefault(yer if yer is not None else f"yok-{sira}", []).append(paragraf)
        for yer, paragraflar in gruplar.items():
            madde = maddeler[yer][0] if isinstance(yer, int) else None
            kayitlar.append((no, " ".join(kanun["ad"].split()), madde, "\n".join(paragraflar), kanun["url"]))

    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".yeni")
    gecici.unlink(missing_ok=True)
    vt = sqlite3.connect(gecici)
    with vt:
        vt.execute("CREATE TABLE madde (id INTEGER PRIMARY KEY, kanun_no TEXT, kanun_adi TEXT, madde TEXT, metin TEXT, url TEXT)")
        vt.executemany("INSERT INTO madde (kanun_no, kanun_adi, madde, metin, url) VALUES (?, ?, ?, ?, ?)", kayitlar)
    vt.close()
    gecici.replace(yol)
    print(f"{len(kayitlar)} madde hazır. Paragrafların %{100 * bagli / toplam:.1f}'i madde numarasına bağlandı.")
    return yol


def maddeleri_oku(yol: Path = VERITABANI) -> list[dict]:
    vt = sqlite3.connect(yol)
    vt.row_factory = sqlite3.Row
    satirlar = [dict(s) for s in vt.execute("SELECT * FROM madde ORDER BY id")]
    vt.close()
    return satirlar


if __name__ == "__main__":
    olustur()
