# DataJourney

DataJourney, sentetik kullanıcı verisinin oluşturma, güncelleme ve özellikle silme işlemlerinden sonra sistemler arasında tutarlı kalıp kalmadığını sınayan bir kalite güvence platformudur. Eksik silmeyi, eski olayla verinin geri gelmesini, gecikmiş senkronizasyonu, eski sürümün güncel veriyi ezmesini ve geçici hatadan sonra toparlanma sorunlarını kanıtlarıyla göstermeyi hedefler.

## Bileşenler

- **API Connector** hedefe özgü HTTP çağrılarını ve gözlemleri ortak sözleşmeye dönüştürür.
- **Lifecycle Policy Engine** yaşam döngüsü kurallarını ve revizyonlarını tanımlar.
- **Fault & Sequence Engine** senaryoları ve izinli test hedeflerindeki kontrollü olay müdahalelerini yürütür.
- **LIFE-Oracle** silmenin yayılımı, yeniden ortaya çıkmama, sürüm sırası, yakınsama süresi ve toparlanma tutarlılığını gözlemler üzerinden değerlendirir.
- **Evidence, Replay ve Dashboard** koşu kanıtlarını ve zaman çizelgesini sunar, raporları dışa aktarır ve önceki koşunun reçetesiyle yeni bir koşu başlatır.

## Teknik kararlar

Django 5.2 LTS, Django REST Framework, Django ORM ve SQLite kullanılır. Arayüz Django Templates, HTML5, CSS3 ve gerektiğinde vanilla JavaScript ile sunulur. Doğrulama araçları pytest, pytest-django ve Django test araçlarıdır. HTTP erişimi Teknik V2’deki hedef adaptörleri ve ortak senkron httpx istemcisi üzerinden yapılır. Motor, platform içindeki bağımsız test edilebilir Python servis modüllerinden oluşur. Koşuları ayrı bir Django yönetim komutu yürütür.

Platform, referans test uygulaması ve farklı şemalı ikinci test API’si ayrı Django projeleri, portları ve veritabanlarıyla çalışır. Platform hedeflere HTTP üzerinden erişir. Referans hedef primary ve transactional outbox yazımını atomik yapar, cache ve search projeksiyonlarını ayrı SQLite veritabanlarında tutar. İkinci hedef yalnız desteklediği black-box senaryolarına katılır. Kontrollü hata ve reset işlemleri izinli yerel test hedeflerinde, koşuya ait sentetik kayıtlarla sınırlıdır.

FastAPI, Pydantic tabanlı mimari, React, TypeScript, Celery, Redis, Kafka ve Kubernetes kapsam dışıdır. G001 aşamasında proje belgeleri ve yerel çalışma düzeni hazırlanır.

## Geliştirme ortamı ve kalite kontrolleri

Python sürümü `.python-version` dosyasında 3.12.12 olarak sabitlenir. Bu yorumlayıcıyla proje kökünde bir sanal ortam oluştur. Windows PowerShell komutları:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\pytest.exe --version
.\.venv\Scripts\pytest.exe -q
.\.venv\Scripts\ruff.exe check .
```

POSIX sistemlerinde sanal ortam komutları `.venv/bin/` altındadır. Yerel ve CI doğrulamasında aynı bağımlılık dosyası, `pip check`, `pytest -q` ve `ruff check .` kullanılır.

Her Django iskeleti kendi ayar modülünü ve SQLite dosyasını kullanır. Yerel adresler platform için `127.0.0.1:8000`, referans SUT için `127.0.0.1:8001`, ikinci SUT için `127.0.0.1:8002`. Her servisin canlılık adresi `GET /health/`. Yerel Django ayarları süreç ortamındaki `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` ve projeye özgü anahtarı okur.

Kök pytest çağrısı G002 araç zinciri testlerini çalıştırır. Her uygulamanın suite’i kendi bellek içi SQLite ayarlarıyla ayrı süreçte çalışır:

```powershell
foreach ($project in 'platform', 'sut_reference', 'sut_secondary') {
    .\.venv\Scripts\python.exe "$project/manage.py" check
    if ($LASTEXITCODE -ne 0) { break }
    .\.venv\Scripts\pytest.exe -q -o "pythonpath=$project" --ds=config.settings.test "$project/tests"
    if ($LASTEXITCODE -ne 0) { break }
}
```

Model değişikliklerinde ilgili projede `makemigrations --check --dry-run` da çalıştırılır.

## Kaynaklar

Karar önceliği kullanıcı kararları, Teknik Mimari V2, Ürün Ana Kapsam V4, Nihai Kapsam V3.1 ve TASKS.md görev kuralları sırasındadır. Kapsam veya mimari değişikliği kullanıcı onayı gerektirir. Onaylı kararlar `docs/adr/` altında kaydedilir.

- [Django Teknik Mimari V2](docs/technical/DataJourney_Django_Teknik_Kapsam_Mimari_V2.pdf)
- [Proje Ana Kapsam V4](docs/product/DataJourney_Proje_Ana_Kapsam_Master_V4.pdf)
- [Nihai Kapsam V3.1](docs/product/DataJourney_Nihai_Kapsam_Raporu_V3_1.pdf)

## Ekip ve yerel çalışma

4–6 haftalık hedef için iş alanları üç kişiye dağıtılır. Platform rolü Django yönetimi, REST ve ekranları üstlenir. Motor rolü adaptörler, worker, oracle ve uçtan uca testleri üstlenir. SUT rolü referans ve ikinci test sistemlerini üstlenir. Ortak görevleri ekip inceler. Görev panosundaki roller kişi adı atanıncaya kadar öneridir.

1. Proje kökünde `git status` ve `git log -1 --oneline` ile yerel durumu kontrol et.
2. [TASKS.md](TASKS.md) resmî durum panosunu ve [PROGRESS.md](PROGRESS.md) güncel durumunu oku. Ardından görev kartını ve ilgili kaynak bölümlerini incele.
3. Bağımlılıkları `DONE` olan sıradaki P0 görevi koordinatörle al. P1 ve P2 için kullanıcı talebini bekle.
4. Gerekiyorsa `task/GNNN-kisa-ad` yerel branch’ini kullan. Yalnızca görev kapsamındaki değişiklikleri yerel commit ile kaydet.
5. Görev sonunda gerçek komut ve sonuçları PROGRESS.md’ye yeni kayıt olarak ekle. Yerel diff ve kanıtları incelemeye sun. İnceleme onayından sonra ekip görev branch’ini yerelde `main` ile birleştirir ve koordinatör görevi `DONE` yapar.

Tüm sürüm kontrolü proje klasöründeki yerel Git deposunda yürütülür.
