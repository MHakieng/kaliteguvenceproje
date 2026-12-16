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

## Yerel kurulum ve servisler

Proje kökünde, `.python-version` dosyasındaki Python 3.12.12 ile çalıştırın. `setup` mevcut `.venv` ortamını kullanır veya ilk kurulumda oluşturur. Sabit paketleri kurar ve üç projenin Django kontrollerini ve migration’larını çalıştırır.

```powershell
python scripts/local.py setup
.\.venv\Scripts\python.exe scripts/local.py start
```

`start` üç servisi aynı terminalde çalıştırır ve hazır olduklarında health durumlarını gösterir. Durdurmak için o terminalde **Ctrl+C** kullanın. İkinci bir PowerShell terminalinde üç servisi birlikte doğrulayın:

```powershell
.\.venv\Scripts\python.exe scripts/local.py smoke
```

| Servis | Varsayılan health adresi | Yerel SQLite dosyası |
| --- | --- | --- |
| Platform | http://127.0.0.1:8000/health/ | `platform/platform.sqlite3` |
| Referans SUT | http://127.0.0.1:8001/health/ | `sut_reference/primary.sqlite3`, `sut_reference/cache.sqlite3`, `sut_reference/search.sqlite3` |
| İkinci SUT | http://127.0.0.1:8002/health/ | `sut_secondary/secondary.sqlite3` |

`setup`, eksik `.env` dosyasını `.env.example` üzerinden oluşturur. Değerleri tırnaksız `ANAHTAR=DEĞER` biçiminde yazın. Süreç ortamındaki değişkenler dosyadakilere göre önceliklidir. Port çakışmasında portu kullanan uygulamayı kendiniz kapatın veya `.env` içinde ilgili portu değiştirip tekrar başlatın. Yeni migration’lar geldiğinde `setup` komutunu yeniden çalıştırın.

POSIX sistemlerinde `.venv/bin/python` kullanılır. Servisler yerel geliştirme için loopback adresine bağlanır.

Worker'ı üç servisle birlikte başlatmak için `start --worker` kullanın. Yalnız worker veya tek kuyruk kontrolü için Django komutunu doğrudan çalıştırabilirsiniz.

```powershell
.\.venv\Scripts\python.exe scripts/local.py start --worker
.\.venv\Scripts\python.exe platform/manage.py run_test_worker --once
```

Worker, RESET, CRUD, desteklenen fault adımları ve süreli gözlemleri çalıştırır. Koşu tamamlandığında, hata verdiğinde veya iptal edildiğinde worker koşuya ait kayıtları temizler. Doğrulanamayan temizlik aynı hedefte yeni koşuları engeller. Ayrıntılar ve devralma komutları [HANDOVER.md](HANDOVER.md) dosyasındadır.

## Kalite kontrolleri

