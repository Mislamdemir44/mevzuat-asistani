# Mevzuat Asistanı

Günlük dille sorulan sorulara ilgili kanun maddesini bulan, bilgisayarınızda çalışan bir arama aracı.
"Ev sahibi kaç aylık depozito isteyebilir?" yazarsınız, Türk Borçlar Kanunu madde 342 gelir.

![Ekran görüntüsü](docs/ekran.png)

## Özellikler

- Yürürlükteki 888 kanunun 28.725 maddesinde arama
- Halk dilini kanun diline bağlama: depozito → güvence, maaş → ücret, patron → işveren
- Kelime araması ile anlam aramasını birleştirme; bir arama yaklaşık 16 ms sürer (2 çekirdekli işlemcide, model yüklendikten sonra)
- "4857 madde 17" gibi doğrudan başvurular
- Bilgisayarda [Ollama](https://ollama.com) açıksa kaynak gösteren kısa cevap; kaynak göstermeyen cevap ekrana gelmez
- Sorularınız bilgisayarınızdan dışarı çıkmaz

## Kurulum

Python 3.10 veya üstü gerekir.

```bash
python -m venv venv
venv\Scripts\activate            # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python calistir.py
```

Adres: http://localhost:8010. İlk açılışta yaklaşık 180 MB kanun verisi ve 470 MB dil modeli indirilir.
Kısa cevap için Ollama'da bir sohbet modeli kurulu olmalıdır; belirli bir modeli seçmek için `OLLAMA_MODEL` değişkenini tanımlayın.

## Asıl zorluk: güncel metin ve doğru madde numarası

Açık kaynaklardan birinde metin güncel ama madde numaraları yok, diğerinde numaralar var ama metin 2024'ten kalma.
[`mevzuat/veri.py`](mevzuat/veri.py) güncel metnin her paragrafını eski metindeki yerine bakarak maddesine bağlar.
Değişen paragraflar komşu maddelere ve benzerliğe göre yerleştirilir. Emin olunamayan yerde numara uydurulmaz,
"belirlenemedi" yazılır.

- Paragrafların **%97'si** bir maddeye bağlandı.
- Numaralar bağımsız bir veri setiyle karşılaştırıldı: **2.918 maddenin 2.891'i (%99,1)** aynı numarada (`python -m olcum.madde_no_kontrol`).

## Arama ne kadar doğru?

60 günlük soru elle yazıldı ([`olcum/sorular.json`](olcum/sorular.json)). Ağırlıklar ilk 30 soruyla seçildi, sonuç diğer 30 soruda ölçüldü.

| Test soruları (30) | Doğru madde ilk sırada | İlk 3'te | İlk 5'te | İlk 10'da |
|---|---|---|---|---|
| Yalnızca kelime araması | 10 | 15 | 19 | 22 |
| Kelime + anlam (varsayılan) | 12 | 20 | 21 | 25 |

Yani her on sorudan yaklaşık üçünde doğru madde ekrandaki ilk beş sonuçta çıkmıyor. Soru sayısı az olduğu için bu
oranlar yaklaşıktır. Tekrarlamak için: `python -m olcum.olc --ayrinti`

## Testler

```bash
pip install pytest httpx
pytest
```

## Sınırlar

- **Hukuki danışmanlık değildir.** Maddeyi mutlaka sayfadaki bağlantıdan resmî metniyle karşılaştırın.
- Metinler Kasım 2026 tarihli derlemedendir; sonraki değişiklikler yoktur.
- Yalnızca kanunları kapsar. Anayasa, yönetmelik ve mahkeme kararları yoktur.
- Kısa cevapların doğruluğu ölçülmedi; kullanılan modele bağlıdır.

## Kaynaklar

Resmî mevzuat metinleri 5846 sayılı Kanun'un 31. maddesi uyarınca serbestçe kullanılabilir. Veriler bu depoda dağıtılmaz, ilk açılışta indirilir.

- Güncel metin: [mvdelibas/tr-mevzuat-kulliyat](https://huggingface.co/datasets/mvdelibas/tr-mevzuat-kulliyat)
- Madde numaraları: [muhammetakkurt/mevzuat-gov-dataset](https://huggingface.co/datasets/muhammetakkurt/mevzuat-gov-dataset)
- Numara kontrolü: [mvdelibas/tr-mevzuat-sc](https://huggingface.co/datasets/mvdelibas/tr-mevzuat-sc)
- Dil modeli: [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small)

Kod [MIT lisansı](LICENSE) ile sunulur. Muhammet İslam Demir · [GitHub](https://github.com/Mislamdemir44)
