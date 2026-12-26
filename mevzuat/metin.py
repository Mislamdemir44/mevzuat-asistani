"""Türkçe metni aramaya hazırlar."""
import re

# Sık geçen ve anlam taşımayan kelimeler
DURAK = set("""ve veya ya da ile bir bu şu o için de da ki mi mı mu mü ne nedir nasıl kaç hangi kim kime en çok daha gibi göre
kadar olan olarak olur olursa eder ise var yok her ben benim beni bana biz sen onu ona onun şey çünkü ama fakat ancak
gerekir gerek lazım miyim mıyım muyum müyüm misin mısın edebilir edebilirim olabilir yapabilir yapmalıyım etmeliyim
zaman hâlde halde dair ilişkin""".split())

# Halk dilinde sorulan kelimenin kanundaki karşılığı. İki taraf da köke indirgenerek aranır.
ESANLAM = {
    "depozito": "güvence bedeli kira kiracı", "zam": "artış kira bedeli belirlenmesi", "ev sahibi": "kiraya veren",
    "patron": "işveren", "kovulmak": "fesih işveren", "kovuldum": "fesih işveren", "işten çıkarma": "fesih",
    "işten çıkarıldım": "fesih işveren", "işten atıldım": "fesih işveren", "maaş": "ücret", "fazla mesai": "fazla çalışma",
    "mesai": "çalışma süresi", "doğum izni": "analık doğum çalıştırılmama", "babalık izni": "eşinin doğum yapması izin",
    "boşanmak": "boşanma", "nafaka": "yoksulluk nafakası", "miras": "mirasçı saklı pay", "vasiyet": "vasiyetname",
    "iade": "cayma ayıplı", "bozuk": "ayıplı mal", "internetten": "mesafeli sözleşme", "online": "mesafeli sözleşme",
    "kredi kartı": "tüketici kredisi", "aidat": "ortak gider avans kat malik", "apartman": "anagayrimenkul kat malik",
    "site yöneticisi": "yönetici kat malik", "alkollü": "alkol promil", "ehliyet": "sürücü belgesi", "trafik cezası": "idari para cezası",
    "kvkk": "kişisel veri", "hırsızlık": "hırsızlık", "küfür": "hakaret", "dolandırıcılık": "dolandırıcılık hile",
    "icra": "haciz takip", "borç": "borç zamanaşımı", "kapıcı": "kapıcı kaloriferci bahçıvan", "çocuk işçi": "çocuk çalıştırma yaş",
    "tatil": "tatil dinlenme", "mola": "ara dinlenmesi",
}
_KELIME = re.compile(r"[a-zçğıöşü]+|\d+")


def kucult(metin: str) -> str:
    metin = metin.replace("İ", "i").replace("I", "ı").lower()
    return metin.replace("â", "a").replace("î", "i").replace("û", "u").replace("’", "'")


def kok(kelime: str) -> str:
    """Kelimenin ilk 5 harfini kök sayar. Türkçe sondan eklemeli olduğu için basit ama etkili bir yöntemdir."""
    return kelime[:5]


def parcala(metin: str) -> list[str]:
    metin = re.sub(r"'[a-zçğıöşü]+", "", kucult(metin))
    return [kok(k) for k in _KELIME.findall(metin) if k not in DURAK and (len(k) > 1 or k.isdigit())]


def soruyu_parcala(soru: str) -> tuple[list[str], list[str]]:
    """Sorunun kendi kökleri ile eş anlamlılardan gelen ek kökleri ayrı döndürür."""
    asil = parcala(soru)
    duz = " " + " ".join(_KELIME.findall(kucult(soru))) + " "
    ek = []
    for halk, resmi in ESANLAM.items():
        # Çekimli hâli de yakala: "depozitoyu", "maaşımı"
        if f" {halk}" in duz:
            ek += parcala(resmi)
    return asil, [k for k in dict.fromkeys(ek) if k not in asil]