Kök pytest çağrısı G002 araç zincirini doğrular. Üç Django projesinin pytest grupları ayrı süreçlerde ve bellek içi SQLite ile çalışır.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m pytest -q
foreach ($project in 'platform', 'sut_reference', 'sut_secondary') {
    & $python -m pytest -q -o "pythonpath=$project" --ds=config.settings.test "$project"
    if ($LASTEXITCODE -ne 0) { break }
}
.\.venv\Scripts\ruff.exe check .
```

Model değişikliklerinde ilgili projede `makemigrations --check --dry-run` da çalıştırılır.

### P0 doğrulama kapısı

Üç proje, P0 HTTP/worker kabul akışları, güvenlik/CSRF testleri, migration drift ve Ruff tek kapıda çalıştırılır:

```bash
bash scripts/verify_p0.sh
```

P0 senaryo matrisi ve gerçek test eşleşmeleri [docs/experiments/p0_matrix.md](docs/experiments/p0_matrix.md) dosyasındadır. Bu komut sonrasında G053 ölçümü için gerçek terminal run UUID'leri varsa `docs/experiments/protocol.md` içindeki komut kullanılabilir.

## Demo ve API sözleşmesi

[P0 demo/clean-clone akışı](docs/demo.md), [API sözleşmesi](docs/contracts/api.md), [mimari karar kaydı](docs/adr/0001-p0-architecture-boundaries.md), [deney protokolü](docs/experiments/protocol.md) ve [teslim kontrol listesi](docs/release_checklist.md) ekip devri için güncel kaynaklardır.

### Referans SUT kabul kontrolü

T08 sağlıklı/kusurlu karşılaştırması ve recovery API smoke testi:

```powershell
.\.venv\Scripts\python.exe -m pytest -q -o pythonpath=sut_reference --ds=config.settings.test sut_reference/apps/testcontrol/tests -k 'controlled_resurrection or temporary_failure or recovery_control'
```

Orkestrasyon testleri için her koşuya ayrı UUID verin. Referans SUT yerel test modundaysa test-control isteklerine `X-Test-Token` ekleyin.

1. `POST /test-control/v1/reset/` ile `{"run_id":"<uuid>"}` gönderin. Profil isteklerinde aynı UUID'yi `X-Run-ID` olarak kullanın.
2. Teslim kimliklerini `GET /test-control/v1/events/?run_id=<uuid>` ile bulun. `GET /test-control/v1/state/<entity_id>/` üzerinden her bileşenin durum ve sürümünü gözleyin.
3. Seçili teslim için `POST /test-control/v1/faults/` uç noktasına `run_id`, `delivery_id` ve `action: TEMPORARY_FAILURE` gönderin. Dispatch çağrısı teslimi `FAILED` yapar.
4. Aynı teslimi `action: RESTORE` ile yeniden beklemeye alın. ACK içindeki `acknowledged_at` sonrasındaki toparlanmayı ölçmek için aynı teslimi yeniden dispatch edin ve state ile event trace'i kontrol edin.

## Kaynaklar

Karar önceliği kullanıcı kararları, Teknik Mimari V2, Ürün Ana Kapsam V4, Nihai Kapsam V3.1 ve TASKS.md görev kuralları sırasındadır. Kapsam veya mimari değişikliği kullanıcı onayı gerektirir. Onaylı kararlar `docs/adr/` altında kaydedilir.

- [Django Teknik Mimari V2](docs/technical/DataJourney_Django_Teknik_Kapsam_Mimari_V2.pdf)
- [Proje Ana Kapsam V4](docs/product/DataJourney_Proje_Ana_Kapsam_Master_V4.pdf)
- [Nihai Kapsam V3.1](docs/product/DataJourney_Nihai_Kapsam_Raporu_V3_1.pdf)

## Ekip çalışması

4–6 haftalık hedef için iş alanları üç kişiye dağıtılır. Platform rolü Django yönetimi, REST ve ekranları üstlenir. Motor rolü adaptörler, worker, oracle ve uçtan uca testleri üstlenir. SUT rolü referans ve ikinci test sistemlerini üstlenir. Ortak görevleri ekip inceler. Görev panosundaki roller kişi adı atanıncaya kadar öneridir.

1. Proje kökünde `git status` ve `git log -1 --oneline` ile yerel durumu kontrol et.
2. [TASKS.md](TASKS.md) resmî durum panosunu ve [PROGRESS.md](PROGRESS.md) güncel durumunu oku. Ardından görev kartını ve ilgili kaynak bölümlerini incele.
3. Bağımlılıkları `DONE` olan sıradaki P0 görevi koordinatörle al. P1 ve P2 için kullanıcı talebini bekle.
4. Gerekiyorsa `task/GNNN-kisa-ad` yerel branch’ini kullan. Yalnızca görev kapsamındaki değişiklikleri yerel commit ile kaydet.
5. Görev sonunda gerçek komut ve sonuçları PROGRESS.md’ye yeni kayıt olarak ekle. Yerel diff ve kanıtları incelemeye sun. İnceleme onayından sonra ekip görev branch’ini yerelde `main` ile birleştirir ve koordinatör görevi `DONE` yapar.

Ekip GitHub üzerindeki paylaşılan `main` dalını esas alır. Yerel görev commit’leriyle birlikte TASKS.md ve PROGRESS.md kayıtlarını da paylaşın. macOS kurulum ve test komutları [HANDOVER.md](HANDOVER.md) dosyasındadır.
