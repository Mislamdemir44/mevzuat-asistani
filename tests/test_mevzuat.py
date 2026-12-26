import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mevzuat import sunucu, yanit  # noqa: E402
from mevzuat.arama import Arama  # noqa: E402
from mevzuat.metin import parcala, soruyu_parcala  # noqa: E402
from mevzuat.veri import maddeleri_adlandir, paragraflari_bagla  # noqa: E402


def madde(no, ad, m, metin):
    return {"id": 0, "kanun_no": no, "kanun_adi": ad, "madde": m, "metin": metin, "url": f"https://www.mevzuat.gov.tr/?no={no}"}


MADDELER = [
    madde("6098", "TÜRK BORÇLAR KANUNU", "Madde 342", "Konut kiralarında kiracıya güvence verme borcu getirilmişse bu güvence üç aylık kira bedelini aşamaz."),
    madde("6098", "TÜRK BORÇLAR KANUNU", "Madde 146", "Kanunda aksine bir hüküm bulunmadıkça, her alacak on yıllık zamanaşımına tabidir."),
    madde("4857", "İŞ KANUNU", "Madde 53", "En az bir yıl çalışmış olan işçilere yıllık ücretli izin verilir."),
    madde("4857", "İŞ KANUNU", "Ek Madde 2", "İşçiye eşinin doğum yapması hâlinde beş gün ücretli izin verilir."),
    madde("9999", "BAZI KANUNLARDA DEĞİŞİKLİK YAPILMASINA DAİR KANUN", "Madde 1", "Yıllık ücretli izin verilir, yıllık ücretli izin süresi değiştirilmiştir."),
]


def test_turkce_harfler_ve_kesme_isareti():
    assert parcala("İŞÇİNİN IRMAĞI") == ["işçin", "ırmağ"]
    assert parcala("Kanun'un") == parcala("KANUN")


def test_halk_dilindeki_kelime_kanundaki_karsiligina_cevrilir():
    asil, ek = soruyu_parcala("Depozitoyu geri alabilir miyim?")
    assert "güven" in ek and "güven" not in asil


@pytest.mark.parametrize("soru, beklenen", [
    ("Ev sahibi kaç aylık depozito ister?", ("6098", "Madde 342")),
    ("Yıllık izin hakkım ne kadar?", ("4857", "Madde 53")),
    ("4857 sayılı kanun ek madde 2", ("4857", "Ek Madde 2")),
    ("6098 m. 146", ("6098", "Madde 146")),
])
def test_arama(soru, beklenen):
    ilk = Arama(MADDELER).ara(soru)[0]
    assert (ilk["kanun_no"], ilk["madde"]) == beklenen


def test_ilgisiz_soru_bos_doner():
    assert Arama(MADDELER).ara("xyzxyz") == []


def test_anlam_benzerligi_ortak_kelime_olmadan_bulur():
    vektorler = np.eye(5, dtype="float32")
    assert Arama(MADDELER, vektorler, lambda soru: vektorler[1]).ara("xyzxyz")[0]["madde"] == "Madde 146"


def test_ek_ve_gecici_maddeler_dogru_adlandirilir():
    ham = [
        {"madde_numarasi": "Madde 1", "text": "Amaç."}, {"madde_numarasi": "Madde 5", "text": "/A - (1) Metin."},
        {"madde_numarasi": "MADDE 6", "text": "Son madde metni. Ek"}, {"madde_numarasi": "Madde 1", "text": "Ek metin."},
        {"madde_numarasi": "GEÇİCİ MADDE 1", "text": "Geçiş."}, {"madde_numarasi": "Madde 2", "text": "Tablo kalıntısı"},
    ]
    assert [ad for ad, _ in maddeleri_adlandir(ham)] == ["Madde 1", "Madde 5/A", "Madde 6", "Ek Madde 1", "Geçici Madde 1", None]


def test_degisen_paragraf_komsularina_bakilarak_baglanir():
    maddeler = [("Madde 1", "Bu Kanunun amacı çalışma koşullarını düzenlemektir."),
                ("Madde 2", "Doğumdan sonra sekiz hafta süreyle kadın işçi çalıştırılamaz."),
                ("Madde 3", "Tamamen eski ve artık kullanılmayan bir hüküm burada dururdu."),
                ("Madde 4", "Bu Kanun yayımı tarihinde yürürlüğe girer.")]
    guncel = ["Bu Kanunun amacı çalışma koşullarını düzenlemektir.",
              "Doğumdan sonra on altı hafta süreyle kadın işçi çalıştırılamaz.",
              "Emniyet kemeri takılması zorunludur, aykırı davranana ceza verilir.",
              "Bu Kanun yayımı tarihinde yürürlüğe girer."]
    assert paragraflari_bagla(guncel, maddeler) == [0, 1, 2, 3]


@pytest.mark.parametrize("cevap, gecerli", [
    ("En fazla üç aylık kira bedelidir [1].", True),
    ("Kaynak göstermeyen cevap.", False),
    ("Olmayan kaynağa atıf [7].", False),
    ("Bulunan maddelerde bu sorunun cevabı yok.", True),
])
def test_kaynaksiz_cevap_gosterilmez(cevap, gecerli):
    assert (yanit.denetle(cevap, 5) is not None) == gecerli


@pytest.fixture
def istemci(monkeypatch):
    monkeypatch.setattr(yanit, "model_adi", lambda: None)
    with TestClient(sunucu.uygulama_kur(lambda: Arama(MADDELER)), base_url="http://localhost") as c:
        yield c


def test_api(istemci):
    assert istemci.get("/durum").json() == {"madde": 5, "kanun": 3, "anlam_aramasi": False, "model": None}
    assert istemci.post("/ara", json={"soru": "zamanaşımı süresi"}).json()[0]["madde"] == "Madde 146"
    assert istemci.post("/cevapla", json={"soru": "zamanaşımı"}).json() == {"cevap": None}
    assert istemci.post("/ara", json={"soru": ""}).status_code == 422
    assert "Mevzuat Asistanı" in istemci.get("/").text


def test_baska_adresten_gelen_istek_reddedilir(istemci):
    assert istemci.get("/durum", headers={"host": "kotu.example"}).status_code == 400


def test_ollama_cevabi_denetlenerek_verilir(monkeypatch):
    monkeypatch.setattr(yanit, "model_adi", lambda: "deneme")
    monkeypatch.setattr(yanit, "_istek", lambda *a, **k: {"message": {"content": "<think>x</think>Üç ay [1]."}})
    assert yanit.yaz("depozito", MADDELER[:1]) == "Üç ay [1]."
