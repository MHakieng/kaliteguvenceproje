# DataJourney Geliştirme Günlüğü

## Güncel Durum

- Son onaylanan görev: G034 — Polling ve deadline.
- Devam eden: Yok.
- İnceleme bekleyen: G035 — Cleanup, cancel, retry ve ekip devri.
- Engel: Yok.
- Sıradaki uygun görev: G035 onayından sonra G036, yeni ekip üyesi.

Ekip devri: G035 dahil ilk 35 görev mevcut geliştiriciye aittir. G036 ve sonrasını diğer ekip üyesi devralacaktır.

Her görev sonunda yeni bir kayıt eklenir. Resmî durum geçişleri TASKS.md panosunda tutulur.

## G001 — Repo, kaynak belgeler ve ekip çalışma kuralları

- Tarih: 2026-12-10. Ekip rolü: Ortak. Hazırlayan: Codex. Ekip içi kişi ataması yapılmadı.
- Yerel branch: `main`. Bu kaydı içeren ilk yerel commit’in SHA’sı, commit oluşturulduğunda `git log -1 --format=%H -- PROGRESS.md` ile görülebilir.
- Değişiklikler: Proje klasörü, üst dizindeki deponun altında bulunuyordu. Proje kökünde bağımsız yerel depo açıldı. Teknik V2 PDF’si `docs/technical/`, ürün V4 ve nihai V3.1 PDF’leri `docs/product/` altına taşındı. `docs/adr/.gitkeep`, `README.md`, `.gitignore`, `.env.example` ve bu günlük oluşturuldu. `TASKS.md` yerel görev teslimine uyarlandı ve G001 incelemeye alındı.
- Kararlar: Kullanıcı kararları ve Django Teknik V2 esas alındı. Django 5.2 LTS, DRF, Django Templates, Django ORM, SQLite ve üç ayrı Django projesi kararı belgelendi. HTTP adaptörleri ve ayrı worker ile saf Python oracle sınırları korundu. Örnek ayarlarda sırlar boş, debug ve test modu kapalı.
- Kontroller: `pdftotext -layout -enc UTF-8` ile Teknik V2 27, ürün V4 29, nihai V3.1 17 sayfa metin verdi. Boş sayfa metni ve Unicode değiştirme karakteri saptanmadı. `Get-FileHash` ile taşınan üç PDF’nin SHA-256 değerleri eşleşti. PowerShell karşılaştırması 61 kartı, 55 P0 / 4 P1 / 2 P2 dağılımını ve G002–G061 panosu ile kartlarının satır sonu biçimi dışında eşitliğini doğruladı.
- Git ve dosya kontrolleri: `git rev-parse --show-toplevel` proje kökünü, `git branch --show-current` main dalını gösterdi. `git remote -v` boş çıktı verdi. `git check-ignore` örnek ortam dosyası, SQLite, token, log, cache ve yerel kanıt yollarında beklendiği gibi çalıştı. Paylaşılabilir `.env.example` izlenebilir durumda. `rg --files --hidden -g manage.py -g '!**/.git/**'` eşleşme bulmadı.
- Uygulama testleri ve migration: NOT_RUN. Bu görevde Django uygulaması ve migration bulunmuyor.
- İnceleme ve devir: Kaynak bağlantılarını, yerel Git akışını ve örnek ortam ayarlarını inceleyin. G001 onayına kadar G002 bekler.

### Kapanış kontrolleri · 2026-12-10

- Kaynak incelemesi: `pdftotext -layout -enc UTF-8` ile Teknik V2’nin 27, Ürün V4’ün 29 ve Nihai V3.1’in 17 sayfası bölüm ve ekleriyle incelendi. Boş veya okunamayan bölüm saptanmadı. Teknik V2’de üç projenin klasör sınırları, yedi platform app’inin sorumlulukları, model ve DRF sözleşmeleri, HTTP adaptörleri, worker ve dört katmanlı test stratejisi doğrulandı. Referans hedefin primary/outbox işlemi atomik, cache ve search ayrı SQLite veritabanlarında. İkinci hedef dış API gözlemleriyle sınırlı. V3.1’deki açık teknoloji soruları ve daha geniş çekirdek senaryo listesi için kullanıcı kararları ve Teknik V2’nin 12 P0 senaryosu esas alındı.
- Yerel klon: `git clone --no-hardlinks` yalnız proje klasörünü kaynak aldı. Önceki commit `999a04dcc8c747100cb929644ef255acaf331f1c` temiz bir klonda doğrulandı. Üç PDF’nin SHA-256 değerleri eşleşti. İlk metin karşılaştırmasında Git’in Windows satır sonu dönüşümü görüldü. Tekrarda TASKS.md, PROGRESS.md, README.md, .gitignore ve .env.example, CRLF/LF eşitlenerek kaynakla aynı bulundu. İki denemede de yalnızca oluşturulan geçici klon kaldırıldı.
- Depo bağımsızlığı: `git rev-parse --absolute-git-dir` iki farklı Git kökü gösterdi. Üst deponun HEAD, config, ref ve nesne dosyalarına ait 48 SHA-256 özeti başarılı klon kontrolü öncesi ve sonrasında eşleşti. Önceki G001 oturumunun başına ait özet bulunmadığından geriye dönük hash karşılaştırması yapılamadı. Üst depoya yönelik yeni işlemler salt okumaydı. DataJourney deposunda `git remote -v` boş çıktı verdi.
- Belge tutarlılığı: PowerShell ile README bağlantıları, kaynak belge yolları, Django + DRF kararı, yerel Git akışı ve G001/G002 durumları karşılaştırıldı. Kapanışta TASKS.md ve PROGRESS.md aynı onay geçişini kaydetti.
- Sonuç: Kullanıcının koşullu onayı başarıyla tamamlanan kontrollerle kesinleşti. G001 `REVIEW → DONE`. G002 `TODO` ve sıradaki uygun görev. Bu kapanış yalnızca TASKS.md ve PROGRESS.md’yi günceller. Kapanış commit’i `git log -1 --format=%H -- PROGRESS.md` ile bulunur.

## G002 — Django bağımlılıkları, kalite araçları ve pytest altyapısı

- Tarih: 2026-12-10. Rol: Platform. Hazırlayan: Codex. Dal: `main`. Başlangıç kaydı: `3725dee`. Teslim commit’i `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Ön koşul: G001 `DONE`, başlangıç HEAD `f2f46f758d89b7ef61bf21c4c55cf5ce2ffdb41d`, çalışma ağacı temizdi. Teknik V2’nin teknoloji (s. 4–5), test (s. 19) ve kurulum (s. 21) bölümleri kontrol edildi.
- Dosyalar: `.python-version` ve `requirements.txt` Python ve bağımlılık sürümlerini sabitliyor. `pyproject.toml` Ruff hedefini, `pytest.ini` pytest-django ayarlarını tutuyor. `tests/__init__.py`, `tests/settings.py` ve `tests/test_toolchain.py` bellek içi SQLite üzerinde ORM ve DRF JSON smoke testlerini sağlıyor. `README.md` yerel kurulum ve CI kalite komutlarını, `TASKS.md` ile `PROGRESS.md` görev durumu ve devri belgeliyor.
- Kurulan sürümler: Python 3.12.12, Django 5.2.20 LTS, DRF 3.18.3, httpx 0.29.0, pytest 9.2.0, pytest-django 4.14.0 ve Ruff 0.17.6. `pip freeze` ile doğrulanan geçişli sürümler `requirements.txt` içinde sabit. Testler hazır küçük verilerle çalıştığı için Faker eklenmedi.
- Temiz ortam kontrolleri: `python -m venv` ve `python -m pip install -r requirements.txt` başarılı (20 paket). `python -m pip check` bağımlılık hatası bulmadı. `pytest --version` 9.2.0, `ruff --version` 0.17.6 gösterdi. `pytest -q` iki testi 0,25 saniyede geçirdi. İlk `pytest.exe -q` çağrısı proje kökü modül arama yolunda olmadığı için `No module named 'tests'` ile durdu. `pytest.ini` içine `pythonpath = .` eklendi ve aynı temiz ortamda komut tekrar başarıyla çalıştırıldı. `ruff check .` ve `python -m django check --settings=tests.settings` hatasız geçti.
- Ortam notu: Sandbox içinde kayıtlı Windows Store Python çalışmadı ve paket dizinine erişim kısıtlandı. Makinedeki çalışır Python 3.12.12 ile proje içi sanal ortam kuruldu. PyPI erişimi onaylı komut üzerinden sağlandı. Doğrulama Windows’ta yapıldı.
- Migration ve devir: Proje modeli veya migration eklenmedi. Uygulama iskeletleri G003 kapsamındadır. G002 inceleme bekliyor. G003, G002 onaylanınca uygun olur.

### G002 inceleme onayı · 2026-12-10

Kullanıcı `c8cdcee335ebb58b9680a431b928253e59d303f3` teslimini onayladı. G002 `REVIEW → DONE` durumuna geçirildi. G003 bağımlılığı karşılandı.

## G003 — Üç bağımsız Django+DRF projesinin iskeleti

- Tarih: 2026-12-10. Rol: Platform. Hazırlayan: Codex. Dal: `main`. G002 kullanıcı onayı ve başlangıç kaydı `f84a649`. Teslim commit’i `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `platform/`, `sut_reference/` ve `sut_secondary/` altında `manage.py`, `config/{urls,wsgi}.py`, `config/settings/{base,local,test}.py`, paket başlangıç dosyaları ve ayrı health testleri oluşturuldu. `platform/templates/base.html` Django Templates başlangıç şablonu. Kök `pytest.ini` G002 suite’ini kök `tests/` dizininde tutar. README, TASKS ve PROGRESS güncellendi.
- Kararlar: Üç ayrı process ve SQLite dosyası, DRF `GET /health/` JSON yanıtı, test ayarlarında bellek içi SQLite. Platformun Django Templates ayarları ve temel şablonu etkin. Yerel ayarlar süreç ortamından okunur. Django 5.2.20 ve DRF 3.18.3 pinleri korundu.
- Kontroller: Her proje için `python <proje>/manage.py check` hatasız. Kök `pytest -q` 2/2. Ayrı süreçlerde `pytest -q -o pythonpath=<proje> --ds=config.settings.test <proje>/tests` platform 3/3, referans 2/2, ikinci SUT 2/2. `ruff check .` ve `git diff --check` başarılı. İlk Ruff çalışmasındaki altı gereksiz `noqa` kaldırıldı ve komut tekrar geçti.
- Canlı HTTP: Üç `manage.py runserver 127.0.0.1:<port> --noreload` süreci aynı anda çalıştırıldı. httpx GET sonuçları: 8000 → 200 `{"status":"ok","service":"platform"}`; 8001 → 200 `{"status":"ok","service":"sut_reference"}`; 8002 → 200 `{"status":"ok","service":"sut_secondary"}`. Doğrulama sonunda süreçler kapatıldı.
- Veritabanı ve bağımlılık denetimi: `manage.py shell -c` üzerinden etkin ayarlar doğrulandı. `manage.py migrate --noinput --verbosity 0` ile `platform/platform.sqlite3` (18), `sut_reference/primary.sqlite3` (14), `sut_secondary/secondary.sqlite3` (14) Django yerleşik migration kaydı ayrı dosyalara uygulandı. Proje kaynaklarında AST import taraması karşılıklı proje veya ORM modeli importu bulmadı. Proje migration’ı eklenmedi.
- Devir: G003 incelemede. G004 `TODO` ve G003 onayına kadar bekliyor.

### G003 inceleme onayı · 2026-12-11

Kullanıcı `0a5f8fa510ec2ad8a67778fc42a373c9ac453360` teslimini onayladı. G003 `REVIEW → DONE` durumuna geçirildi. G004 bağımlılığı karşılandı.

## G004 — Yerel kurulum, servis başlatma ve geliştirici kılavuzu

- Tarih: 2026-12-11. Rol: Platform. Hazırlayan: Codex. Dal: `main`. G003 onayı ve başlangıç commit’i `bbc0e24`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Değişiklikler: `scripts/local.py` tek giriş noktasında `setup`, `start` ve `smoke` komutlarını sağlar. `.env.example` ve README kurulum, port, durdurma ve kalite komutlarını açıklar. TASKS ve PROGRESS durum ve devir kayıtları güncellendi. Python ve paket pinleri korundu.
- Kullanım: `python scripts/local.py setup`; `.\.venv\Scripts\python.exe scripts/local.py start`; ikinci terminalde `.\.venv\Scripts\python.exe scripts/local.py smoke`. Durdurma ilk terminalde Ctrl+C ile yapılır. Başlatıcı yalnızca kendi süreç tanıtıcılarını kullanır.
- Temiz Windows kopyası: `scripts/local.py setup` ile yeni venv oluşturuldu ve 20 sabit paket kuruldu. `pip check` ve üç `manage.py check` hatasız. `manage.py migrate --noinput` üç ayrı SQLite dosyasına sırasıyla 18, 14 ve 14 yerleşik migration uyguladı. Mevcut ana venv ile ikinci bir `setup` da başarılıydı.
- Eşzamanlı başlatma ve smoke: 8000 platform, 8001 referans SUT, 8002 ikinci SUT. Üç `GET /health/` beklenen servis kimliğiyle HTTP 200. Durdurma yolu Windows’ta Ctrl+C ile aynı `KeyboardInterrupt` tetiklenerek sınandı. Üç port kapandı. 8001’i tutan ayrı dinleyiciyle port çakışması komutu kod 1 döndürdü. Dinleyici bağlantı kabul etmeye devam etti. Eksik `.env`, geçersiz port, uygulanmamış migration ve kapalı serviste smoke için kod 1 doğrulandı.
- Giderilen hatalar: Sandbox PyPI erişimini WinError 10013 ile engelledi. Onaylı kurulumla paketler kuruldu. İlk durdurma denemesinde Windows venv başlatıcısının altındaki Django açık kaldı. Gerçek yorumlayıcı doğrudan, venv ayarları korunarak başlatıldı. Ana ortamda ve temiz kopyada durdurma doğrulaması geçti.
- Regresyon: Kök pytest 2/2, platform 3/3, referans 2/2, ikinci SUT 2/2. `ruff check .`, `git diff --check` ve `git check-ignore -v` başarılı. `.env`, venv, SQLite ve geçici doğrulama çıktıları Git dışında. `.env.example` izleniyor.
- Devir: G004 incelemede. G005 `TODO` ve bu oturumda başlatılmadı. Worker yönetim komutu hazır olduğunda aynı başlatma akışına eklenecek.

### G004 inceleme onayı · 2026-12-11

Kullanıcı `db6cb103b3c2a3f166d4ea81fe0298a222f7452d` teslimini onayladı. G004 `REVIEW → DONE` durumuna geçirildi.

## G005 — Normalize veri sözleşmesi, hata tipleri ve HTTP güvenlik temeli

- Tarih: 2026-12-11. Rol: Motor. Hazırlayan: Codex. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `platform/common/schemas/`, `common/errors.py`, `common/clocks/`, `common/http/`, `common/security/{targets,redaction}.py` ve `platform/tests/unit/test_common.py` eklendi. TASKS.md ve PROGRESS.md güncellendi.
- Sözleşmeler: EntityRef sentetik varlığı ve isteğe bağlı sürümü taşır. NormalizedObservation varlık durumu ile gözlem erişilebilirliğini ayrı tutar ve UTC zaman damgasıyla JSON yüküne dönüşür. UNAVAILABLE durumu UNKNOWN ile temsil edilir. EventTraceRecord olay, teslim, koşu, varlık ve korelasyon kimliklerini ayrı tutar. RuleVerdict kural kararını, neden kodunu ve kanıt referanslarını taşır. Ortak hata kodları taşıma ve gözlem sorunlarını ürün kararından ayrı tutar.
- HTTP ve zaman: httpx yalnız izinli IPv4 loopback HTTP adreslerine bağlanır. localhost bağlantıdan önce 127.0.0.1 olarak sabitlenir. Portlar yerel başlatıcının .env üzerinden aktardığı süreç ayarlarından gelir ve varsayılanlar 8000–8002’dir. Redirect ve ortam proxy’si kapalıdır. Kullanıcı bilgisi, yanıltıcı URL ve özel Host başlığı reddedilir. Ham URL, başlık ve transport istisnası loglanmaz. Varsayılan timeout 5 saniye ve httpx ağ aşamaları başına uygulanır. UTC ve monotonic nanosaniye ayrı kullanılır.
- Doğrulama: Kök `pytest -q` 2, ayrı proje çağrıları platform 39, referans SUT 2, ikinci SUT 2. Toplam 45 geçti ve önceki 9 test korundu. `manage.py check` üç projede hatasız. `ruff check .` ve `git diff --check` başarılı. İlk Ruff çalışmasındaki import sırası ve iç içe bağlam uyarıları düzeltildi.
- Sınırlar ve devir: Gerçek loopback ve MockTransport testleri çalıştırıldı. Adaptör, oracle, migration ve yeni paket eklenmedi. G005 incelemede. G006 TODO ve bu oturumda başlatılmadı.

### G005 inceleme onayı · 2026-12-11

Kullanıcı `c1029074771f0d50e42432705227d1a4dd71c5c7` teslimini onayladı. G005 `REVIEW → DONE` durumuna geçirildi.

## G006 — Referans SUT çoklu SQLite, DB router ve projection modelleri

- Tarih: 2026-12-11. Rol: SUT. Hazırlayan: Codex. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Modeller: `sut_reference/apps/projections/` içinde CacheProfile ve SearchProfile oluşturuldu. Her model UUID `entity_id` (birincil anahtar), `display_name`, `entity_version`, ACTIVE/DELETED `state` ve `updated_at` taşır. Silinmiş projeksiyonun sürümü aynı kayıtta tutulabilir.
- Ayarlar ve router: `config/settings/{base,test}.py` ve `config/db_router.py` üç alias tanımlar. `default` → primary.sqlite3 (Django auth/contenttypes ve ilerideki primary modeller), `cache_db` → cache.sqlite3 (CacheProfile), `search_db` → search.sqlite3 (SearchProfile). Router okuma, yazma ve migration işlemlerini modele göre ayırır ve veritabanları arası ilişkiyi reddeder. Pytest üç ayrı bellek içi SQLite bağlantısı kullanır.
- Migration ve yerel akış: `projections/migrations/0001_initial.py` iki modeli oluşturur. `scripts/local.py setup` ve `start` ön kontrolü referans SUT’nin üç alias’ını kapsar. README, TASKS ve PROGRESS güncellendi. Bağımlılıklar ve diğer iki projenin DB ayarları korundu.
- Kanıt: Windows’ta `scripts/local.py setup`, her alias için `migrate --database <alias> --check` ve üç projede `manage.py check` ile `makemigrations --check --dry-run` geçti. Doğrudan SQLite tablo sorgusu, primary dosyasında auth/contenttypes, cache dosyasında yalnız projections_cacheprofile, search dosyasında yalnız projections_searchprofile uygulama tablolarını gösterdi. Her dosyada Django migration kaydı ve SQLite sistem tablosu bulunur. Üç dosya Git tarafından dışlanıyor.
- Testler: Kök `pytest -q` 2, platform 39, referans SUT 5, ikinci SUT 2. Toplam 48 geçti. Yeni testler gerçek ORM oluşturma, okuma, güncelleme, tombstone sürüm bağımsızlığı, test DB izolasyonu ve fiziksel tablo dağılımını doğruladı. `ruff check .` ve `git diff --check` geçti. Yerel `start` ile üç servis eşzamanlı çalıştı ve `smoke` 8000–8002’de üç HTTP 200 aldı.
- Giderilen sorunlar: Django’nun ürettiği migration sınıfı listeleri ve router sınıfı sözlüğü Ruff RUF012 uyarısı verdi. Migration koleksiyonları tuple, router eşlemesi modül sabiti yapıldı ve kontroller tekrar geçti. PowerShell üzerinden smoke doğrulamasındaki ilk komut satırı alıntılama hatası düzeltilip yeniden çalıştırıldı.
- Devir: G006 incelemede. G007 TODO ve başlatılmadı. Primary model işlemleri `default` üzerinde kalır. Projeksiyonlar bağımsız SQLite işlem sınırlarına sahiptir.

### G006 inceleme onayı · 2026-12-11

Kullanıcı `423ecc2bebab7829d8b5ce19af9be63b425c29e2` teslimini onayladı. G006 `REVIEW → DONE` durumuna geçirildi.

## G007 — Kullanıcı profil alan modeli, sürüm ve tombstone

- Tarih: 2026-12-11. Rol: SUT. Hazırlayan: Codex. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `sut_reference/apps/accounts/` uygulaması, `models.py`, `services/profile_service.py`, `migrations/0001_initial.py` ve `tests/test_profile_service.py` eklendi. Referans SUT ayarlarına app kaydı eklendi. README’de proje pytest kapsamı, TASKS ve PROGRESS dosyalarında durum ve devir güncellendi.
- Model: ProfileRecord `id` (UUID), `display_name`, `email_fake`, `entity_version`, `lifecycle_state`, `created_at`, `updated_at` ve `deleted_at` alanlarını taşır. Varsayılan router kuralıyla yalnız `default` kullanılır.
- Servisler: `create_profile` geçerli metin ve e-posta ile ACTIVE/v1 oluşturur ve UUID çakışmasında doğrulama hatası verir. `update_profile` yalnız ad ve sentetik e-postayı değiştirir. ACTIVE koşulu ve `F()` sürüm artışı aynı SQL UPDATE ifadesindedir. `delete_profile` ilk silmede DELETED, artan sürüm ve silme zamanı yazar. Tekrar silme aynı tombstone’u sürüm ve tarihleri değiştirmeden döndürür. `get_active_profile` tombstone’u gizler. Silinmiş kayıt güncellemesi doğrulama hatası, eksik kayıt işlemleri `DoesNotExist` döndürür.
- Testler: Kök `pytest -q` 2, proje pytest komutları platform 39, referans SUT 21, ikinci SUT 2. Toplam 64 geçti, önceki 48 test korundu. Yeni 16 test gerçek ORM ile yaşam döngüsü, UUID çakışması, yanlış girdi, rollback, tombstone ve DB izolasyonunu sınadı. Ayrı geçici SQLite dosyası ve iki bağlantı üzerinden yapılan 12 eşzamanlı güncelleme sürümleri 2–13 aralığında tam bir kez üretti ve iki alanın son değerlerini korudu.
- Migration ve kalite: `makemigrations accounts` initial migration’ı üretti. `scripts/local.py setup` ve referans SUT üç alias için `migrate --database <alias> --check` başarılı. Doğrudan SQLite tablo sorgusunda accounts_profilerecord yalnız primary.sqlite3 içinde bulundu. Üç `manage.py check`, `makemigrations --check --dry-run`, `ruff check .` ve `git diff --check` geçti. İlk Ruff import sırası uyarıları düzeltildi.
- Devir: G007 incelemede. G008 TODO. G008 olay yazımını primary değişikliğiyle aynı `transaction.atomic(using="default")` içinde tutmalı, tekrarlanan silmenin değişiklik üretmediğini korumalı ve SQLite’ta okuma öncesi satır kilidi varsaymamalı. Bu görevde outbox, CRUD API veya projection yazımı eklenmedi.

### G007 inceleme onayı · 2026-12-12

Kullanıcı `8c2e59bb229fd7ef19ce5787827dd1a9b4e03fd2` teslimini onayladı. G007 `REVIEW → DONE` durumuna geçirildi.

## G008 — Transactional outbox ve consumer delivery modelleri

- Tarih: 2026-12-12. Rol: SUT. Hazırlayan: Codex. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `sut_reference/apps/outbox/` app kaydı, modeller, `services/events.py`, `migrations/0001_initial.py` ve transactional outbox testleri eklendi. Referans SUT ayarları, G007 profil servisleri, TASKS ve PROGRESS güncellendi.
- OutboxEvent alanları: `event_id`, `entity_id`, `entity_version`, `event_type`, `payload_json`, `created_at`, isteğe bağlı `run_id` ve `correlation_id`. Olay türleri USER_CREATED, PROFILE_UPDATED ve USER_DELETED. Her varlık sürümüne bir mantıksal olay düşer. Payload işlem anındaki sentetik profil alanlarını, tarihleri, sürümü ve lifecycle durumunu kopyalar.
- EventDelivery alanları: `delivery_id`, `event` (primary FK), `consumer`, `state`, `attempt_count`, `processed_at`, `last_error`. Her olay cache ve search için birer PENDING teslimle başlar. HELD, DELIVERED, DROPPED ve FAILED durumları tanımlıdır. Aynı olay ve hedef için ayrı teslim kimlikleri mümkündür.
- Transaction: Create, update ve ilk delete profil değişikliğiyle snapshot ve iki teslimi aynı default transaction’ında yazar. Tekrar silme olay üretmez. SQLite güncellemesindeki koşullu ilk yazma ve `F()` sürüm artışı korunur. Otomatik retry yoktur. Primary işlem projection dosyalarına yazmaz.
- Testler: Kök `pytest -q` 2, platform 39, referans SUT 31, ikinci SUT 2. Toplam 74 geçti ve önceki 64 korundu. İzole ORM testlerinde ACTIVE v1 → ACTIVE v2 → DELETED v3 üç olay ve altı teslim üretti. Altı kontrollü hata testi create, update ve delete için olay yazımı ile kısmi teslim yazımının tüm transaction’ı geri aldığını doğruladı. Geçici dosya SQLite’ta iki bağlantıyla 12 eşzamanlı update, 2–13 profil sürümleri ile olay snapshot’larını birebir eşleştirdi.
- Migration ve kalite: `makemigrations outbox`, `scripts/local.py setup` ve üç referans alias için `migrate --database <alias> --check` başarılı. İzole DB introspection iki tablonun yalnız default üzerinde olduğunu doğruladı. Üç `manage.py check`, `makemigrations --check --dry-run`, `ruff check .` ve `git diff --check` geçti. Windows sandbox’ında mevcut pytest temp dizini erişilemediği için eşzamanlılık testi kendi geçici SQLite dizinini proje altındaki izlenmeyen tmp içinde oluşturup kaldırıyor.
- Devir: G008 REVIEW, G009 TODO. G009 servisleri kullanabilir ve koşu/korelasyon kimliğini aktarabilir. Ağ çağrıları primary transaction dışında kalmalı. Consumer ve dispatcher ileride snapshot ile event/delivery kimliklerini kullanacak.

### G008 inceleme onayı · 2026-12-12

Kullanıcı `487d52b2ad91436a8c80b2fc566e73bc93d05795` teslimini onayladı. G008 `REVIEW → DONE` durumuna geçirildi.

## G009 — Referans SUT profile CRUD REST ve HTTP sözleşmesi

- Tarih: 2026-12-12. Rol: SUT. Hazırlayan: Codex. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `sut_reference/apps/accounts/{serializers,views,urls}.py` ve `tests/test_profile_api.py` eklendi. `sut_reference/config/urls.py`, TASKS ve PROGRESS güncellendi. Model ve migration değişikliği yok.
- Sözleşme: `POST /api/v1/profiles/` ilk oluşturmada 201. `GET, PATCH, DELETE /api/v1/profiles/<uuid>/` başarıda 200. DELETE yanıtında `scope=primary_and_outbox`, durum ve sürüm var. Silinmiş profil GET isteğinde 404, PATCH isteğinde 409. Tekrar DELETE aynı tombstone sürümünü döndürür. DRF doğrulama ve işlem hataları JSON hata kodu taşır.
- Sahiplik ve başlıklar: `X-Run-ID` UUID zorunludur. Detay işlemleri ilk oluşturma olayındaki run ID ile eşleştirilir. Başka koşuya ait UUID için 404 döner. Bu başlık yerel sentetik veri kapsamını işaretler, kullanıcı kimlik doğrulaması sağlamaz. İsteğe bağlı `X-Correlation-ID` outbox’a aktarılır ve başarılı yanıtta bulunur. POST için isteğe bağlı UUID `Idempotency-Key` koşu başına kapsamlanır. Aynı istek ilk v1 snapshot’ını 200 ile tekrar döndürür. Farklı payload 409 alır. PATCH tekrar güvenliği için idempotency desteği yoktur.
- Örnek: `POST /api/v1/profiles/` + `X-Run-ID: <uuid>` + `{"display_name":"Ada","email_fake":"ada@example.test"}` → 201, ACTIVE/v1. Güncelleme sonrası DELETE → 200, `{"id":"<uuid>","entity_version":3,"lifecycle_state":"DELETED","scope":"primary_and_outbox"}`.
- Testler: Kök `pytest -q` 2, platform 39, referans SUT 40, ikinci SUT 2. Toplam 83 geçti. Yeni 9 APIClient testi CRUD, üç olay/altı teslim, idempotency, koşu sahipliği ve geçersiz JSON/payload davranışını doğruladı. İlk denemede DRF’nin alan dışı serializer hata biçimi 3 testi bozdu. Hata verisi sözlük biçimine düzeltildi ve tam suite geçti. Üç `manage.py check`, `makemigrations --check --dry-run`, Ruff ve Git diff kontrolü başarılı.
- Devir: G009 REVIEW. G010 TODO ve başlamadı. Cache/search görünümü ve test-control uçları sonraki görevlere aittir.

### G009 inceleme onayı · 2026-12-12

Kullanıcı `8d019c8ddc15747cc3cc4dd146825f6c3d75a3d5` teslimini onayladı. G009 `REVIEW → DONE` durumuna geçirildi.

## G010 — Sağlıklı cache/search consumer ve sürüm koruması

- Tarih: 2026-12-12. Rol: SUT. Hazırlayan: Codex. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `sut_reference/apps/outbox/services/consumers.py` ve `sut_reference/apps/outbox/tests/test_consumers.py` eklendi. TASKS.md ve PROGRESS.md güncellendi.
- Davranış: `apply_delivery` seçili consumer’ın modelini ve router alias’ını kullanır. Create ve update olay snapshot’ından ACTIVE görünümü, delete ise boş görünen adla DELETED tombstone üretir. Tombstone olay sürümünü saklar ve önceki kayıt gelmemiş olsa da oluşturulur.
- Sürüm koruması: İlk SQL UPDATE, mevcut sürümün olay sürümünden küçük olmasını şart koşar. Eşit ve eski sürümlerde görünüm, sürüm ve zaman damgası korunur. Oluşturma ve güncelleme yalnız ilgili SQLite alias’ının transaction’ındadır. Dönüş değeri, görünüm değiştiyse True, eski veya tekrarlı sürümde False. Teslim durumunu sonraki dispatcher görevi yönetecek.
- Testler: Hedefli consumer pytest 5/5. Kök pytest 2, platform 39, referans SUT 45, ikinci SUT 2. Toplam 88 geçti. Gerçek ORM testleri iki alias için Create(v1) → Update(v2) → Delete(v3), Delete(v3) sonrası geç Update(v2), önce silme, aynı teslim ve farklı teslim kimlikli aynı olay tekrarını kapsadı. İlk Ruff import sırası düzeltildi. Üç `manage.py check`, `makemigrations --check --dry-run`, `ruff check .` ve `git diff --check` geçti.
- Devir: G010 REVIEW. G011 TODO ve başlatılmadı. Şema, bağımlılık ve teslim durum makinesi değişmedi.

### G010 inceleme onayı · 2026-12-12

Kullanıcı `2fc6ca3c0f53179d3055c5eda2152065a56e971c` teslimini onayladı. G010 `REVIEW → DONE` durumuna geçirildi.

## G011 — Seçici event dispatcher ve delivery durum makinesi

- Tarih: 2026-12-12. Rol: SUT. Hazırlayan: Codex. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `sut_reference/apps/outbox/services/dispatcher.py` ve `sut_reference/apps/outbox/tests/test_dispatcher.py` eklendi. TASKS.md ve PROGRESS.md güncellendi.
- Davranış: `dispatch_delivery(delivery_id)` tek teslimi, `dispatch_pending(delivery_ids=...)` seçili teslimleri veya tüm PENDING teslimleri işler. HELD, DROPPED, DELIVERED ve FAILED satırları atlanır. Event ID yerine delivery ID seçilir. Primary koşullu yazma ile deneme sayısı artırılır. İşlem tamamlandığında `processed_at`, durum ve `last_error` kaydedilir. Beklenen consumer verisi veya DB hatası FAILED olur ve hata sınıfı saklanır. Eski ve yinelenen olaylar projection yazmadan DELIVERED olur. Beklenmeyen istisna çağırana iletilir ve primary teslim değişiklikleri geri alınır.
- İşlem sınırı: Primary teslim güncellemesi ve projection yazımı ayrı SQLite işlemleridir. Projection commit’i sonrası primary onayı geri alınırsa teslim PENDING kalır. Tekrarda G010 sürüm koruması ikinci yazımı önler. Otomatik retry veya dış müdahale mekanizması eklenmedi.
- Testler: Hedefli dispatcher pytest 5/5. Kök 2, platform 39, referans SUT 50, ikinci SUT 2. Toplam 93 geçti. Seçili ID, tekrarlı dispatch, hata sonrası bağımsız teslim, HELD Update(v2) sırasını atlayan Delete(v3) ve ayrı DB commit sonrası tekrar doğrulandı. İlk Ruff uyarısında genel exception yakalama daraltıldı ve test import sırası düzeltildi. Üç `manage.py check`, `makemigrations --check --dry-run`, Ruff ve Git diff kontrolü geçti.
- Devir: G011 REVIEW. G012 TODO ve başlatılmadı. Dispatcher çağrıları için şema ve bağımlılık değişikliği yoktur.

### G011 inceleme onayı · 2026-12-12

Kullanıcı `44d975070575276b57dd66a42cb13bb1a2a13e54` teslimini onayladı. G011 `REVIEW → DONE` durumuna geçirildi.

## G012 — LOCAL_TEST_MODE korumaları ve yetenek bildirimi

- Tarih: 2026-12-12. Rol: SUT. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `sut_reference/apps/testcontrol/` uygulaması, DRF izni, capabilities view/URL ve testleri eklendi. Referans SUT base/local ayarları, kök URL yapılandırması, TASKS ve PROGRESS güncellendi. Model, migration ve bağımlılık değişikliği yok.
- Erişim: `LOCAL_TEST_MODE=False` iken test-control URL’leri kayıtlı değildir. Yerel ayarlar açıkken `GET /test-control/v1/capabilities/` doğrudan IPv4 loopback bağlantısı, izinli Host, doğru sunucu portu ve `X-Test-Token` ister. Token `SUT_REFERENCE_TEST_TOKEN` ile sabit zamanlı karşılaştırılır. Boş ayar erişim vermez. İletilen istemci ve port başlıkları yetki sağlamaz.
- Yanıt: 200 `{"capabilities":["CREATE","READ","UPDATE","DELETE"]}`. Reset, state, olay izi, dispatch ve hata enjeksiyonu HTTP yetenekleri bildirilmez. Yetkisiz canlı GET 403 ve yetkili canlı GET 200 verdi. Mod kapalı 404 ve yetkisiz POST 403 API testlerinde doğrulandı. Yetkili capabilities POST 405 ve mevcut olmayan reset 404.
- Testler: Hedefli 11/11. Kök pytest 2, platform 39, referans SUT 61, ikinci SUT 2. Toplam 104 geçti. İlk yetkili testlerde Django APIClient varsayılan SERVER_PORT değerini istek sırasında değiştirdi. Testler bağlantı bilgilerini doğrudan her isteğe geçirince geçti. Üç Django check, migration tutarlılık kontrolü, Ruff ve Git diff kontrolü başarılı.
- Devir: G012 REVIEW, G013 TODO. G013 yeni test-control view’larında `LocalTestPermission` uygulamalı ve yalnız tamamlanan HTTP işlemlerini capabilities listesine eklemeli.

### G012 inceleme onayı · 2026-12-12

Kullanıcı `5a235e85a3e81c46069d439677f3cd30e5c96ed5` teslimini onayladı. G012 `REVIEW → DONE` durumuna geçirildi.

## G013 — Run-scoped fixture reset, durum ve event trace gözlemi

- Tarih: 2026-12-12. Rol: SUT. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `sut_reference/apps/testcontrol/services/{reset,observation}.py` ve servis paket girişi eklendi. Test-control view, URL ve API testleriyle TASKS ve PROGRESS güncellendi. Model, migration ve bağımlılık değişikliği yok.
- Uçlar: `POST /test-control/v1/reset/` JSON `run_id` UUID alır ve silinen kayıt sayılarını döndürür. Sahiplik USER_CREATED v1 olayından doğrulanır. Yalnız ilgili sentetik profiller, projeksiyonları, koşu olayları ve bağlı teslimler temizlenir. Projection temizliği ayrı SQLite işlemleridir. Yarım kalan işlem 503 `reset_incomplete` döndürür. Sahiplik olayları korunur ve aynı reset güvenle tekrar edilebilir.
- `GET /test-control/v1/state/<uuid>/` primary, cache ve search için availability, state ve entity_version döndürür. Başarılı boş sorgu AVAILABLE/ABSENT, DB hatası UNAVAILABLE/UNKNOWN olur. `GET /test-control/v1/events/?run_id=<uuid>` bir koşunun olaylarını, ayrı delivery kimliklerini, durumları ve deneme bilgilerini döndürür. `correlation_id` isteğe bağlı tam eşleşme filtresidir. Olaylar varlık ve sürüme göre sıralanır.
- G012 izinleri tüm uçlarda geçerlidir. Capabilities listesine RESET, COMPONENT_OBSERVATION ve EVENT_TRACE eklendi. HOLD/RELEASE veya hata enjeksiyonu eklenmedi.
- Testler: Kök pytest 2, platform 39, referans SUT 66, ikinci SUT 2. Toplam 109 geçti. Beş yeni API testi iki koşu izolasyonunu, tekrar reset ve kısmi arıza toparlamasını, bileşen sürümlerini, erişim ve korelasyon filtresini doğruladı. İlk olay sıralama hatası varlık/sürüm sırasıyla düzeltildi. Üç Django check, migration tutarlılık kontrolü, Ruff ve Git diff kontrolü geçti.
- Devir: G013 REVIEW. G014 TODO ve başlatılmadı.

### G013 inceleme onayı · 2026-12-12

Kullanıcı `e34b7a5138a70e0aa14e0f3ad36a7aa659f5311f` teslimini onayladı. G013 `REVIEW → DONE` durumuna geçirildi.

## G014 — Delivery HOLD/RELEASE uçları ve güvenilir T08 olay sırası

- Tarih: 2026-12-12. Rol: SUT. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `sut_reference/apps/testcontrol/services/deliveries.py` eklendi. Test-control view, URL, API testleri, TASKS ve PROGRESS güncellendi. Model, migration, dispatcher ve consumer kodu değişmedi.
- Sözleşme: `POST /test-control/v1/deliveries/<uuid>/hold/` PENDING → HELD, `POST /test-control/v1/deliveries/<uuid>/release/` HELD → PENDING. İki uç da JSON `run_id` ve mevcut yerel test token’ını ister. Koşuya ait olmayan teslim 404, geçersiz geçiş 409 döndürür. ACK run_id, event_id, delivery_id, correlation_id, consumer ve durumu içerir. Capabilities EVENT_HOLD ve EVENT_RELEASE bildirir.
- Seçici akış: RELEASE teslimi dispatcher için uygun kılar. Profil API’si ve test-control uçları üzerinden oluşturulan gerçek kayıtlarla Search Update v2 tutuldu, Delete v3 işlendi, Update v2 serbest bırakıldı ve dispatcher tarafından teslim edildi. Search DELETED/v3 ve aynı updated_at değerini korudu. Run event trace, ACK ile aynı olay ve teslim kimliklerini gösterdi.
- Testler: Hedefli test-control 18/18. Kök pytest 2, platform 39, referans SUT 68, ikinci SUT 2. Toplam 111 geçti. İki yeni test gerçek ORM akışını, izinsiz ve koşu dışı erişimi, geçersiz ve yinelenen geçişleri kapsadı. İlk Ruff çalışmasında eksik test enum importu düzeltildi. Üç Django check, migration tutarlılık kontrolü, Ruff ve Git diff kontrolü başarılı.
- Devir: G014 REVIEW, G015 TODO ve başlatılmadı. Sağlıklı consumer geç gelen eski olayı başarıyla tüketilmiş bir no-op olarak bırakır.

### G014 inceleme onayı · 2026-12-12

Kullanıcı `62792a6e03deb1158bf636e84a035958c34e4cac` teslimini onayladı. G014 `REVIEW → DONE` durumuna geçirildi.

## G015 — DROP/DUPLICATE/REORDER ve kusurlu consumer varyasyonları

- Tarih: 2026-12-12. Rol: SUT. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `outbox/services/variants.py` ve `testcontrol/services/faults.py` eklendi. Consumer, dispatcher, test-control view/URL/testleri, TASKS ve PROGRESS güncellendi. Model ve migration değişikliği yok.
- Sözleşme: `POST /test-control/v1/deliveries/<uuid>/drop/` PENDING/HELD teslimi DROPPED yapar. `POST /test-control/v1/deliveries/<uuid>/duplicate/` kaynak event_id ve consumer ile tek yeni PENDING delivery_id üretir. `POST /test-control/v1/dispatch/`, JSON `run_id` ve en fazla 100 benzersiz `delivery_ids` alır ve istemci sırasını korur. İşlenen ve atlanan teslimleri bildirir. Uçlar yerel test modu ve token gerektirir. Koşuya ait olmayan teslim reddedilir.
- Varyantlar: `stale_update_after_delete` eski Update ile DELETED projeksiyonu, `ignore_version_on_update` eski Update ile ACTIVE projeksiyonu geçersiz kılabilir. Seçim yalnız tek teslim için ve yerel koşuda geçerlidir. Normal çağrı sağlıklıdır. Capabilities EVENT_DROP, EVENT_DUPLICATE, EVENT_REORDER ve iki varyantı bildirir.
- Kanıt: Gerçek SQLite Search kaydı, HOLD → Delete v3 → RELEASE → Update v2 akışında sağlıklı modda DELETED/v3 kaldı, hatalı modda ACTIVE/v2 oldu. Primary v3 korundu. Search Delete DROP sonrasında Search ACTIVE/v1 kaldı. Sağlıklı DUPLICATE mevcut sürüm ve updated_at değerini korudu. REORDER yeni sürümü önce işledi ve sağlıklı mod eski sürümü reddetti. Adlandırılmış aktif sürüm kusuru v3’ü v2’ye geriletti.
- Testler: Kök pytest 2, platform 39, referans SUT 72, ikinci SUT 2. Toplam 115 geçti. İlk Ruff çalışmasındaki test importu düzeltildi. Üç Django check, migration tutarlılığı, Ruff ve Git diff kontrolü başarılı.
- Devir: G015 REVIEW, G016 TODO. Geçici servis hatası veya recovery eklenmedi.

### G015 inceleme onayı · 2026-12-12

Kullanıcı `08510862fcb13c7edb252ac9cbf85d9da773b89c` teslimini onayladı. G015 `REVIEW → DONE` durumuna geçirildi.

## G016 — Geçici hata/restore ve referans SUT kabul paketi

- Tarih: 2026-12-12. Rol: SUT. Dal: `main`. Teslim SHA’sı `git log -1 --format=%H -- PROGRESS.md` ile bulunur.
- Dosyalar: `testcontrol/services/recovery.py` ve `outbox/migrations/0002_delivery_temporary_failure.py` eklendi. EventDelivery, dispatcher, test-control view/URL/trace/testleri, README, TASKS ve PROGRESS güncellendi.
- Recovery: Korunan `POST /test-control/v1/faults/` ucu `run_id`, `delivery_id` ve `TEMPORARY_FAILURE` veya `RESTORE` alır. Arma yalnız seçili PENDING teslim için geçerlidir. İlk denemede projection yazılmadan FAILED ve TEMPORARY_FAILURE kaydedilir. RESTORE arızayı kaldırır ve bu hata nedeniyle FAILED teslimi PENDING yapar. ACK zamanı ve işlem kimlikleri yanıttadır. Aynı teslimin açıkça tekrar dispatch edilmesi uzaklaştırılmış arızadan sonra normal consumer’ı çalıştırır. Otomatik retry yoktur.
- Kabul: Referans SUT’de üç ayrı SQLite görünümü, CRUD/outbox atomikliği, seçici dispatch, koşu kapsamlı reset/state/events ve test token’ı, HOLD/RELEASE, DROP/DUPLICATE/REORDER, sağlıklı/kusurlu varyantlar ve recovery testleri geçti. Hedefli smoke 5/5. T08 Search healthy=DELETED/v3 ve faulty=ACTIVE/v2. Recovery, cache ve search için ayrı ayrı FAILED (deneme 1) → RESTORE ACK → DELIVERED (deneme 2) ve doğru projection verisi üretti. Diğer projection ilk denemede güncellendi.
- Kontroller: Kök pytest 2, platform 39, referans SUT 75, ikinci SUT 2. Toplam 118 geçti. Yerel kurulum, üç referans alias migration kontrolü, üç Django check, migration tutarlılık kontrolü, Ruff ve Git diff kontrolü başarılı. README’de reset/state, smoke ve ACK ile toparlanma ölçüm akışı belgeli.
- Devir: G016 REVIEW. G017 TODO ve başlatılmadı. Geçici hata teslim düzeyinde simüle edilir. Scheduler veya worker eklenmedi.

### G016 inceleme onayı · 2026-12-13

Kullanıcı `1e819d43e1464873f4dabac1ea1b2113aad3a626` teslimini onayladı. G016 `REVIEW → DONE` durumuna geçirildi.

## G017 — İkinci SUT: farklı şemalı bağımsız Django REST API

- Tarih: 2026-12-13. Rol: SUT. Dal: `main`.
- Dosyalar: `sut_secondary/apps/profiles/` üye modeli, serializer, DRF görünümleri, rotalar, `0001_initial` migration’ı ve API testleriyle eklendi. İkinci SUT ayarları/URL’leri, TASKS ve PROGRESS güncellendi.
- Sözleşme: `POST /v2/members/` ve `PATCH /v2/members/<uuid>/` girdisi `{"fullName":"Ada Test"}`. Çıktı `{"memberId":"<uuid>","fullName":"Ada Test","accountStatus":"ACTIVE"}`. `GET /v2/members/<uuid>/status/` üyeyi döndürür. `DELETE /v2/members/<uuid>/` satırı siler ve 204 döndürür. Sonraki durum sorgusu 404 olur. Üye tablosu bağımsız secondary.sqlite3 üzerinde.
- Doğrulama: Canlı 127.0.0.1:8002 üzerinde POST → GET → PATCH → DELETE → GET sırası 201, 200, 200, 204, 404. Kök pytest 2, platform 39, referans SUT 75, ikinci SUT 9. Toplam 125 geçti, 7 yeni vaka dahil. Yerel kurulumda migration uygulandı, `migrate --check`, üç Django check, `makemigrations --check --dry-run`, Ruff ve Git diff kontrolü başarılı.
- Devir: G017 REVIEW. G018 TODO ve başlatılmadı. İkinci SUT dış HTTP davranışlarıyla sınırlıdır. Outbox, projection ve hata enjeksiyonu bu hedefte yoktur.

### G017 inceleme onayı · 2026-12-13

Kullanıcı `e410c3ba5747411c08887cb35d6d13764cc5b75e` teslimini onayladı. G017 `REVIEW → DONE` durumuna geçirildi.

## G018 — Platform Django app başlangıcı ve oturum yetkileri

- Tarih: 2026-12-13. Rol: Platform. Dal: `main`.
- `platform/apps/` altında targets, policies, scenarios, executions, evaluations, evidence ve dashboard yapılandırmaları oluşturuldu ve platform ayarlarına kaydedildi. Model, migration ve bağımlılık değişikliği yok.
- Django LoginView ve LogoutView, mevcut base şablonunu kullanan giriş formu ve oturum korumalı minimal ana sayfa eklendi. Django session ve CSRF middleware’i kullanılıyor. Platform DRF varsayılanları SessionAuthentication ve IsAuthenticated. Health yolu açık kalır. Ortak DRF hata yanıtı `error.code/message/details` ve sunucunun ürettiği `request_id` taşır.
- Doğrulama: Kök pytest 2, platform 42, referans SUT 75, ikinci SUT 9. Toplam 128 geçti. Üç yeni test app kaydını, Django login/logout form CSRF’sini, anonim API POST 403, oturumlu tokensız POST 403 ve geçerli oturum/token ile 200 sonuçlarını doğruladı. Korumalı API probe rotası yalnız testte tanımlıdır. Üç `manage.py check`, `makemigrations --check --dry-run`, Ruff ve Git diff kontrolü başarılı.
- Devir: G018 REVIEW, G019 TODO. Gelecek platform API uçları oturum ve izin varsayılanlarını devralır. SUT ayarları ile uygulama iş mantığı bu teslimin kapsamı dışındadır.

### G018 inceleme onayı · 2026-12-13

Kullanıcı `1dba9e47baea1d8ce983d1e1dc58a8b81a7bb229` teslimini onayladı. G018 `REVIEW → DONE` durumuna geçirildi.

## G019 — Target modeli, kayıt API’si ve hedef URL validasyonu

- Tarih: 2026-12-13. Rol: Platform. Dal: `main`.
- `TestTarget` sahip, tür, mod, origin, ortam, adapter anahtarı, endpoint yolları, ortam değişkeni referansı ve sağlık durumunu saklar. `TargetCapabilitySnapshot` hedefe bağlı kaynak, zaman, yetenek JSON’u ve doğrulama sonucunu saklar. İlk migration uygulandı.
- `GET/POST /api/v1/targets/` ve `GET/PATCH /api/v1/targets/<uuid>/` oturum sahibine kapsamlanır. Kayıt yalnız yerel/test ortamı, loopback HTTP origin ve yapılandırılmış SUT portlarını kabul eder. G005 localhost’u 127.0.0.1’e sabitler. Tam endpoint URL’si, query ve traversal reddedilir. `auth_env_key` ortam değişkeni adıdır.
- Kayıt UNCHECKED başlar. Bağlantı ayarı değişince sağlık sonucu sıfırlanır. İstenen kapsam gereği karttaki ağ üzerinden health/discovery kontrolü sonraki göreve bırakıldı. Kayıt sırasında ağ çağrısı yapılmaz. G005 redirect engeli regresyon testlerinde korundu.
- Testler: Hedef kayıt paketi 22/22. Kök pytest 2, platform 64, referans SUT 75, ikinci SUT 9. Toplam 150 geçti. Platform migration ve migrate check, üç Django check, migration tutarlılığı, Ruff ve Git diff başarılı.
- Devir: G019 REVIEW, G020 TODO ve başlatılmadı.

### G019 inceleme onayı · 2026-12-13

Kullanıcı `838c9dcfe15501141bb0a2f09c2ea075cdd8b596` teslimini onayladı. G019 `REVIEW → DONE` durumuna geçirildi.


## G020 — Ortak API adapter altyapısı

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `platform/common/adapters/` altında ORM bağımsız `TargetAdapter` protokolü, registry, yetenek kümesi ve yapılandırılabilir `mapped-http` adapterı eklendi. Adapter G005 HTTP istemcisini, zaman ölçümünü, normalize gözlemleri ve ortak hataları kullanır. Sahte adapter testi normal gözlemi ve fault sözleşmesini doğrular.
- `platform/apps/targets/` içinde yanıt eşlemesi kaydı ve hedef sahibine açık `POST /api/v1/targets/<uuid>/check/` eklendi. Sağlık kontrolü ve yetenek tespiti sonucu snapshot olarak saklanır. Bildirilen yetenekler adapterın uyguladığı yeteneklerle kesiştirilir. Yanıt, sağlık durumuyla birlikte desteklenmeyen yetenek, timeout ve bağlantı hatası gibi ayrı hata kodlarını taşır.
- `targets.0002_target_response_mapping` yerel platform veritabanına başarıyla uygulandı. Eşleme üst düzey JSON alanları içindir. `mapped-http` için kimlik bilgisi, fault ve olay izleme desteği özel adapter görevlerine bırakıldı.
- Doğrulama: `pytest -q` kökte 2 geçti. Ayrı proje ayarlarıyla `pytest -q -o pythonpath=<proje> --ds=config.settings.test <proje>` platformda 72, referans SUT'ta 75 ve ikinci SUT'ta 9 test geçirdi. Toplam 158 geçti. Üç Django `check` ve `makemigrations --check --dry-run`, platform `migrate --noinput` ve `migrate --check`, `ruff check .` ve `git diff --check` başarılı.
- Devir: G020 REVIEW, G021 TODO. Referans adapterını mevcut protokol ve registry üzerinden ekle. Yetenek kapsamı dışındaki adımlar `SKIPPED_UNSUPPORTED_CAPABILITY` gerekçesini kullanabilir.


### G020 inceleme onayı · 2026-12-13

Kullanıcı `79023c41e1c28d8cf5d6b467dc7df38d9705dbc9` teslimini onayladı. G020 `REVIEW → DONE` durumuna geçirildi.

## G021 — Referans SUT adapterı ve gözlem/fault mapping

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `platform/common/adapters/reference.py` ortak adapter protokolünü uygular. Platform hedef kontrolü adapterı `reference` anahtarıyla seçer. Yerel referans portu ve G005 istemcisi kullanılır. Test kontrol token’ı hedefin `auth_env_key` referansından, bu alan boşsa `SUT_REFERENCE_TEST_TOKEN` ortam değişkeninden çözülür. Yetkisiz veya desteklenmeyen test işlemi için ilgili hook çağrılmaz.
- CRUD mutasyonları `run_id` ve korelasyon başlıklarını taşır. State yanıtı primary, cache ve search gözlemlerine dönüştürülür. Örnek gözlem alanları `{"component":"cache","availability":"AVAILABLE","state":"ABSENT","entity_version":null}`. Erişilemeyen bileşen `UNAVAILABLE/UNKNOWN` kalır. Events mapping olay ve teslim kimliklerini ayrı tutar, istenirse korelasyonla filtreler.
- Koşuya özel reset, sıralı/seçili dispatch, HOLD, RELEASE, DROP, DUPLICATE, geçici hata ve RESTORE mevcut referans uçlarına eşlendi. Dispatch ayrıca sunucunun bildirdiği consumer varyantını kabul eder. İkinci adapter ve yürütme motoru G021 kapsamı dışındadır. Migration yok.
- Doğrulama: `pytest -q` kökte 2 geçti. `pytest -q -o pythonpath=<proje> --ds=config.settings.test <proje>` ile platformda 78, referans SUT'ta 75 ve ikinci SUT'ta 9 test geçti. Toplam 164. İlk platform çalıştırması Windows geçici klasörüne erişimde durdu. `--basetemp=.pytest_cache/g021` ile tekrar geçti.
- Gerçek loopback HTTP testi ayrı Django WSGI sürecinde ve üç bellek içi SQLite veritabanında çalıştı. CRUD, yetenek tespiti, olay kimlikleri, HOLD/RELEASE/DUPLICATE/DROP, geçici hata ve başarılı yeniden teslim, v3–v2 ters sıra ve reset doğrulandı. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı.
- Devir: G021 REVIEW, G022 TODO. Referans CRUD mutasyonlarında koşu UUID’sini `run_id` olarak ver.


### G021 inceleme onayı · 2026-12-13

Kullanıcı `d5421a3f6a7fc60d5bfc5e7615a93373caf5a322` teslimini onayladı. G021 `REVIEW → DONE` durumuna geçirildi.


## G022 — İkinci SUT adapterı ve black-box özellik sınırı

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `platform/common/adapters/secondary.py` mevcut `MappedHTTPAdapter` için ikinci SUT varsayılanlarını sağlar. Registry hedefi `secondary` anahtarıyla seçer. `/v2/members/` CRUD yolları, `memberId` ve `accountStatus` eşlemesi hedef ayarlarından özelleştirilebilir. Yazma isteklerindeki `display_name` alanı `fullName` olarak gönderilir.
- Bildirilen yetenekler CREATE, READ, UPDATE ve DELETE. Yalnız dışarıdan görülen primary gözlemi vardır. Silmeden sonraki 404, AVAILABLE/ABSENT üretir. Sürüm kanıtı bulunmadığından `entity_version` boş kalır. Fault, olay izi, reset ve iç bileşen istekleri UNSUPPORTED_CAPABILITY kodu ve SKIPPED_UNSUPPORTED_CAPABILITY gerekçesi taşır.
- `platform/tests/integration/test_secondary_adapter.py`, ayrı süreçte ve bellek içi SQLite ile gerçek yerel HTTP üzerinden hedef kontrolü, CRUD, değişen üye adı ve desteklenmeyen işlemleri doğruladı.
- Doğrulama: `pytest -q` kökte 2 geçti. `pytest -q -o pythonpath=<proje> --ds=config.settings.test <proje>` ile platformda 79, referans SUT'ta 75 ve ikinci SUT'ta 9 test geçti. Platform çalıştırmasında `--basetemp=.pytest_cache/g022` kullanıldı. Toplam 165 geçti. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı. Migration ve bağımlılık değişikliği yok.
- Devir: G022 REVIEW, G023 TODO. İkinci SUT senaryoları için yetenek kümesini dikkate al.


### G022 inceleme onayı · 2026-12-13

Kullanıcı `5e85f7d0260d7337d2046e1eb0dd58fa29766629` teslimini onayladı. G022 `REVIEW → DONE` durumuna geçirildi.


## G023 — LifecyclePolicy ve değiştirilemez revizyon modeli

- Tarih: 2026-12-13. Rol: Platform. Dal: `main`.
- `platform/apps/policies/models.py` içinde `LifecyclePolicy` politika kimliğini, alanını, oluşturan kullanıcıyı ve etkin revizyonu saklar. `PolicyRevision` politika başına benzersiz sürümü, JSON tanımını, SHA-256 özetini, oluşturulma zamanını ve frozen durumunu saklar.
- `services/snapshot.py` içindeki `create_revision`, sıralı anahtarlar ve sabit ayırıcılarla UTF-8 JSON özetini üretir. SQLite yazma kilidini sürümü okumadan önce alır. Yeni sürüm ve etkin revizyon işaretçisi aynı transaction içinde yazılır.
- `policies.0001_initial` uygulandı. SQLite UPDATE tetikleyicisi, model ve toplu ORM güncellemeleri dahil kayıtlı revizyonların yerinde değişmesini engeller. İleride revizyon tablosunu yeniden oluşturan bir SQLite migration olursa tetikleyici de yeniden oluşturulmalıdır.
- `tests/test_policy_revisions.py` önceki revizyonun kimliğini, tanımını ve özetini korumayı, anahtar sırasından bağımsız özeti, ORM güncelleme korumasını ve geçersiz JSON davranışını doğrular.
- Doğrulama: `pytest -q` kökte 2 geçti. `pytest -q -o pythonpath=<proje> --ds=config.settings.test <proje>` ile platformda 83, referans SUT'ta 75 ve ikinci SUT'ta 9 geçti. Platformda `--basetemp=.pytest_cache/g023` kullanıldı. Toplam 169 geçti. Üç Django `check` ve `makemigrations --check --dry-run`, platform `migrate --noinput` ve `migrate --check`, Ruff ve Git diff başarılı.
- Devir: G023 REVIEW, G024 TODO. Kural doğrulaması tamamlandığında yeni tanımı `create_revision` ile kaydet. Geçmiş koşu ilişkisinde etkin işaretçi yerine koşunun kullandığı revizyon kimliğini sakla.


### G023 inceleme onayı · 2026-12-13

Kullanıcı `9136b5db20c9715c16c67bbe420f43f33846cf80` teslimini onayladı. G023 `REVIEW → DONE` durumuna geçirildi.


## G024 — Beş politika kuralı doğrulaması ve DRF/form girişi

- Tarih: 2026-12-13. Rol: Platform. Dal: `main`.
- `platform/apps/policies/services/validation.py` R1–R5 kodlarını, JSON 1.0 ve USER_PROFILE alanlarını, bileşenleri, kural kapsamını, yetenekleri ve süreleri doğrular. Yinelenen kural ve alanlar ile desteklenmeyen değerler reddedilir. `scope` politika bileşenlerinin alt listesidir. `params` desteklenen süre alanlarını taşıyabilir. R1, R4 ve R5 etkinse deadline, R2 etkinse gözlem penceresi gerekir. Süreler negatif olmayan tam sayı milisaniyedir.
- `forms.py` bileşen seçimi, kural kutuları ve süre alanlarından JSON üretir. `serializers.py` JSON girdisini kabul eder. İkisi de ortak doğrulamayı ve `create_revision` kayıt yolunu kullanır. Doğrudan servis çağrısı da doğrulamadan geçer. Migration ve bağımlılık değişikliği yok.
- Örnek JSON: `{"schema_version":"1.0","domain":"USER_PROFILE","components":["primary","cache"],"rules":[{"code":"DELETE_PROPAGATION","enabled":true,"scope":["cache"],"deadline_ms":3000}]}`. 3000 ms yalnız örnek değerdir. Uygun süre test düzeneği ve ölçümlerle belirlenir.
- Doğrulama: Politika paketi 17/17. `pytest -q` kökte 2 geçti. Ayrı ayarlarla `pytest -q -o pythonpath=<proje> --ds=config.settings.test <proje>` platformda 96, referans SUT'ta 75 ve ikinci SUT'ta 9 geçti. Platformda `--basetemp=.pytest_cache/g024` kullanıldı. Toplam 182 geçti. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı.
- Devir: G024 REVIEW, G025 TODO. Form ve serializer, sonraki politika ekranı ve REST görevlerinin kullanabileceği giriş bileşenleridir.


### G024 inceleme onayı · 2026-12-13

Kullanıcı `0c192ad1103ed6c9ca3970f6394dc8f038e7ede8` teslimini onayladı. G024 `REVIEW → DONE` durumuna geçirildi.


## G025 — Senaryo/revizyon ORM ve güvenli DSL doğrulaması

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `platform/apps/scenarios/models.py` içinde `TestScenario` kod, ad, açıklama, öncelik, gerekli mod ve etkin revizyonu saklar. `ScenarioRevision` senaryo başına artan sürüm, JSON tanımı, SHA-256 özeti, frozen durumu ve kayıt zamanı taşır.
- `services/validation.py` teknik belgedeki 14 DSL aksiyonunu ve kabul edilen argümanları doğrular. `CREATE` alias tanımlar. `UPDATE` ve `DELETE` tanımlanmış alias ister. Teslim, gözlem ve bekleme adımlarında tek varlık varsa alias örtüktür. Aksi durumda açık alias gerekir. `RESET` ve `CLEANUP` alias kapsamını temizler. Teslim seçiminde `event_type` ve `consumer` gerekir. Bekleme koşulları sabit adlardır. İsteğe bağlı `timeout_ms` negatif olmayan, `poll_interval_ms` pozitif tam sayı olmalıdır. Doğrulama adım ve alan konumunu hata iletisinde bildirir.
- `services/snapshot.py` G023 yaklaşımıyla doğrulanmış tanımı ve etkin revizyon işaretçisini aynı transaction içinde saklar. SQLite yazma kilidi sürüm ayrılmadan önce alınır. `scenarios.0001_initial` içindeki UPDATE tetikleyicisi revizyonun yerinde değişmesini engeller. İleride tabloyu yeniden oluşturan bir SQLite migration tetikleyiciyi de yeniden oluşturmalıdır.
- Doğrulama: Senaryo paketi 21/21. `pytest -q` kökte 2 geçti. Ayrı ayarlarla `pytest -q -o pythonpath=<proje> --ds=config.settings.test <proje>` platformda 117, referans SUT'ta 75 ve ikinci SUT'ta 9 geçti. Platformda `--basetemp=.pytest_cache/g025` kullanıldı. Toplam 203 geçti. Üç Django `check` ve `makemigrations --check --dry-run`, platform `migrate --noinput` ve `migrate --check`, Ruff ve Git diff başarılı.
- Devir: G025 REVIEW, G026 TODO. Katalog kayıtları tanımlarını `create_revision` ile kaydedebilir. Hedef yetenekleriyle uyumluluk ve çalıştırma sırası G027 ve sonraki görevlere aittir.


### G025 inceleme onayı · 2026-12-13

Kullanıcı `a55c011c07a49a15e4300884a5c501b0132d9332` teslimini onayladı. G025 `REVIEW → DONE` durumuna geçirildi.


## G026 — T01–T16 katalog seed ve bağımsız beklenen sonuç manifesti

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `scenario_catalog/T01.json`–`T16.json` tanımları Ürün Ana Kapsam V4 ve Django Teknik Mimari V2 matrisine göre hazırlandı. P1 senaryoları T06, T11, T13 ve T15, kalan 12 senaryo P0. Her tanım aksiyon, parametre, yetenek ve dondurulmuş JSON içine alınan politika içerir. T16 yalnız black-box CREATE/READ/DELETE ister.
- `docs/experiments/ground_truth.json` beklenen karar sırasını ve kanıtı bağımsız olarak tanımlar. T08 aynı v2 hold, v3 delete ve v2 release akışında sağlıklı PASS ve kusurlu FAIL beklentisini korur. Manifest yürütme sonucu içermez ve katalog yükleyicisi manifesti okumaz.
- `scenarios/services/catalog.py` ve `load_scenario_catalog` komutu mevcut DSL ve politika doğrulamasını kullanarak tüm kataloğu tek transaction içinde yükler. Değişmeyen tanım etkin revizyonu korur. Değişen tanım eskiyi koruyup yeni revizyon oluşturur.
- Windows komutu `.\.venv\Scripts\python.exe platform/manage.py load_scenario_catalog`. İlk yerel yükleme 16 yeni revizyon oluşturdu. T11 tanımı güncellendikten sonraki yükleme 1 yeni revizyon, hemen sonraki tekrar 0 yeni revizyon üretti. İzole pytest veritabanında temiz yükleme 16, aynı dosyalarla tekrar 0 yeni revizyon üretti.
- Doğrulama: Senaryo paketi 24/24. `pytest -q` kökte 2 geçti. Ayrı Django ayarlarıyla platformda 120, referans SUT'ta 75 ve ikinci SUT'ta 9 geçti. Platformda `--basetemp=.pytest_cache/g026` kullanıldı. Toplam 206 geçti. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı. Yeni migration yok.
- Devir: G026 REVIEW, G027 TODO. DSL'de varyantın `step` alanı 1 tabanlıdır. Teslim seçimi `entity_version` ile sabitlenebilir. `hold_ms` tutmanın başlangıcına, `window_ms` gözlem penceresine aittir. T05/T06/T07/T13'te zaman aşımı kanıt toplama ve değerlendirme öncesindeki beklenen kontrol noktasıdır. T11 kusurlu duplicate ve T14 gözlem bağlantı hatası fixture'ları katalogda deklaratiftir. Bunların yürütme bağlantıları ileriki görevlere aittir.


### G026 inceleme onayı · 2026-12-13

Kullanıcı `2975886d07af59d4fe60d2c30ea1c492381197bf` teslimini onayladı. G026 `REVIEW → DONE` durumuna geçirildi.


## G027 — Senaryo planlama ve capability kontrolü

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `platform/apps/scenarios/services/planning.py` doğrulanmış DSL adımlarını sırayla kopyalar, örtük alias ve teslim sürümü seçimlerini çözer, seçili fixture'ı ilgili adıma bağlar. Geçersiz alias yaşam döngüsü, eksik önceki olay, belirsiz teslim seçimi, gerekli önceki teslim durumu ve değerlendirme öncesi gözlem adımı eksikliği hata üretir.
- `services/capabilities.py` açık gereksinimleri, adımlardan çıkan gereksinimleri ve değerlendirilen etkin politika kurallarının yeteneklerini birleştirir. Mod veya yetenek uyumsuzluğunda `SKIPPED_UNSUPPORTED_CAPABILITY` ve varsa eksik yetenek listesi döner. Keşif bilgisi yoksa `BLOCKED / TARGET_CAPABILITIES_UNAVAILABLE` döner. Bunlar ürün verdict'i değildir.
- T08 referans hedefinde READY, ikinci hedefte SKIPPED. T16 ikinci hedefte READY. Mevcut 16 katalog senaryosunun her biri uygun hedef için sembolik plan üretti. Planlayıcı HTTP çağrısı yapmaz. Çağıran taraf seçili hedefin modunu ve doğrulanmış `CapabilitySet` bilgisini verir. Plan READY olduğunda çalışma zamanı gözlemleri ve fixture uygulaması yürütme görevlerinin sorumluluğundadır.
- Doğrulama: Senaryo paketi 34/34. `pytest -q` kökte 2 geçti. Ayrı Django ayarlarıyla platformda 130, referans SUT'ta 75 ve ikinci SUT'ta 9 geçti. Platformda `--basetemp=.pytest_cache/g027` kullanıldı. Toplam 216 geçti. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı. Migration ve bağımlılık değişikliği yok.
- Devir: G027 REVIEW, G028 TODO. API, yetenek eksikliği ile yetenek keşfinin kullanılamamasını ayrı sonuçlar olarak gösterebilir.


### G027 inceleme onayı · 2026-12-13

Kullanıcı `1c1ced27b3021e6cd86dafc782dd2f500282d22f` teslimini onayladı. G027 `REVIEW → DONE` durumuna geçirildi.


## G028 — Platform REST katalog/hedef/politika ortak sözleşmeleri

- Tarih: 2026-12-13. Rol: Platform. Dal: `main`.
- Hedef uçları `GET/POST /api/v1/targets/`, `GET/PATCH /api/v1/targets/<id>/` ve `POST /api/v1/targets/<id>/check/` mevcut servisleri kullanır. Kontrol sonucu capability snapshot olarak saklanır. Hedef listesi artık ortak DRF sayfalama biçimini döndürür. Örnek boş sayfa `{"count":0,"next":null,"previous":null,"results":[]}`.
- Politikalar `GET/POST /api/v1/policies/` üzerinden kullanıcıya kapsamlanır. Oluşturmada isteğe bağlı `definition_json` aynı işlemde ilk revizyonu ekler. `POST /api/v1/policies/<id>/revisions/` mevcut doğrulayıcı ve snapshot servisi üzerinden yeni frozen revizyon oluşturur.
- Oturum gerektiren `GET /api/v1/scenarios/` ve `GET /api/v1/scenarios/<id>/` katalog ve etkin revizyonu okur. Ayrıntı isteğinde `?target_id=<id>&variant=faulty` ile kullanıcının hedefinin güncel snapshot'ı üzerinden G027 uyumluluk kontrolü yapılabilir. Uyumsuzluk `422 / SKIPPED_UNSUPPORTED_CAPABILITY` ve eksik yetenek ayrıntıları, güncel snapshot eksikliği `503 / TARGET_CAPABILITIES_UNAVAILABLE` döndürür. Geçersiz kaynak kimlikleri ortak JSON 404 biçimindedir.
- Doğrulama: Hedef ve API paketi son çalıştırmada 29/29. İlk çalıştırmada eski hedef liste testi dizi beklediği için durdu. Test ortak sayfalama sözleşmesine uyarlandı. Tam regresyonda kök 2, platform 134, referans SUT 75, ikinci SUT 9 geçti. Toplam 220. Platformda `pytest -q --basetemp=.pytest_cache/g028 -o pythonpath=platform --ds=config.settings.test platform` kullanıldı. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff, Git diff başarılı. Migration ve bağımlılık değişikliği yok.
- Devir: G028 REVIEW, G029 TODO. API istemcileri listelerde `results` alanını, hata yanıtlarında `error.code`, `error.details` ve `request_id` alanlarını kullanabilir.


### G028 inceleme onayı · 2026-12-13

Kullanıcı `359831990140f1e8f28d063b46e57886d21a1d06` teslimini onayladı. G028 `REVIEW → DONE` durumuna geçirildi.


## G029 — Test yürütme modelleri

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `platform/apps/executions/models.py` içinde TestRun, RunStep, Observation, FaultAction ve RunLease eklendi. TestRun hedef, isteyen kullanıcı, senaryo ve politika revizyonu ilişkilerini korur. Hedef yapılandırması, yetenekler, politika ve senaryo JSON kopyaları, seed, varyant ve süre bütçesi koşu oluşturulurken verilir.
- `execution_state` ve `test_outcome` ayrı alanlardır. Test sonucu başlangıçta boştur ve yürütme ERROR durumuna geçtiğinde kendiliğinden FAIL olmaz. Adım sırası koşu başına benzersizdir. Gözlemler isteğe bağlı bir adıma bağlanır. Model doğrulaması adım ile koşunun eşleşmesini kontrol eder. SQLite UNAVAILABLE gözleminin UNKNOWN durumunda kalmasını zorunlu kılar. Her koşunun bir lease kaydı olabilir ve bitişi başlangıcından sonra olmalıdır.
- `executions.0001_initial` yerel veritabanına uygulandı. SQLite tetikleyicisi, kayıtlı koşunun sabit yapılandırma alanlarının değiştirilmesini engeller ve çalışma durumu güncellemelerine izin verir. İleride tabloyu yeniden oluşturan bir SQLite migration tetikleyiciyi yeniden oluşturmalıdır.
- Model testleri 4/4. İlk çalıştırmada beklenen ikinci lease hatasından sonra Django nesnesindeki ters ilişki önbelleği testte güncellendi. Tam regresyonda kök 2, platform 138, referans SUT 75 ve ikinci SUT 9 geçti. Toplam 224. Platformda `pytest -q --basetemp=.pytest_cache/g029 -o pythonpath=platform --ds=config.settings.test platform` kullanıldı. Üç Django `check` ve `makemigrations --check --dry-run`, platform `migrate --noinput` ve `migrate --check`, Ruff ve Git diff başarılı.
- Devir: G029 REVIEW, G030 TODO. Oluşturma servisi JSON snapshot'larına yalnız temizlenmiş veri ve hedef için ortam değişkeni referansı koymalıdır. Token değerleri snapshot'a ait değildir. Adım giriş/çıkışları ve fault JSON'ları için redaksiyon, planın yürütüldüğü ilgili servislerde yapılır.


### G029 inceleme onayı · 2026-12-13

Kullanıcı `dda3f86d966922bfbdf4f8f20feabe83d4deadcb` teslimini onayladı. G029 `REVIEW → DONE` durumuna geçirildi.


## G030 — Koşu başlatma DRF API, frozen snapshot ve plan kontrolü

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `POST /api/v1/runs/` hedef UUID’si, senaryo kodu, mevcut politika revizyonunun tamsayı kimliği, isteğe bağlı varyant ve 64 bit seed kabul eder. Oturum ve CSRF kontrolleri korunur. Hedef ve politika revizyonu kullanıcıya kapsamlanır.
- G027 planlayıcısı güncel hedef snapshot’ı ve istekle seçilen politika üzerinden çalışır. Geçersiz plan 400, bulunamayan veya kullanıcıya ait olmayan kaynak 404, yetenek uyumsuzluğu 422, güncel yetenek bilgisi eksikliği 503 döndürür.
- `executions/services/run_service.py` hedef yapılandırmasını, normalize yetenekleri, seçilen politika ve senaryo revizyonlarını ve varyantı dondurur. Koşu ve PENDING adımlar tek transaction içinde yazılır. Varyant seçiminde katalog adı saklanır. T08 için belgede gösterilen `faulty_stale_update` girdisi `faulty` olarak çözümlenir. Başlangıç süre bütçesi 60000 ms olarak sabitlenir. Token yerine ortam değişkeni adı saklanır.
- 202 örneği `{"run_id":"<uuid>","execution_state":"QUEUED","status_url":"/api/v1/runs/<uuid>/status/"}`. Status URL'si teknik sözleşmeden gelir ve durum endpointi sonraki göreve aittir. Başlatma isteği hedefe HTTP çağrısı yapmaz.
- Doğrulama: Yürütme ve API odaklı paket 19/19. Kök 2, platform 149, referans SUT 75, ikinci SUT 9 olmak üzere toplam 235 pytest geçti. Platformda `pytest -q --basetemp=.pytest_cache/g030 -o pythonpath=platform --ds=config.settings.test platform` çalıştırıldı. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı. Migration veya bağımlılık değişikliği yok.
- Devir: G030 REVIEW, G031 TODO. Kuyruk `TestRun.execution_state=QUEUED` ve sıralı PENDING `RunStep` kayıtlarından oluşur. Modelin başlangıç lease'i yoktur.


### G030 inceleme onayı · 2026-12-13

Kullanıcı `fd7a02281ef825eb371afd1e55dfd471cd170e09` teslimini onayladı. G030 `REVIEW → DONE` durumuna geçirildi.


## G031 — Tek worker, lease, hedef kilidi ve toparlama

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `executions/services/scheduler.py` SQLite yazma kilidini kuyruk okunmadan önce alır. En eski QUEUED koşu aynı transaction içinde PREPARING yapılır ve 30 saniyelik lease alır. Aktif koşu veya canlı lease varken ikinci koşu alınmaz. Süresi dolan aktif koşu ERROR / WORKER_LEASE_EXPIRED olarak sonlanır ve otomatik yeniden oynatılmaz.
- `run_test_worker` yönetim komutu, dosya tabanlı SQLite için işletim sistemi kilidiyle ikinci worker sürecini reddeder. `--once` tek kuyruk kontrolü yapar. Bu aşamada alınan koşu ERROR / EXECUTION_NOT_IMPLEMENTED ile kapanır. Adımlar PENDING kalır ve Oracle sonucu yazılmaz.
- `scripts/local.py start --worker` worker'ı üç servisin ortak süreç denetimine ekler. README başlatma ve durdurma komutlarıyla güncellendi. İlk izole Windows smoke çalıştırmasında CP1254 çıktı akışı Unicode sağlık okunu yazamadı. Çıktı ASCII okla düzeltildi. Tekrarında üç servis HTTP 200 verdi, worker aynı anda çalıştı ve denetleyici dört süreci de durdurdu.
- Ayrı Windows süreçleri ve geçici SQLite dosyasıyla ikinci worker reddedildi. İlk süreç durdurulduktan sonra yeni worker kilidi aldı. Eşzamanlı ORM testi aynı hedefe ait iki kuyruk kaydından yalnız birinin lease aldığını doğruladı. Worker komut testi PREPARING ve ERROR loglarını doğruladı.
- Doğrulama: Yürütme paketi 19/19. Kök pytest 2, platform 153, referans SUT 75, ikinci SUT 9 olmak üzere toplam 239 geçti. Platformda `pytest -q --basetemp=.pytest_cache/g031 -o pythonpath=platform --ds=config.settings.test platform` çalıştırıldı. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı. Migration ve bağımlılık değişikliği yok.
- Devir: G031 REVIEW, G032 TODO. Orkestratör lease alındıktan sonra transaction dışında çağrılmalıdır. Uzun yürütmeler bağlandığında lease yenileme ve bitişte lease sahibinin denetlenmesi gerekir.


### G031 inceleme onayı · 2026-12-13

Kullanıcı `508277ac76f4ad714e7bc6fbafe0ba9b70714f6a` teslimini onayladı. G031 `REVIEW → DONE` durumuna geçirildi.


## G032 — Orchestrator ve temel test adımları

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `executions/services/orchestrator.py` worker'a bağlandı. Sabit hedef yapılandırmasından G005 istemcisi ve mevcut adapter seçilir. RESET, CREATE, READ, UPDATE, DELETE ve tek seferlik OBSERVE, kaydedilen sırada ve dış HTTP için DB transaction'ı açık olmadan yürütülür.
- `services/step_handlers.py` alias'ları adapterdan gelen EntityRef ile çözümleyip günceller. Adımlar correlation ID, başlama/bitiş, durum, hata ve normalize sonuç bilgilerini saklar. Mutasyon korelasyonları referans olay geçmişinde doğrulandı. Okuma ve gözlem, Observation tablosunda saklanır. Gözlem zaman aşımı UNAVAILABLE/UNKNOWN olarak kaydedilir ve koşu ERROR olur. Ürün sonucu boş kalır.
- Adım başlangıç ve bitiş kayıtlarında geçerli worker lease'i denetlenip yenilenir. İşlem yeniden oynatılmaz. Henüz uygulanmamış aksiyon, fixture, gözlem penceresi ve EVALUATE ön kontrolde tespit edilir. İlk desteklenmeyen adım SKIPPED, koşu ERROR olarak kaydedilir ve hedef çağrısı yapılmaz. Başarıyla tamamlanan temel plan COMPLETED olur ve Oracle sonucu boş kalır.
- Gerçek loopback HTTP testi ayrı referans Django sürecinde izole SQLite ile RESET → CREATE → READ → UPDATE → DELETE → OBSERVE akışını worker üzerinden çalıştırdı. Sürümler 1/2/3, gözlemler ACTIVE v1 ve DELETED v3, üç olay ve altı teslim kaydındaki korelasyonlar doğrulandı.
- Doğrulama: Yürütme paketi 20/20, yürütme ve referans HTTP odaklı paket 27/27. Regresyonda kök 2, platform 155, referans SUT 75 ve ikinci SUT 9 olmak üzere toplam 241 pytest geçti. Platformda `pytest -q --basetemp=.pytest_cache/g032 -o pythonpath=platform --ds=config.settings.test platform` kullanıldı. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı. Migration ve bağımlılık değişikliği yok.
- Devir: G032 REVIEW, G033 TODO. Fault handler'ları, poll/deadline ve LIFE-Oracle ilgili görevlerde devreye girene kadar bunları içeren katalog planları ön kontrolde durur. Başarılı temel planın COMPLETED durumu bir ürün PASS kararı değildir.


### G032 inceleme onayı · 2026-12-13

Kullanıcı `1cd27413c73e7de1afadb418010a43e511d17707` teslimini onayladı. G032 `REVIEW → DONE` durumuna geçirildi.


## G033 — Fault ve sequence adımları

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- Worker, mevcut adapter ve testcontrol üzerinden HOLD, RELEASE, DROP, DUPLICATE, seçili DISPATCH, SET_FAILURE ve RESTORE_PROCESSING işlemlerini yürütür. REORDER, sürüm seçen DISPATCH adımlarının sırasıyla tanımlanır. Planlayıcı önceki olay ve teslim durumunu denetler. DISPATCH için isteğe bağlı `delivery: duplicate` ve `expected_state: FAILED` desteklenir.
- `executions/services/faults.py`, seçimi koşu, alias varlığı, olay türü, sürüm ve consumer üzerinden çözer. ACK, seçilmiş olay ve teslim kimlikleriyle karşılaştırılır ve işlem sonucu FaultAction ile adım çıktısına yazılır. Beklenen geçici tüketici hatası teslim kaydında FAILED olarak kalır. Beklenen hatanın doğru gözlenmesi adımın teknik olarak tamamlanmasına izin verir.
- Worker, black-box modunda fault planını hedefe bağlanmadan atlar. Instrumented hedef için kaydedilmiş ve güncel yetenekler birlikte kontrol edilir. Eksik yetenekte adım ve FaultAction SKIPPED, gerekçe SKIPPED_UNSUPPORTED_CAPABILITY olur. Ürün sonucu boş kalır.
- T08 kataloğunda v1 ve v3 projection teslimleri ve bekletilmiş v2 için açık DISPATCH adımları eklendi. Kusurlu varyant v2 DISPATCH adımına bağlanır. Gerçek referans HTTP testinde T08'in olay sırası tek seferlik gözlemlerle çalıştırıldı. Sağlıklı sonuç DELETED/v3, kusurlu sonuç ACTIVE/v2. Tam katalog planındaki WAIT_UNTIL, gözlem penceresi, EVALUATE ve CLEANUP sonraki görevlere aittir. Katalog değişikliği yeniden yüklendiğinde yeni T08 revizyonu oluşur, önceki revizyonlar korunur.
- Doğrulama: Odaklı paket 67 geçti. Gerçek HTTP testleri DROP, farklı teslim kimliğiyle DUPLICATE, geçici FAILED, RESTORE ve yeniden başarılı teslimi doğruladı. Negatif testler black-box/eksik yetenek ve eşleşmeyen ACK davranışını doğruladı. Tam regresyonda kök 2, platform 161, referans SUT 75 ve ikinci SUT 9 olmak üzere toplam 247 pytest geçti. Platformda `pytest -q --basetemp=.pytest_cache/g033 -o pythonpath=platform --ds=config.settings.test platform` kullanıldı. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı.
- Devir: G033 REVIEW, G034 TODO. Süreli HOLD ve gözlem pencereleri henüz yürütülmez. Oracle kararı üretilmez. Migration veya bağımlılık değişikliği yok.


### G033 inceleme onayı · 2026-12-13

Kullanıcı `4e5c10511ef2b88416ed2c05f610aff1ed5a40a5` teslimini onayladı. G033 `REVIEW → DONE` durumuna geçirildi.


## G034 — Polling, gözlem penceresi ve deadline

- Tarih: 2026-12-13. Rol: Motor. Dal: `main`.
- `executions/services/poller.py` ve `observation.py` WAIT_UNTIL, süreli OBSERVE ve tek okumaları ortak gözlem yoluna bağlar. Zaman hesabı G005 monotonic yardımcılarıyla yapılır. Gözlem UTC zaman damgasını ve koşu başlangıcından bu yana geçen monotonic milisaniyeyi saklar. Her örnek lease kontrolü altında adım sürerken yazılır.
- Senaryo timeout'u örnekleme üst sınırıdır. İlgili politika deadline'ı, mutasyon veya restore onayından başlayan ayrı bir sınırdır. İkisi farklıysa gecikmiş örnek kanıt olarak saklanır ve zamanında yakınsama sayılmaz. Çıktı MATCHED, MATCHED_AFTER_DEADLINE, DEADLINE_EXCEEDED, OBSERVATION_UNAVAILABLE veya WINDOW_ELAPSED olabilir. Bu değerler ürün kararları değildir.
- Senaryo poll aralığı ve OBSERVE penceresi uygulanır. Politika gözlem penceresi daha kısaysa örnekleme o süreyle sınırlanır. Örnekleme adım başına 256 deneme ve koşunun toplam bütçesiyle sınırlıdır. Bütçe bittiğinde yeni HTTP isteği gönderilmez. G005 istemcisi HTTPX faz timeout'larını kalan süreye indirir. Senkron çağrının dönüşü ayrıca kontrol edilir, geç yanıt zamanında kabul edilmez.
- Süreli RELEASE, HOLD onayından sonra istenen süre dolana veya koşu bütçesi bitene kadar bekler. Bekleme ve polling sırasında lease yenilenir. Timeout gözlemi UNAVAILABLE/UNKNOWN kaydedilir ve ABSENT sayılmaz. Oracle ve cleanup sonraki görevlerdedir.
- Doğrulama: Odaklı yürütme ve referans HTTP paketi 42/42. Sahte saat testleri zamanında/geç eşleşme, geç gelen yanıt, deadline aşımı, timeout, pencere, koşu bütçesi ve deneme sınırını doğruladı. Gerçek referans HTTP testleri süreli RELEASE ile iki yakınsama sonucunu ve T08'in bekleme/gözlem penceresini doğruladı.
- Tam regresyonda kök 2, platform 170, referans SUT 75 ve ikinci SUT 9 olmak üzere toplam 256 pytest geçti. Platformda `pytest -q --basetemp=.pytest_cache/g034 -o pythonpath=platform --ds=config.settings.test platform` kullanıldı. Üç Django `check` ve `makemigrations --check --dry-run`, Ruff ve Git diff başarılı. Migration ve bağımlılık değişikliği yok.
- Devir: G034 REVIEW, G035 TODO. Adımın tamamlanması gözlem sürecinin sonuçlandığını gösterir. Oracle değerlendirmesi, daha sonra kalıcı gözlemler ve zaman bilgilerini kullanmalıdır.


### G034 inceleme onayı · 2026-12-13

Kullanıcı `a569c4c8172aadc3898dee943b7ec7878f11e416` teslimini onayladı. G034 `REVIEW → DONE` durumuna geçirildi.


## G035 — Cleanup, cancel, retry ve ekip devri

- Dal: `main`. `POST /api/v1/runs/<id>/cancel/` kuyruktaki koşuyu hemen iptal eder. Çalışan koşuda istek kaydedilir ve worker, sürmekte olan çağrıdan sonraki güvenli noktada durur. `GET /api/v1/runs/<id>/status/` durum, ilerleme ve temizlik özeti sunar. Her iki uç kullanıcıya kapsamlanır ve mevcut oturum/CSRF kurallarını kullanır.
- Worker koşuyu tamamladığında, hata aldığında veya iptal ettiğinde temizliği ayrı bütçeyle yürütür. Referans hedefte normalize olay izi reset öncesi saklanır ve yalnız koşu UUID’si resetlenir. Black-box hedefte yalnız başarılı CREATE yanıtıyla doğrulanan kimlikler okunur ve temizlenir. Belirsiz DELETE sonucu GET ile doğrulanır. CREATE/DELETE otomatik yinelenmez. Geçici bağlantı hatasında idempotent GET ve koşuya özel reset bir kez yeniden denenebilir.
- Temizlik sonucu yürütme durumundan ve ürün kararından ayrı saklanır. Gözlem ve kanıt kayıtları korunur. Doğrulanamayan temizlik veya CREATE başlamışken lease kaybı aynı hedefi ve origin’i bloke eder. Kaybedilen lease’in koşusu otomatik tekrar yürütülmez. Karantinanın otomatik kaldırılması ve yeni-run replay ileriki kapsamdadır.
- `executions.0002_cancel_and_cleanup_result` geliştirici veritabanına uygulandı. README güncellendi. `HANDOVER.md` kaynak bağlantıları, kurulum komutları ve G036 devir noktası doğrulandı.

- Doğrulama: Odaklı paket 53 geçti. Tam regresyonda kök 2, platform 177, referans SUT 75 ve ikinci SUT 9 olmak üzere 263 pytest geçti. Windows geçici klasör erişimi kısıtlı olduğundan platform için `pytest -q --basetemp=.pytest_cache/g035-final -o pythonpath=platform --ds=config.settings.test platform` kullanıldı. Üç Django `check` ve `makemigrations --check --dry-run`, platform `migrate --noinput` ve `migrate --check`, Ruff ve Git diff kontrolleri başarılı.
- Devir: G035 REVIEW, G036 TODO. Yeni ekip üyesi başlangıç için `HANDOVER.md` dosyasını kullanabilir.

## GitHub ekip paylaşımı · 2026-12-14

Kullanıcı mevcut yerel proje geçmişinin GitHub üzerinden paylaşılmasını istedi. macOS klonlama, kurulum ve test komutları HANDOVER.md dosyasına eklendi. Ekip her görevde TASKS.md durumunu ve PROGRESS.md kaydını kodla birlikte paylaşır. G035 incelemede ve G036 sıradadır.

### G035 kapsamlı devralma denetimi onayı · 2026-12-15

Kullanıcı, kapsamlı devralma denetiminin ardından G035'i resmî olarak onayladı. G035 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `dddd5ec930969a9326715fa395df8b6c964c0216` olarak görev panosuna eklendi.

Önceki denetim oturumunda elde edilmiş, bu onay oturumunda yeniden çalıştırılmamış doğrulama kanıtı: toplam 263 pytest başarılı (kök 2, platform 177, referans SUT 75, ikinci SUT 9); G035 hedefli paket 29 başarılı; seçilmiş gerçek HTTP worker/T08 entegrasyon kontrolleri 3 başarılı. Üç Django `check`, migration-drift (`makemigrations --check --dry-run`) ve Ruff kontrolleri başarılıydı. Bu kayıt önceki denetimin gerçek sonucudur; bu oturumda yeniden test sonucu olarak yorumlanmamalıdır.

Devir: 35 görev DONE, G036 TODO ve G037–G061 TODO. G036 yalnız saf LIFE-Oracle verdict/aggregation çekirdeği kapsamıyla ele alınacaktır.

## G036 — LIFE-Oracle saf çekirdek, verdict modelleri ve aggregation

- Tarih: 2026-12-15. Rol: Motor. Dal: `main`.
- `platform/apps/evaluations/oracle/` altında yalnız saf Python `RunVerdict` değer nesnesi ve `aggregate_rule_verdicts()` eklendi. Çekirdek Django ORM, HTTP, adapter, worker, SUT veritabanı, scenario katalogu ve `ground_truth.json` okumaz. Mevcut ortak `RuleVerdict` ve `VerdictStatus` sözleşmeleri aynen kullanılır; model, migration veya bağımlılık eklenmedi.
- Aggregation önceliği teknik mimarinin LIFE-Oracle karar ilkelerine göre `FAIL → INCONCLUSIVE → PENDING → PASS → SKIPPED`dir. Bir FAIL ihlali belirler; ihlal yokken zorunlu kanıtın eksikliği INCONCLUSIVE; aksi halde açık izinli pencere PENDING olur. SKIPPED uygulanamaz kuraldır; tüm uygulanabilir kurallar PASS ise sonuç PASS, tümü SKIPPED ise SKIPPED olur. Boş koleksiyon yeterli kural kanıtı taşımadığından INCONCLUSIVE / `NO_RULE_VERDICTS` verir. Sıra sonucu değiştirmez.
- Execution state aggregation girdisi değildir; bu nedenle worker ERROR/CANCELLED veya cleanup sonucu otomatik ürün FAIL'ine çevrilmez. G041, kalıcı kural değerlendirmelerini ve worker EVALUATING entegrasyonunu ekleyecektir; G037–G040 somut R1–R5 kural fonksiyonlarını ekleyecektir.
- Testler: yeni saf Oracle paketi 14/14 geçti. PASS/FAIL/PENDING/INCONCLUSIVE/SKIPPED, karışık öncelikler, boş koleksiyon, yalnız SKIPPED, PASS+SKIPPED, sıralama bağımsızlığı, determinism ve execution state'in API dışında tutulması doğrulandı.
- Regresyon ve kalite: ilk tam çağrıda kök 2 geçti; platformda 189 geçti, iki T08 pencere testi başarısız oldu; çağrı bu noktada durduğu için SUT paketleri ayrı çalıştırıldı. Hedefli tekrarında faulty T08 geçti, healthy T08 `WINDOW_ELAPSED` yerine `OBSERVATION_UNAVAILABLE` ile yeniden başarısız oldu. Bu, G036'nın dokunmadığı `executions/services/poller.py` / gerçek WSGI gözlem yolundadır ve bu görevde düzeltilmedi. Bu iki test dışarıda bırakıldığında platform 189 geçti (2 deselected); referans SUT 75 ve ikinci SUT 9 geçti. Üç Django `check`, `makemigrations --check --dry-run`, `migrate --check`, Ruff ve `git diff --check` başarılı. Yeni migration veya bağımlılık yok.
- Devir: G036 REVIEW, G037 TODO. G036'nin saf çekirdek kabul kriterleri karşılandı; G037 yalnız G036 inceleme onayından sonra ele alınmalıdır.

### G036 hedefli T08 gözlem penceresi düzeltmesi · 2026-12-15

G036 teslimi sonrasında görülen T08 healthy/faulty gerçek HTTP testleri hedefli incelendi. Kök neden, `capture_observations()` içinde gözlem penceresinin son anında istemci deadline'ı nedeniyle oluşan `TIMEOUT`un gerçek hedef erişimsizliği gibi `UNAVAILABLE/UNKNOWN` gözlemi olarak kaydedilmesiydi. Böylece önceki başarılı gözlemlere rağmen pencere sonucu yanlışlıkla `OBSERVATION_UNAVAILABLE` oluyordu.

`platform/apps/executions/services/observation.py` yalnız timeout döndükten sonra gözlem deadline'ının gerçekten dolduğunu doğrulayınca bu yarım kalmış örneği bırakacak şekilde güncellendi. Pencere içindeki gerçek bağlantı/transport timeoutları mevcut `OBSERVATION_UNAVAILABLE` davranışını korur; ürün kuralı, poll deadline'ı veya T08 kabul kriteri gevşetilmedi.

Doğrulama: deadline-sınırı birim paketi 8/8, gerçek HTTP T08 healthy/faulty varyantları 2/2 ve tam platform regresyonu 192/192 geçti. Hedefli Ruff ve `git diff --check` başarılı; migration veya bağımlılık değişikliği yok. G036 `REVIEW`, G037 `TODO` olarak kaldı.

### G036 inceleme onayı · 2026-12-15

Kullanıcı G036 LIFE-Oracle çekirdeği ve T08 deadline-sınırı düzeltmesini onayladı. G036 `REVIEW → DONE` durumuna geçirildi; teslim commit'i `60da0b20947f9549c44313c0f04bdd3e9c98b68e`, takip eden hedefli T08 düzeltme commit'i `94bcca43b7471a2910b93873608ee1dbac00c787`dir.

Devir: G037 TODO olarak başlatıldı. G037 yalnız R1 DELETE_PROPAGATION ve R4 CONVERGENCE_DEADLINE saf Oracle kurallarını kapsar.

## G037 — R1 DELETE_PROPAGATION ve R4 CONVERGENCE_DEADLINE

- Tarih: 2026-12-15. Rol: Motor. Dal: `main`.
- `platform/apps/evaluations/oracle/delete_propagation.py`, delete kanıtı, rule scope, per-component gözlemler ve frozen policy deadline'ı üzerinden R1 kararını üretir. Her scoped component için deadline içinde `DELETED` veya `ABSENT` PASS kanıtıdır; deadline sonrasında erişilebilir `ACTIVE` FAIL kanıtıdır. Deadline içindeki erişilebilir aktif görünüm PENDING, eksik delete/gözlem veya UNAVAILABLE/UNKNOWN kanıtı INCONCLUSIVE olur. Disabled veya bilinen eksik capability SKIPPED üretir.
- `platform/apps/evaluations/oracle/convergence.py`, update kanıtı ve beklenen sürümü kullanarak R4 kararını üretir. Her scoped component'in deadline içinde `ACTIVE` ve beklenen veya daha yeni sürümde görünmesi PASS'tir. Eski veya hedef sürümün yalnız deadline sonrasında gözlenmesi FAIL'tir; süre içindeki eski sürüm PENDING'tir. Beklenen sürüm, gözlem veya erişilebilirlik kanıtı eksikse INCONCLUSIVE; disabled/eksik capability SKIPPED olur.
- Her iki fonksiyon yalnız existing `RuleVerdict`, `VerdictStatus`, `NormalizedObservation` ve frozen policy JSON girdilerini kullanır. ORM, HTTP, worker, ground truth veya senaryo kimliği kullanmaz. Rule-level FAIL/PENDING/INCONCLUSIVE/SKIPPED çıktıları G036 aggregation sözleşmesini değiştirmez. R2, R3, R5, persistence ve worker EVALUATING entegrasyonu kapsam dışı bırakıldı.
- Testler: `platform/tests/unit/test_oracle_rules.py` ile R1/R4 PASS, FAIL, PENDING, INCONCLUSIVE, SKIPPED; deadline sınırları, `ABSENT`/`UNAVAILABLE`/`UNKNOWN` ayrımı, missing version, capability ve deterministik evidence ref dalları doğrulandı. Yeni G037 paketi 22, G036+G037 Oracle paketi 36 test geçti.
- Tam regresyon: kök 2, platform 214, referans SUT 75, ikinci SUT 9; toplam 300 pytest geçti. Üç Django `check`, `makemigrations --check --dry-run`, `migrate --check`, Ruff ve `git diff --check` başarılı. Migration veya bağımlılık değişikliği yok.
- Devir: G037 REVIEW, G038 TODO. G038 yalnız R2 NO_RESURRECTION ve silme sonrası gözlem penceresini ele almalıdır.

### G037 inceleme onayı · 2026-12-15

Kullanıcı G037 R1 DELETE_PROPAGATION ve R4 CONVERGENCE_DEADLINE teslimini onayladı. G037 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `f4bfa97e673e33fc43d09193e4e4fffd9c1794a3` olarak görev panosuna eklendi.

Devir: G038 TODO olarak başlatıldı. G038 yalnız R2 NO_RESURRECTION ve silme sonrası gözlem penceresi saf Oracle değerlendirmesini kapsar.

## G038 — R2 NO_RESURRECTION ve silme sonrası gözlem penceresi

- Tarih: 2026-12-15. Rol: Motor. Dal: `main`.
- `platform/apps/evaluations/oracle/no_resurrection.py` eklendi. Kural, delete zaman kanıtından sonra her scoped component için gerçek `DELETED` veya `ABSENT` gözlemini önkoşul kabul eder; tek başına delete cevabı veya delete zamanı yeterli değildir. Her bileşen için pencere bu ilk doğrulanmış silinme gözleminden başlar.
- Doğrulanmış silinmeden sonra erişilebilir herhangi `ACTIVE` gözlem R2 FAIL / `ACTIVE_AFTER_VERIFIED_DELETION` üretir; sürüm varsa bu kanıt evidence ref'leriyle birlikte korunur. T08'in `DELETED v3 → ACTIVE v2` dizisi bu nedenle FAIL olur. Pencere tamamlanınca takipte ACTIVE yoksa PASS; pencere sürüyorsa PENDING; eksik silinme/takip, UNAVAILABLE veya UNKNOWN takip gözlemi INCONCLUSIVE; disabled ya da capability eksiği SKIPPED olur.
- Oracle yalnız existing `RuleVerdict`, `VerdictStatus`, `NormalizedObservation` ve frozen policy JSON kullanır. R1/R4 davranışı, aggregation, persistence, worker, ground truth ve R3 kapsamı değiştirilmedi.
- Testler: `platform/tests/unit/test_no_resurrection.py` T08 v3→v2 FAIL, çok bileşenli PASS, PENDING pencere, ACTIVE'nin silinme öncesinde olması, eksik delete/takip, UNAVAILABLE, UNKNOWN, SKIPPED ve capability dallarını doğrular. G036–G038 Oracle paketi 48/48 geçti; ilgili Ruff ve `git diff --check` başarılı. Kullanıcı talimatına uygun olarak tam regresyon, Django ve migration kontrolleri bu görev için tekrar çalıştırılmadı.
- Devir: G038 REVIEW, G039 TODO. G039 yalnız R3 NO_STALE_OVERWRITE ve sürüm sırası kanıtını ele almalıdır.

### G038 inceleme onayı · 2026-12-15

Kullanıcı G038 R2 NO_RESURRECTION teslimini onayladı. G038 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `bcfc1ab4920aae0c373293d831ed0ac14a3d4de2` olarak görev panosuna eklendi.

Devir: G039 TODO olarak başlatıldı. G039 yalnız R3 NO_STALE_OVERWRITE ve sürüm sırası kanıtı saf Oracle değerlendirmesini kapsar.

## G039 — R3 NO_STALE_OVERWRITE ve sürüm sırası kanıtı

- Tarih: 2026-12-15. Rol: Motor. Dal: `main`.
- `platform/apps/evaluations/oracle/no_stale_overwrite.py` eklendi. R3 yalnız aynı entity ve scoped component için monotonic `elapsed_ms` ile kesin sıralanan `entity_version` gözlemlerini inceler. Erişilebilir, daha geç `v2` gözlemi önceki `v3`ten küçükse `VERSION_REGRESSION_OBSERVED` ile FAIL üretir; her componentte stabil veya artan en az iki kesin sürüm gözlemi PASS üretir.
- Version olmayan, UNAVAILABLE/UNKNOWN, tek gözlemli veya aynı elapsed değeriyle sırası belirsiz veri ürün kusuru sayılmaz; INCONCLUSIVE kalır. Hedefin sürümü gözlemleyemediği açıkça biliniyorsa SKIPPED üretilir. `updated_at` veya başka timestamp alanlarından sürüm çıkarımı yapılmaz. Disabled veya capability eksiği de SKIPPED üretir.
- Oracle yalnız existing `RuleVerdict`, `VerdictStatus`, `NormalizedObservation` ve frozen policy JSON kullanır. R1/R2/R4, aggregation, worker, persistence, ground truth ve R5 davranışları değiştirilmedi.
- Testler: `platform/tests/unit/test_no_stale_overwrite.py` v3→v2 FAIL, stabil/artan PASS, eksik/unavailable/unknown/sırası belirsiz INCONCLUSIVE, başka entity'nin dışlanması ve SKIPPED dallarını doğrular. G036–G039 Oracle paketi 60/60 geçti; ilgili Ruff ve `git diff --check` başarılı. Kullanıcı talimatına uygun olarak tam regresyon, Django ve migration kontrolleri bu görev için tekrar çalıştırılmadı.
- Devir: G039 REVIEW, G040 TODO. G040 yalnız R5 RECOVERY_CONSISTENCY ve restore başlangıç kanıtını ele almalıdır.

### G039 inceleme onayı · 2026-12-16

Kullanıcı G039 R3 NO_STALE_OVERWRITE teslimini onayladı. G039 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `6f81383a14617bb81302535ada0c2366315bbca5` olarak görev panosuna eklendi.

Devir: G040 TODO olarak başlatıldı. G040 yalnız R5 RECOVERY_CONSISTENCY ve restore başlangıç kanıtı saf Oracle değerlendirmesini kapsar.

## G040 — R5 RECOVERY_CONSISTENCY ve restore başlangıç kanıtı

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- `platform/apps/evaluations/oracle/recovery.py` eklendi. Saf Python `evaluate_recovery_consistency()` yalnız frozen policy, normalize gözlemler, beklenen sürüm ve fault/restore kontrol kanıtlarını alır; Django ORM, HTTP, SUT veritabanı, worker, scenario kimliği veya ground truth okumaz.
- R5 yalnız `fault_applied is True` ve `restore_acknowledged is True` ise deadline'ı restore ACK zamanından başlatır. Fault uygulanmadıysa veya restore ACK açıkça yoksa kural SKIPPED; control kanıtı bilinmiyorsa veya zorunlu toparlanma kanıtı eksikse INCONCLUSIVE olur. Böylece restore kanıtsız PASS/FAIL üretilmez.
- Her scoped bileşen restore sonrası expected active version'a deadline içinde ulaştığında PASS; deadline sonrasında halen erişilebilir eski sürüm gözlenirse FAIL; pencere açıksa PENDING; UNAVAILABLE, UNKNOWN, eksik scope veya deadline sonrası belirleyici durum yoksa INCONCLUSIVE üretilir. `UNAVAILABLE` ile `ABSENT`/`UNKNOWN` birbirine çevrilmez. R1–R4 ve aggregation değiştirilmedi; persistence/worker entegrasyonu G041'e bırakıldı.
- Testler: `platform/tests/unit/test_recovery_consistency.py` restore ACK ile fake-clock PASS/PENDING/FAIL sınırını, fault/restore control kanıtı yokken INCONCLUSIVE, erişilemeyen/eksik gözlemlerde INCONCLUSIVE ve uygulanamaz kurallarda SKIPPED dallarını doğrular. R5 dahil Oracle paketi 73/73 geçti; ilgili Ruff ve `git diff --check` başarılı. Kullanıcı talimatına uygun olarak tam regresyon, Django ve migration kontrolleri tekrar çalıştırılmadı.
- Devir: G040 REVIEW. G041 yalnız kullanıcı inceleme onayından sonra Oracle persistence ve worker entegrasyonuna başlayabilir.

### G040 inceleme onayı · 2026-12-16

Kullanıcı G040 R5 RECOVERY_CONSISTENCY teslimini onayladı. G040 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `538b28f569059419a94cb9b914ec0acec60a6c94` olarak görev panosuna eklendi.

Devir: G041 TODO olarak başlatıldı. G041 yalnız Oracle persistence, run-level aggregation ve worker EVALUATING entegrasyonunu kapsar.

## G041 — Oracle persistence, kural başına verdict ve run sonucu

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- `evaluations` uygulamasına `RuleEvaluation` ve `RuleViolation` modelleri ile ilk migration eklendi. Her run/rule çifti tek güncel verdict taşır; status, karar zamanı, reason, expected/observed özetleri, evidence ref'leri ve confidence saklanır. FAIL sonucu `CONFIRMED_VIOLATION` confidence'lı ayrı `RuleViolation` üretir; INCONCLUSIVE `INSUFFICIENT_EVIDENCE`, SKIPPED `NOT_APPLICABLE` olarak ayrılır.
- `evaluations/services/evaluator.py` frozen `policy_snapshot`, capability snapshot, kalıcı normalize `Observation` satırları ve run step'lerinin monotonic `elapsed_ms` özetlerinden R1–R5'i seçili `EVALUATE` adımında çağırır. Oracle fonksiyonları ORM almaz/değişmez; Django katmanı yalnız giriş dönüştürme ve persistence yapar. Scenario kimliği, target variantı veya `ground_truth.json` karar girdisi değildir.
- Worker EVALUATE adımında geçici `EVALUATING` durumuna girer, rule verdict'lerini kaydeder ve mevcut aggregation ile terminal run outcome'u yazar. PENDING kalıcı kural verdict'i olarak saklanır ancak `TestRun.test_outcome` terminal olmayan PENDING'i taşımaz; sonraki değerlendirme terminal sonucu yazar. ERROR/CANCELLED veya cancel istenmiş run değerlendirilmez ve ürün FAIL'ine dönüştürülmez. Cleanup akışı, lease ve eski gözlemler değiştirilmedi.
- T08 gerçek HTTP entegrasyonu healthy varyantta `NO_RESURRECTION PASS`, faulty varyantta `NO_RESURRECTION FAIL` ve confirmed violation olarak doğrulandı. Değerlendirme testleri beş kuralın aynı run altında ayrı kayıtlarını, FAIL aggregation önceliğini, eksik gözlemde INCONCLUSIVE, PENDING'in terminal outcome olmamasını ve ERROR/CANCELLED ayrımını kapsar.
- Testler ve kalite: evaluator hedef paketi 8/8, hedefli G041+Oracle paketi 96/96, T08 gerçek HTTP entegrasyonu 2/2; tam regresyon kök 2/2, platform 259/259, referans SUT 75/75, ikinci SUT 9/9 (toplam 345) geçti. Üç Django `check`, `makemigrations --check --dry-run` ve `migrate --check`, kök Ruff ve `git diff --check` başarılı. Yeni migration dışında bağımlılık eklenmedi.
- Devir: G041 REVIEW. G042 yalnız kullanıcı inceleme onayı sonrası event trace/evidence artifact depolama ve redaksiyon kapsamına geçebilir.

### G041 inceleme onayı · 2026-12-16

Kullanıcı G041 Oracle persistence ve worker evaluation teslimini onayladı. G041 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `51b75b6bfd9c2dcb55f04b454c0d73644719ec51` olarak görev panosuna eklendi.

Devir: G042 TODO olarak başlatıldı. G042 yalnız event trace, evidence artifact, collector ve redaksiyon kapsamını ele alır; report ve replay davranışı sonraki görevlere bırakılır.

## G042 — Kanıt depolama, korelasyon, event trace ve redaksiyon

- Tarih: 2026-12-16. Rol: Platform. Dal: `main`.
- `evidence` uygulamasına teknik sözleşmedeki `EventTrace`, `EvidenceArtifact`, `ReportSnapshot` ve `ReplayRequest` modelleri ile ilk migration eklendi. Report/replay için yalnız şema vardır; export, report üretimi, timeline ve yeni run başlatma davranışı eklenmedi.
- `collect_run_evidence()` mevcut run'ın RunStep, Observation, FaultAction, RuleEvaluation/RuleViolation ve cleanup öncesinde alınmış gerçek event trace kayıtlarını idempotent biçimde ilişkilendirir. Event trace aynı `run_id` ile doğrulanır, delivery ID ile tekilleştirilir; artefaktlar run-scoped URI, canonical SHA-256 ve sanitize edilmiş JSON payload ile saklanır.
- Worker cleanup sonrasında collector'ı çağırır. Collector hatası cleanup sonucu veya execution state'i ürün FAIL'e dönüştürmez; Oracle verdict, `test_outcome`, lease ve cancel semantiği değiştirilmedi. Ground truth hiç okunmaz.
- Redaction recursive çalışır: token/secret/auth/cookie/password ile profile name/e-mail alanları evidence JSON'a `[REDACTED]` olarak girer. T08 gerçek HTTP akışında healthy/faulty event trace, fault ACK ve oracle kayıtları aynı run altında doğrulandı.
- Testler ve kalite: `test_collector.py` 3/3; evidence+evaluator+execution hedef paketi 27/27; gerçek T08 HTTP entegrasyonu 2/2 geçti. Platform `check`, `makemigrations --check --dry-run`, yerel `migrate` ve `migrate --check`, kök Ruff ve `git diff --check` başarılı. Kullanıcı talimatına uygun olarak 345 testlik tam regresyon tekrar çalıştırılmadı.
- Devir: G042 REVIEW. G043 yalnız kullanıcı inceleme onayı sonrası nedensellik iddiasını aşmayan timeline görünümünü ele almalıdır.

### G042 inceleme onayı · 2026-12-16

Kullanıcı G042 evidence collection ve redaction teslimini onayladı. G042 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `64c3242d2a39e1476d4eccda935f73f329ef4afa` olarak görev panosuna eklendi.

Devir: G043 TODO olarak başlatıldı. G043 yalnız run-scoped timeline view-modeli ve endpointini kapsar; report/export/replay davranışı sonraki görevlere bırakılır.

## G043 — Nedensellik iddiasını aşmayan olay zaman çizelgesi

- Tarih: 2026-12-16. Rol: Platform. Dal: `main`.
- `evidence/services/timeline.py` mevcut run'ın EventTrace, FaultAction, Observation, RuleEvaluation/RuleViolation ve EvidenceArtifact kayıtlarından salt-okunur, run-scoped JSON view-model üretir. `GET /api/v1/runs/<id>/timeline/` yalnız run sahibine açıktır.
- Timeline yalnız gerçek timestamp içeren created/dispatched/processed, held/released, observation ve Oracle verdict satırlarını sıralar; eksik timestamp'i başka alandan türetmez. Artifact URI'leri payload içeriği yerine referans olarak verilir; cross-run kayıtlar sorgulanmaz.
- Oracle kararları timeline'da `CONFIRMED_VIOLATION`, `SUPPORTED_HYPOTHESIS` veya `UNKNOWN_CAUSE` olarak görünür. Her açıklama gözlemsel kanıtı belirtir ve otomatik kök neden iddiası yapmadığını açıkça söyler. `execution_state` ve mevcut `test_outcome` hesaplanmadan olduğu gibi taşınır.
- T08 gerçek worker koşusunda v2 `DELIVERY_HELD` → v3 `USER_DELETED` → v2 `DELIVERY_RELEASED` sırası healthy/faulty varyantlarda evidence tabanlı doğrulandı. Redacted artifact payload'ları endpoint tarafından açığa çıkarılmaz.
- Testler ve kalite: `test_timeline.py` 3/3; timeline+collector+evaluator hedef paketi 14/14; gerçek T08 HTTP entegrasyonu 2/2 geçti. Platform `check`, `makemigrations --check --dry-run`, `migrate --check`, kök Ruff ve `git diff --check` başarılı. Kullanıcı talimatına uygun olarak tam regresyon tekrar çalıştırılmadı.
- Devir: G043 REVIEW. G044 yalnız kullanıcı inceleme onayı sonrası sanitize edilmiş JSON/HTML report snapshot üretimini ele almalıdır.

### G043 inceleme onayı · 2026-12-16

Kullanıcı G043 evidence timeline endpoint teslimini onayladı. G043 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `bc20e0b66480596018eff0a39cbbbf6d58bdf948` olarak görev panosuna eklendi.

Devir: G044 TODO olarak başlatıldı. G044 yalnız frozen, sanitize edilmiş JSON/HTML report snapshot üretimini kapsar; replay davranışı G045'e bırakılır.

## G044 — Sanitize JSON/HTML raporu ve frozen report snapshot

- Tarih: 2026-12-16. Rol: Platform. Dal: `main`. Geliştirme commit'i: `fcc1d292e06b4dc5182cc7092f33f5015b992380`.
- `evidence/services/export.py`, terminal durumdaki tek bir run'ın mevcut politika/scenario/target snapshot'ını, kalıcı RuleEvaluation/RuleViolation sonuçlarını, G043 timeline görünümünü, cleanup sonucunu ve yalnız artifact URI/hash referanslarını şema sürümü `1.0` ile `ReportSnapshot` içinde bir kez dondurur. İlk üretimden sonraki tüm yüklemeler aynı snapshot'ı döndürür; Oracle, worker veya test sonucu yeniden çalıştırılmaz.
- Sahiplik kontrollü `GET /api/v1/runs/<run_id>/report/` JSON varsayılanını, `?format=html` ise aynı frozen JSON'dan okunabilir HTML'yi sunar. Terminal olmayan koşu 409 döndürür. JSON/HTML çıktı recursive redaction sınırından geçer; artifact payload'ı açılmaz. Execution `ERROR` ve boş ürün outcome'u, ürün `FAIL`e çevrilmeden aynen raporlanır.
- Testler ve kalite: `test_export.py` 4/4; export+timeline+collector+evaluator hedef paketi 18/18 geçti. Platform `check`, `makemigrations --check --dry-run`, kök Ruff ve `git diff --check` başarılı. Kullanıcı talimatına uygun olarak tam regresyon tekrar çalıştırılmadı; model/migration veya bağımlılık değişikliği yok.
- Devir: G044 REVIEW. G045 yalnız kullanıcı inceleme onayından sonra yeni run oluşturan replay kapsamıyla ele alınmalıdır.

### G044 inceleme onayı · 2026-12-16

Kullanıcı G044 frozen report snapshot teslimini onayladı. G044 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `fcc1d292e06b4dc5182cc7092f33f5015b992380` olarak görev panosunda korunur.

Devir: G045 TODO olarak başlatıldı. G045 yalnız frozen kaynak girdileriyle yeni run oluşturma ve replay kapsamını ele alır; G046 başlatılmayacaktır.

## G045 — Gerçek yeni koşu oluşturan replay

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- `evidence/services/replay.py`, yalnız terminal ve cleanup'ı doğrulanmış kaynak run'ın frozen scenario, policy, capability, target, variant ve seed snapshot'larından yeni `TestRun` ve PENDING `RunStep` kayıtları oluşturur. Yeni run UUID'si ve `ReplayRequest` kaydı ayrıdır; eski observation, event trace, evidence, RuleEvaluation veya test outcome kopyalanmaz.
- `POST /api/v1/runs/<run_id>/replay/` sahiplik kontrollü olarak `202` ve yeni run ID döndürür. Plan, canlı senaryo/politika yerine frozen girdilerden tekrar kurulur. T08'in mevcut `RESET` adımı yeni worker koşusunda test fixture'ını sıfırlar; yeni CREATE farklı sentetik entity ile çalışır.
- Testler ve kalite: `test_replay.py` 3/3; replay+evidence hedef paketi 13/13; gerçek HTTP faulty T08 replay entegrasyonu 1/1 geçti. Kaynak ve replay run'larında farklı sentetik entity ile ayrı run-scoped event/observation kanıtları ve bağımsız `FAIL` verdicti doğrulandı. İlgili Ruff ve `git diff --check` başarılı. Kullanıcı talimatına uygun olarak tam regresyon tekrar çalıştırılmadı; migration veya bağımlılık değişikliği yok.
- Devir: G045 REVIEW. G046 yalnız kullanıcı inceleme onayından sonra başlatılmalıdır.

### G045 inceleme onayı · 2026-12-16

Kullanıcı G045 frozen run replay teslimini onayladı. G045 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `438135e53177c9e879a5336d72f37be8c8a3d3ba` olarak görev panosuna eklendi.

Devir: G046 TODO olarak başlatıldı. G046 yalnız T01–T05 gerçek worker/reference HTTP kabul akışlarını kapsar; G047 başlatılmayacaktır.

## G046 — T01–T05: başarılı akış, gecikme ve timeout E2E

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- T01–T05 kataloglarına gerçek referans SUT outbox teslimlerini cache/search projection'larına taşıyan zorunlu `DISPATCH` adımları eklendi. T04/T05'te search update delivery'si hold/release ile sınanırken cache teslimi ayrıca işlenir; bu, worker'ın gerçek HTTP gözlemleri üzerinden Oracle'a yeterli kanıt vermesini sağlar.
- `test_catalog_t01_to_t05_execute_with_ground_truth` beş izole run açar ve beklentiyi Oracle'dan değil `docs/experiments/ground_truth.json`dan okur. Her run için event trace ve evidence artifact oluşumu doğrulanır; T04'ün iki evaluation adımında `PENDING → PASS`, T05'in son bekleme adımında `DEADLINE_EXCEEDED` ve R4 `FAIL` doğrulanır.
- Gerçek sonuç matrisi: T01 `CONVERGENCE_DEADLINE PASS`; T02 `CONVERGENCE_DEADLINE PASS`; T03 `DELETE_PROPAGATION PASS`; T04 `CONVERGENCE_DEADLINE PENDING → PASS`; T05 `CONVERGENCE_DEADLINE FAIL`. Test, beş farklı run UUID'sini ve run-scoped kanıtı doğrular.
- Testler ve kalite: gerçek reference HTTP/worker E2E paketi 1/1 (beş senaryo); scenario catalog/planning 13/13; ilgili Ruff ve `git diff --check` başarılı. Kullanıcı talimatına uygun olarak tam regresyon tekrar çalıştırılmadı; migration veya bağımlılık değişikliği yok.
- Devir: G046 REVIEW. G047 yalnız kullanıcı inceleme onayından sonra başlatılmalıdır.

### G046 inceleme onayı · 2026-12-16

Kullanıcı G046 T01–T05 worker kabul teslimini onayladı. G046 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `04984e10236e01d6fd42a35a448fc4c4d1709bb8` olarak görev panosuna eklendi.

Devir: G047 TODO olarak başlatıldı. G047 yalnız T07/T09/T10/T12 gerçek fault kabul akışlarını kapsar; G048 başlatılmayacaktır.

## G047 — T07/T09/T10/T12: kusur, sürüm, duplicate ve recovery E2E

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- T07, T09, T10 ve T12 katalogları gerçek outbox delivery akışını eksiksiz kuracak dispatch/fault adımlarıyla tamamlandı. T09 faulty fixture'ı `RELEASE` yerine v2 search `DISPATCH` adımına bağlandı; T12 ilk R5 değerlendirmesi restore ACK sonrası eski sürüm gözlemiyle yapılarak mevcut Oracle semantiğinde `PENDING` üretir, sonra gerçek retry ile `PASS`e ulaşır. Oracle kodu veya ground truth değiştirilmedi.
- `test_catalog_t07_t09_t10_t12_execute_with_ground_truth` bağımsız ground truth beklentisini kullanarak dört izole run yürütür. T07 search delete delivery drop ACK'iyle R1 `FAIL`; T09 v3 sonrası faulty v2 dispatch gözlemiyle R3 `FAIL`; T10 aynı event için iki ayrı search delivery ile R3 `PASS`; T12 failure/restore ACK ve retry sonrası R5 `PENDING → PASS` üretir. Her koşuda event trace ve evidence artifact doğrulanır.
- Gerçek sonuç matrisi: T07 `DELETE_PROPAGATION FAIL`; T09 `NO_STALE_OVERWRITE FAIL`; T10 `NO_STALE_OVERWRITE PASS`; T12 `RECOVERY_CONSISTENCY PENDING → PASS`.
- Testler ve kalite: gerçek reference HTTP/worker E2E paketi 1/1 (dört senaryo); scenario catalog/planning 13/13; ilgili Ruff ve `git diff --check` başarılı. Tam regresyon tekrarlanmadı; migration veya bağımlılık değişikliği yok.
- Devir: G047 REVIEW. G048 yalnız kullanıcı inceleme onayından sonra başlatılmalıdır.

### G047 inceleme onayı · 2026-12-16

Kullanıcı G047 T07/T09/T10/T12 fault kabul teslimini onayladı. G047 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `a60840b45099852fc50fc0b22fa5c2c478c2f1ab` olarak görev panosuna eklendi.

Devir: G048 TODO olarak başlatıldı. G048 yalnız healthy/faulty T08 imza akışı ve yeni-run replay kanıtını kapsar; G049 başlatılmayacaktır.

## G048 — T08 imza testi: gerçek resurrection ve sağlıklı karşı örnek

- Tarih: 2026-12-16. Rol: Ortak. Dal: `main`.
- `test_t08_signature_healthy_faulty_and_replay_match_ground_truth` gerçek referans Django WSGI süreci ve worker ile üç ayrı run yürütür: healthy, `stale_update_after_delete` faulty ve faulty kaynaktan G045 ile açılan replay. Beklentiler Oracle'dan değil `docs/experiments/ground_truth.json`dan okunur; test için yalnız observation penceresi kısaltılır, katalog/Oracle/SUT davranışı değiştirilmez.
- Her run’da v2 search delivery'sinin HELD, v3 delete'in işlendiği, sonra aynı v2 delivery'nin RELEASE/DISPATCH edildiği event/delivery/version/timestamp kanıtıyla doğrulanır. Healthy search `DELETED/v3` ve R2 `PASS`; faulty ile replay search `ACTIVE/v2` ve R2 `FAIL` üretir. Hold/release/dispatch aynı event ve delivery kimliğine bağlıdır; timeline sırası HELD → DELETE → RELEASE'tir.
- Üç run UUID'si farklıdır. Replay eski observation/verdict'i kopyalamaz; ayrı sentetik entity, event trace ve evidence artifact üretir. Her run için frozen sanitized report snapshot da oluşturulup run ilişkisi doğrulandı.
- Testler ve kalite: gerçek T08 healthy/faulty/faulty-replay HTTP paketi 1/1; ilgili Ruff ve `git diff --check` başarılı. Tam regresyon tekrarlanmadı; migration veya bağımlılık değişikliği yok.
- Devir: G048 REVIEW. G049 yalnız kullanıcı inceleme onayından sonra başlatılmalıdır.

### G048 inceleme onayı · 2026-12-16

Kullanıcı G048 T08 healthy/faulty/replay kabulünü onayladı. G048 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `35531b64f34f81fd44440352a89734b32469b743` olarak görev panosuna eklendi.

Devir: G049 T14, T16 ve secondary hedefte unsupported capability kabulü için başlatıldı.

## G049 — T14, T16 ve unsupported capability uçtan uca kabulü

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- T14'te gerçek delete teslimlerinden sonra yalnız search gözlemi `observation_connection_failure` test fixture'ıyla `UNAVAILABLE/UNKNOWN` olarak kaydedilir. Böylece erişilemeyen gözlem `ABSENT`e dönüşmez; mevcut R1 Oracle'ı gerçek gözlem kanıtından `INCONCLUSIVE` ve `REQUIRED_OBSERVATION_UNAVAILABLE` üretir. Oracle ve ground truth değişmedi.
- T16, ikinci Django API'nin farklı member JSON mapping'i üzerinden gerçek HTTP create-delete-read koşusu olarak yürütülür. Ground truth'tan bağımsız okunan beklenen `DELETE_PROPAGATION PASS` ile run outcome doğrulandı; son gözlem `AVAILABLE/ABSENT` ve run-scoped evidence artifact kaydı oluştu.
- Secondary hedefte T08 başlatma isteği capability planlamasında `422 SKIPPED_UNSUPPORTED_CAPABILITY` döndürür; `EVENT_HOLD` eksik capability olarak bildirilir, ürün `FAIL`i veya ek TestRun oluşmaz.
- Testler ve kalite: gerçek reference T14 HTTP/worker paketi 1/1; gerçek secondary T16/unsupported-T08 HTTP paketi 1/1; scenario catalog/planning 13/13; ilgili Ruff ve `git diff --check` başarılı. Hız odaklı talimata uygun olarak tam regresyon, Django/migration kontrolleri tekrarlanmadı; model, migration veya bağımlılık değişikliği yok.
- Devir: G049 REVIEW. G050 başlatılmadı; kullanıcı inceleme onayı bekleniyor.

### G049 inceleme onayı · 2026-12-16

Kullanıcı G049 T14/T16 ve secondary unsupported capability kabulünü onayladı. G049 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `b668ae8de17330981cb66beb37aa74b7b2e64109` olarak görev panosuna eklendi.

Devir: G050, mevcut API/model katmanını değiştirmeden Django Templates temel shell, hedef, politika ve senaryo ekranlarını ele alır.

## G050 — Django Templates: temel shell, hedef/politika/senaryo ekranları

- Tarih: 2026-12-16. Rol: Platform. Dal: `main`.
- `dashboard` app'e server-rendered view ve formlar eklendi. Ortak `base.html` erişilebilir navbar, session logout, CSRF mesajları ve statik CSS shell'i sağlar; React, SPA veya ayrı frontend bağımlılığı eklenmedi.
- `/targets/` sahiplik filtreli hedef listesini, açıklayıcı form validation'ını, yerel hedef eklemeyi ve mevcut `check_target` servisini kullanan CSRF korumalı bağlantı kontrol postunu sunar. Gizli değer formda kabul edilmez; yalnız çevre değişkeni adı açıklanır.
- `/policies/` mevcut `PolicyDefinitionForm` doğrulamasını kullanarak `LifecyclePolicy` ile ilk frozen revizyonu tek transaction'da oluşturur. `/scenarios/` T01–T16 kataloğunu seçili hedefin güncel capability snapshot'ına göre mevcut planlayıcıyla READY/SKIPPED/BLOCKED olarak gösterir.
- Testler ve kalite: dashboard template flow (login → target ekleme → check → politika/revizyon → katalog hedef seçimi) ve validation 2/2; mevcut auth CSRF paketiyle toplam 5/5; ilgili Ruff ve `git diff --check` başarılı. Hız odaklı talimata göre tam regresyon, Django/migration kontrolleri tekrarlanmadı; model veya migration değişmedi.
- Devir: G050 REVIEW. G051 başlatılmadı; kullanıcı inceleme onayı bekleniyor.

### G050 inceleme onayı · 2026-12-16

Kullanıcı G050 template shell, hedef, politika ve senaryo ekranlarını onayladı. G050 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `535c79705f9c7ec9b949022267ef0bc1297b195e` olarak görev panosuna eklendi. Sonraki `df20c1689031028f4b6e9a24064663eb5a60cbe6` commit'i yalnız gerçek test sayısını 2/2 olarak düzeltti.

Devir: G051 mevcut Django Template shell üzerinde run başlatma, durum, sonuç ve iptal ekranlarını ele alır.

## G051 — Django Templates: run başlatma, durum polling ve sonuç ekranı

- Tarih: 2026-12-16. Rol: Platform. Dal: `main`.
- `/runs/` mevcut sahiplik, capability ve frozen snapshot kontrollerini taşıyan `queue_run` servisiyle yalnız `QUEUED` run açan CSRF korumalı bir form sunar; worker HTTP isteği içinde çalıştırılmaz. Run listesi hedef, senaryo, execution state ve ürün outcome'u ayrı alanlarda gösterir.
- `/runs/<uuid>/` adımları ve her `RuleEvaluation` verdict/gerekçe/kanıt güvenini gösterir. Status API'sinden iki saniyede bir okuyan küçük vanilla JS, execution state, outcome, step progress ve terminal nedeni günceller; ürün kararı tarayıcıda hesaplanmaz.
- `/runs/<uuid>/cancel/` mevcut güvenli `request_cancel` servisini kullanır. Template `ERROR` ile boş/ayrı product outcome'u korur; ERROR doğrudan FAIL olarak gösterilmez.
- Testler ve kalite: run form/detail/ERROR ayrımı/cancel paketi 2/2; G050 dashboard ve auth/CSRF testleriyle ilgili paket 7/7; Ruff ve `git diff --check` başarılı. Hız odaklı talimata uygun olarak tam regresyon, Django/migration kontrolleri tekrarlanmadı; model veya migration değişmedi.
- Devir: G051 REVIEW. G052 başlatılmadı; kullanıcı inceleme onayı bekleniyor.

### G051 inceleme onayı · 2026-12-16

Kullanıcı G051 run başlatma, polling, sonuç ve cancel ekranlarını onayladı. G051 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `a4ef12182b1fcdaacd18c3d3e38c21328600f1bb` olarak görev panosuna eklendi.

Devir: G052 timeline, frozen report indirme ve replay ekranlarını mevcut evidence servisleri üzerinde ele alır.

## G052 — Timeline/rapor/replay ekranları ve indirme akışı

- Tarih: 2026-12-16. Rol: Platform. Dal: `main`.
- `/runs/<uuid>/timeline/` mevcut evidence timeline görünümünü event türü ve delivery kimliği filtreleriyle sunar. T08 olay/delivery sırası, kanıt referansı ve Oracle sonucu görünür; sayfa açıkça gözlemsel kanıt sunduğunu, kesin kök neden çıkarmadığını belirtir.
- `/reports/<uuid>/` yalnız mevcut frozen, sanitize `ReportSnapshot` üzerinden JSON ve HTML indirme bağlantıları sunar. Kural verdict'lerinin expected/observed alanları gösterilir; report hazır değilse veya ilgili kayıt yoksa kullanıcıya gizlemek yerine açıklanır.
- Replay butonu mevcut `queue_replay` servisini çağırır ve eski kanıtı kopyalamadan ayrı `QUEUED` run ayrıntısına yönlendirir. Yeni frontend bağımlılığı, Oracle veya evidence modeli eklenmedi.
- Testler ve kalite: timeline/report/replay UI paketi 2/2; G050–G051 dashboard/auth testleriyle ilgili paket 9/9; Ruff ve `git diff --check` başarılı. Hız odaklı talimata uygun olarak tam regresyon, Django/migration kontrolleri tekrarlanmadı; model veya migration değişmedi.
- Devir: G052 REVIEW. G053 başlatılmadı; kullanıcı inceleme onayı bekleniyor.

### G052 inceleme onayı · 2026-12-16

Kullanıcı G052 timeline, frozen report indirme ve replay ekranlarını onayladı. G052 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `1f26e63a461fc0cf79d9540f9f35830f5837f928` olarak görev panosuna eklendi.

Devir: G053 yalnız gerçek run kayıtları üzerinden baseline A/B, DataJourney ve ground-truth ölçümlerini ele alır.

## G053 — Deney baseline A/B, ground truth ve ölçüm raporu

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- `evaluations.services.experiments` aynı terminal `TestRun` için üç satır üretir: DELETE sonrası ilk gözlem Baseline A, son gözlem Baseline B ve kaydedilmiş ground-truth-rule `RuleEvaluation` sonucu DataJourney. Baseline için DELETE sonrası gözlem yoksa `SKIPPED`, erişilemeyen gözlem varsa `INCONCLUSIVE` saklanır.
- Ground truth yalnız `docs/experiments/ground_truth.json`dan okunur; Oracle verdict'i, senaryo adı veya healthy/faulty etiketi ground-truth üretmek için kullanılmaz. `FAIL/PASS` etiketlerinde TP/FP/FN/TN hesaplanır; `INCONCLUSIVE` ve `SKIPPED` ayrı sayılır, hiçbir sınıfa zorlanmaz.
- `scripts/measure_experiments.py`, yalnız açıkça verilen gerçek terminal `--run-id` değerlerini kabul eder ve `docs/experiments/results.csv` ile `summary.md` üretir. Başlangıç CSV'si yalnız şemadır; commit'e uydurma run UUID, oran veya metrik yazılmadı. `protocol.md` aynı case seti ve yöntem sınırını belgeler.
- Testler ve kalite: gerçek ORM `TestRun` UUID'sine üç yöntem satırını bağlayan, TP ve INCONCLUSIVE ayrımını kontrol eden deney paketi 1/1; ölçüm betiği `--help`, ilgili Ruff ve `git diff --check` başarılı. Hız odaklı talimata uygun olarak tam regresyon, Django/migration kontrolleri tekrarlanmadı; model veya migration değişmedi.
- Devir: G053 REVIEW. G054 başlatılmadı; kullanıcı inceleme onayı bekleniyor.

### G053 inceleme onayı · 2026-12-16

Kullanıcı G053 gerçek run bağlı baseline/ground-truth deney ölçümü altyapısını onayladı. G053 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `afb3b0db5f3421d03184f09dfd4e7b4bf0302190` olarak görev panosuna eklendi.

Devir: G054 P0 tam regresyon, güvenlik ve yeni geliştirici smoke kapısını doğrular.

## G054 — P0 tam regresyon, güvenlik ve yeni geliştirici smoke kapısı

- Tarih: 2026-12-16. Rol: Ortak. Dal: `main`.
- `scripts/verify_p0.sh`, araç zincirini; platform, referans SUT ve secondary SUT pytest koleksiyonlarını; üç Django `check` ve migration-drift kontrolünü; Ruff ile `git diff --check`i tek kapıda çalıştırır. `docs/experiments/p0_matrix.md` 12 P0 senaryosunun mevcut gerçek HTTP/worker testleriyle eşleşmesini ve ground-truth bağımsızlığını belgeler.
- Gerçek sonuçlar: toolchain 2/2, platform 285/285, referans SUT 75/75, secondary SUT 9/9; toplam 371 başarılı pytest. Üç Django check ve üç `makemigrations --check --dry-run` başarılı; Ruff ve whitespace diff temizdir.
- Yerel clean-start smoke: `scripts/local.py start --worker` ile platform, referans SUT, secondary SUT ve worker başlatıldı; ardından üç `/health/` endpointi `HTTP 200` döndü. P0 matrisi T01–T05, T07/T09/T10/T12, T08 healthy/faulty/replay, T14 ve T16 kanıtını mevcut platform regresyonunda kapsar. SSRF, local-only test hooks, auth/CSRF, cleanup/replay kontrolleri bu koleksiyonların mevcut testleri içinde çalıştı.
- G053 sonuç dosyalarında sahte oran yazılmadı: gerçek terminal run UUID verildiğinde deney betiği ölçüm CSV/özetini üretmeye devam eder.
- Devir: G054 REVIEW. G055 başlatılmadı; kullanıcı inceleme onayı bekleniyor.

### G054 inceleme onayı · 2026-12-16

Kullanıcı G054 P0 regresyon, güvenlik ve smoke kapısını onayladı. G054 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `6bac7067d6613d8619d987ff957c04d60953081e` olarak görev panosuna eklendi.

Devir: G055 repo teslimi, dokümantasyon ve ekip devir kontrolünü ele alır.

## G055 — Repo teslimi, dokümantasyon ve ekip devir kontrolü

- Tarih: 2026-12-16. Rol: Ortak. Dal: `main`.
- README, `docs/demo.md`, `docs/contracts/api.md`, `docs/adr/0001-p0-architecture-boundaries.md`, P0 matrisi, G053 deney protokolü ve release checklist birbirine bağlandı. Yeni ekip üyesi kurulum, worker/smoke, P0 kapısı, T03/T08/T14/T16 kanıt eşleşmesi ve deney UUID akışını bu kaynaklardan takip edebilir.
- Git hijyen kontrolü: `.env`, SQLite, `.venv`, cache ve artifact yolları `.gitignore` ile yok sayılıyor; bu yollar izlenen dosya listesinde yok. İzlenen metin dosyalarında özel anahtar veya yaygın API-key imzası bulunmadı. Değerlerin kendisi kayda alınmadı.
- G054 tam regresyonu hız talimatına uygun olarak tekrar çalıştırılmadı. G055 dokümantasyon/teslim görevi olduğu için yalnız dosya varlığı, Markdown whitespace ve Git izleme kontrolleri çalıştırıldı.
- Açık dış doğrulama: G055 kabul kriterindeki iki bağımsız ekip üyesi clean-clone incelemesi teknik olarak burada taklit edilmedi; `docs/release_checklist.md` içinde imza/kayıt için açık bırakıldı. P0 kod blocker'ı yoktur, ancak bu iki insan incelemesi G055'in DONE onayından önce tamamlanmalıdır.
- Devir: G055 REVIEW. G056 başlatılmadı; kullanıcı inceleme onayı ve iki bağımsız clean-clone kaydı bekleniyor.

## G056 — P1: T06 ve T11 ek senaryo çiftleri

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- T06 katalog akışı, gerçek create teslimlerini iki projeksiyona dispatch eder; cache v2 teslimi hold altında kalırken search v2 teslim edilir. İlk değerlendirme `PENDING`, deadline sonrası cache v1 kanıtıyla ikinci değerlendirme `FAIL` olur. Release ve cache dispatch cleanup öncesi kayda alınır.
- T11 katalog akışı v1/v2/v3 teslimlerini gerçek cache/search projeksiyonlarına dispatch eder. Kusurlu varyant yalnız duplicate v2 search tesliminin dispatch'ine `non_idempotent_duplicate` fixture'ını dondurur. Bu fixture sadece local, run-scoped consumer varyantı olarak v3 sonrasındaki duplicate v2'yi işler; Oracle gerçek normalize gözlemlerden `NO_STALE_OVERWRITE FAIL` üretir. Ground truth Oracle girdisi değildir; yalnız bağımsız test beklentisidir.
- `non_idempotent_duplicate` consumer varyantı capability discovery ile açıkça ilan edildi; planlama/worker yalnız `DISPATCH` adımında bu fixture'ı kabul eder. T11 duplicate ACK'i, seçilen duplicate delivery kimliği, fixture adı, final search v2 gözlemi, event trace ve evidence artifact'i hedefli testte doğrulandı.
- Testler ve kalite: gerçek reference HTTP/worker T06+T11 paketi 1/1; katalog/planlama paketi 13/13; reference consumer paketi 6/6; ilgili Ruff ve `git diff --check` başarılı. G054'teki tam regresyon hız talimatına uygun olarak tekrar çalıştırılmadı. Model, migration veya bağımlılık değişmedi.
- Devir: G055 insan clean-clone kayıtları beklediği için REVIEW kalır. G056 REVIEW; G057 başlatılmadı ve kullanıcı inceleme onayı bekleniyor.

### G056 inceleme onayı · 2026-12-16

Kullanıcı G056 T06 cache deadline ve T11 duplicate faulty consumer geliştirmesini onayladı. G056 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `121bd7b4a1f17784b2ade9faaecaedfd0974db12` olarak görev panosuna eklendi. G055, bağımsız clean-clone insan kayıtları tamamlanana kadar `REVIEW` olarak kalır.

Devir: G057 T13 recovery failure ve T15 hızlı update/reorder senaryolarını ele alır.

## G057 — P1: T13 ve T15 ek recovery/reorder senaryoları

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- T13 katalog akışı create teslimlerini iki projeksiyona dispatch eder, cache v2'yi teslim eder, search v2 için geçici failure ACK'i alır ve beklenen `FAILED` dispatch'i kaydeder. Restore ACK'i sonrasında R5 önce `PENDING`, run-scoped search teslimi drop edildikten ve deadline geçtikten sonra `FAIL` üretir. Fault ACK, normalize search gözlemleri, event trace ve evidence artifact aynı run'a bağlıdır.
- T15 katalog akışı v1'i iki projeksiyona, v2 cache'i ve v3'ü iki projeksiyona gerçek sırayla dispatch eder; search v2 held kalırken search v3 gözlenir. Healthy run release edilen v2'yi sürüm kontrolüyle korur (`PASS`); faulty run yalnız son v2 dispatch'inde frozen `ignore_version_on_update` ile search'ü v2'ye geri düşürür (`FAIL`). Oracle senaryo etiketi veya ground truth kullanmadan normalize gözlem dizisini değerlendirir.
- Testler ve kalite: gerçek reference HTTP/worker T13 + T15 healthy/faulty paketi 1/1; katalog/planlama 13/13; ilgili Ruff ve `git diff --check` başarılı. G054 tam regresyonu hız talimatına uygun olarak tekrar çalıştırılmadı. Model, migration veya bağımlılık değişmedi.
- Devir: G055 dış clean-clone kayıtları nedeniyle REVIEW kalır. G057 REVIEW; G058 başlatılmadı ve kullanıcı inceleme onayı bekleniyor.

### G057 inceleme onayı · 2026-12-16

Kullanıcı G057 T13 recovery failure ve T15 healthy/faulty reorder geliştirmesini onayladı. G057 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `3b666eb75c63a6fa16fe36b8335069f7a27cd0da` olarak görev panosuna eklendi. G055, bağımsız clean-clone insan kayıtları tamamlanana kadar `REVIEW` olarak kalır.

Devir: G058 dashboard UX, error state ve rapor kullanılabilirliğini mevcut template katmanında ele alır.

## G058 — P1: Dashboard UX, error states ve rapor iyileştirmeleri

- Tarih: 2026-12-16. Rol: Platform. Dal: `main`.
- Koşu listesine sahipliği koruyan yürütme durumu ve ürün sonucu filtreleri eklendi. Geçersiz filtre açık hata mesajıyla yok sayılır; sayfa filtrelenmiş koşu sayısını ve execution-state sayaçlarını native `meter` ile gösterir. Yeni API, model veya frontend bağımlılığı eklenmedi.
- Ortak shell'e klavyeyle erişilebilir ana içeriğe geç bağlantısı, görünür focus halkası ve canlı mesaj alanı eklendi. Koşu durum polling'i HTTP/ağ hatasını kullanıcıya açıkça bildirir ve tekrar denemeye devam eder; `ERROR` ile ürün sonucu ayrımı korunur. Timeline filtrelerine etiketli kontroller ile klavyeden kullanılabilen temizleme düğmesi eklendi. Var olan boş rapor/timeline/koşu mesajları korunur.
- Testler ve kalite: dashboard run/view/evidence ilgili paketi 7/7; Ruff ve `git diff --check` başarılı. Hız talimatına uygun olarak tam regresyon, migration ve Django kontrolleri tekrar çalıştırılmadı; model, migration veya bağımlılık değişmedi.
- Devir: G055 dış clean-clone kayıtları nedeniyle REVIEW kalır. G058 REVIEW; G059 başlatılmadı ve kullanıcı inceleme onayı bekleniyor.

### G058 inceleme onayı · 2026-12-16

Kullanıcı G058 dashboard UX, error-state ve rapor iyileştirmesini onayladı. G058 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `a772911b341b82837a559c75335375d25fc3d3aa` olarak görev panosuna eklendi. G055, iki bağımsız clean-clone insan kaydı tamamlanana kadar `REVIEW` kalır.

Devir: G059, gerçek run kayıtlarından çoklu tekrar ve replay ölçüm özetini ele alır.

## G059 — P1: Çoklu tekrar deneyleri ve ölçüm sağlamlaştırma

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- Ölçüm CSV'si gerçek terminal `TestRun` UUID'sine ek olarak dondurulmuş `requested_seed` ve `attempt_no` değerini taşır. Ölçüm betiği yalnız kullanıcı tarafından verilen terminal UUID'leri alır; sentetik satır veya kalıcı uydurma ölçüm üretmez.
- Özet, seçilen gerçek run kümesi için case/variant tekrar sayısı, outcome dağılımı, seçilen kaynak run'lardaki replay istek/tamamlama sayısı ve terminal replay oranını raporlar. Seed'siz kayıtlar ve seçimin dışındaki replay'ler açık sınırlılık olarak belirtilir; oran genellenmez.
- Gerçek reference HTTP/worker T08 hedefli testinde healthy seed 11, faulty seed 29 ve faulty replay'i çalıştırıldı. Test veritabanındaki üç terminal run UUID'si, iki seed, `T08:faulty=2` tekrar ilişkisi ve kaynak→replay bağlantısı geçici CSV/özette doğrulandı. Ground truth yalnız bağımsız sınıflandırma karşılaştırmasında kullanıldı; Oracle karar girdisi yapılmadı.
- Testler ve kalite: ölçüm servis paketi 2/2; gerçek reference HTTP/worker T08 repeat+replay paketi 1/1; `scripts/measure_experiments.py --help`, ilgili Ruff ve `git diff --check` başarılı. Hız talimatına uygun olarak tam regresyon, migration ve Django kontrolleri tekrar çalıştırılmadı. Model, migration veya bağımlılık değişmedi.
- Devir: G055 insan clean-clone kayıtları nedeniyle REVIEW kalır. G059 REVIEW; G060 başlatılmadı ve kullanıcı inceleme onayı bekleniyor.

### G059 inceleme onayı · 2026-12-16

Kullanıcı G059 gerçek run tabanlı tekrar/replay ölçüm raporlamasını onayladı. G059 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `0e2f72d89725e6d684b0b781d15be6391c8cec76` olarak görev panosuna eklendi. G055, bağımsız clean-clone insan kayıtları tamamlanana kadar `REVIEW` kalır.

Devir: G060, opsiyonel Minimal Failure Story küçültme çekirdeğini ele alır.

## G060 — P2: Minimal Failure Story için tekrar çalıştırılabilir küçültme

- Tarih: 2026-12-16. Rol: Motor. Dal: `main`.
- `minimal_failure.py`, yalnız aynı `ViolationClass` döndüren yeni aday replay sonuçlarından olay gruplarını çıkaran sınırlı delta-debugging çekirdeğini ekler. Aday sonucu çağıranın normal worker ile çalıştırdığı `replay_candidate` fonksiyonundan gelir; salt timeline/log kırpımı başarı kabul edilmez.
- Sonuç; başlangıç ve azaltılmış olay sayısını, korunan orijinal indeksleri, her adayın yeniden üreme sonucunu ve durma nedenini taşır. `COMPLETE` yalnız denenen çıkarımlar için 1-minimal sonucu belirtir; küresel minimum iddiası yoktur.
- `MINIMAL_FAILURE_STORY_ENABLED=False` varsayılandır. `MINIMAL_FAILURE_STORY_MAX_ATTEMPTS` gerçek aday yürütmelerinin sert bütçesidir; `BUDGET_EXHAUSTED` veya `CANCELLED` sonucunda en son doğrulanmış aday döner ve minimal iddiası yapılmaz.
- Testler ve kalite: hedefli minimal failure paketi 3/3; ilgili Ruff ve `git diff --check` başarılı. Hız talimatına uygun olarak tam regresyon, migration ve Django kontrolleri tekrar çalıştırılmadı. Model, migration veya bağımlılık değişmedi.
- Devir: G055 insan clean-clone kayıtları nedeniyle REVIEW kalır. G060 REVIEW; G061 başlatılmadı ve kullanıcı inceleme onayı bekleniyor.

### G060 inceleme onayı · 2026-12-16

Kullanıcı G060 Minimal Failure Story küçültmesini onayladı. G060 `REVIEW → DONE` durumuna geçirildi; geliştirme commit'i `2cc49fbb11ff826d0351231543ef02f4f12c6c95` olarak görev panosuna eklendi. G055, bağımsız clean-clone insan kayıtları tamamlanana kadar `REVIEW` kalır.

Devir: G061, varsayılan kapalı isteğe bağlı politika-taslak öneri sınırını ele alır.

## G061 — P2: İsteğe bağlı LLM test politikası taslak önericisi

- Tarih: 2026-12-16. Rol: Platform. Dal: `main`.
- Bağımsız `llm_suggestions` modülü, yalnız çağıranın sağladığı OpenAPI belgesi ve kullanıcı iş kurallarından taslak ister; sağlayıcı SDK'sı, ağ isteği, kimlik bilgisi veya model bağımlılığı eklenmedi. Özellik varsayılan `LLM_POLICY_SUGGESTIONS_ENABLED=False` ve sağlayıcı yokken çevrimdışı no-op'tur.
- Dış sağlayıcı çağrısı ancak özellik açıkken ve her çağrıda açık `allow_external_data=True` izniyle mümkündür. Sağlayıcıya giden OpenAPI bağlamında authorization/token/cookie/password/secret/API-key adlı alanlar redakte edilir. Bu oturumda gerçek dış sağlayıcı çağrısı veya insan veri-gönderim onayı yapılmadı.
- Sağlayıcı dönüşü mevcut `validate_policy_definition()` sözleşmesiyle doğrulanır; geçersiz taslak `InvalidPolicyDraft` ile reddedilir. Geçerli `PolicyDraftSuggestion` yalnız bellek içi taslaktır; revision oluşturmaz, active policy'yi değiştirmez ve Oracle PASS/FAIL kararına katılmaz. İnsan incelemesi olmadan etkinleştirme yolu eklenmedi.
- Testler ve kalite: opsiyonel öneri paketi 5/5; mevcut politika doğrulama paketi 13/13. LLM kapalı P0 kapısı ayrıca kök 2, platform 298, referans SUT 76 ve ikinci SUT 9 olmak üzere 385 pytest ile geçti; üç Django check, üç migration-drift, Ruff ve `git diff --check` başarılı. Platform testinde mevcut `TestRun` sınıfı için bir PytestCollectionWarning vardır; test başarısızlığı değildir. Model, migration veya bağımlılık değişmedi.
- Devir: G055 insan clean-clone kayıtları nedeniyle REVIEW kalır. G061 REVIEW; yeni geliştirme başlatılmadı ve kullanıcı inceleme onayı bekleniyor.

## Manuel kabul turu — 2026-12-17

- Kullanıcı yerel arayüzden T08 healthy/faulty, faulty replay, Secondary SUT üzerindeki T16 ve senaryo uygunluğu akışlarını çalıştırdı; gözlenen sonuçlar beklenen sonuçlarla uyumluydu. Bu kayıt kullanıcı tarafından bildirilen manuel kabul sonucudur; otomatik test sonucu veya yeni bir geliştirme kanıtı değildir.
- T07 manuel koşusu iptal düğmesine yetişilemeden `COMPLETED / FAIL` ile bitti. `ACTIVE_AFTER_DELETE_DEADLINE` ihlali doğru kaydedildi ve `CLEANUP` adımı tamamlandı. Bu, T07 kusur tespiti ve normal cleanup için gözlemdir; çalışan koşunun kullanıcı arayüzünden iptali başarıyla doğrulanmış sayılmaz.
- Mevcut otomatik kapsam incelendi, bu oturumda yeniden çalıştırılmadı: `platform/apps/executions/tests/test_models.py::test_worker_honors_cancel_after_inflight_create_and_cleans_only_returned_id`, CREATE çağrısı sırasında çalışan run'a iptal isteği verildiğinde `CANCELLED / CANCEL_REQUESTED`, `cleanup_state=COMPLETED`, yalnız run'a ait dönen kimliğin temizlenmesi, sonraki adımın `CANCELLED` olması ve lease'in silinmesini doğrular. `platform/apps/dashboard/tests/test_runs.py::test_run_cancel_form_marks_queued_run_cancelled`, CSRF korumalı iptal formunun kuyruktaki koşuyu `CANCELLED` durumuna geçirip `test_outcome` alanını boş bıraktığını doğrular. Kuyruktaki iptal bu ikinci testte `cleanup_state=SKIPPED / NOT_STARTED` yoludur; çalışan koşu cleanup'ının kanıtı değildir.
- Önceki gerçek doğrulama kayıtları: G035 odaklı paket 53/53, tam regresyon 263 pytest başarılı; kapsamlı devralma denetiminde G035 hedefli paket 29/29 ve seçilmiş gerçek HTTP worker/T08 kontrolleri 3/3 başarılıydı. Bu sayılar önceki oturumların sonuçlarıdır; bu manuel kabul turunda tekrar çalıştırılmadılar.
- Açık manuel doğrulama: RUNNING durumunda iptal düğmesine basılması ve sonrasında UI üzerinden cleanup sonucunun görülmesi henüz kanıtlanmadı. T07'nin planlı bekleme penceresi yaklaşık 3.2 saniye olsa da ayrıntı ekranındaki iki saniyelik durum polling'i ve sayfa etkileşimi, iptal için pratikte dar bir pencere bıraktı. Ayrıntı ekranı `cleanup_state` ve `cleanup_result` alanlarını göstermiyor; bunlar terminal koşudan sonra Rapor ekranındaki JSON indirmede mevcut. Bu iki arayüz kullanılabilirlik noktası kayda alındı, bu oturumda değişiklik yapılmadı.

## Arayüz tasarım iterasyonu 1 — 2026-12-17

- Referans incelemesi: Masaüstündeki `YamaSirasi` projesinin yalnız okunur UI kaynakları incelendi. DataJourney'ye birebir kopya yapılmadan; koyu nötr yüzeyler, sıcak açık vurgu, ince sınırlar, yoğunluk odaklı sabit yan navigasyon, ölçülü kart hiyerarşisi ve responsive yerleşim yaklaşımı kendi test-yürütme bağlamına uyarlandı. YamaSirasi dosyalarında değişiklik yapılmadı.
- `platform/static/css/base.css` baştan düzenlendi. Merkezi renk/boşluk/durum tokenları; masaüstü yan navigasyon ve mobil yatay menü; görünür focus, reduced-motion, responsive grid, tablo kaydırma, form alanları, button, kart, meter ve PASS/FAIL/PENDING/CANCELLED gibi durum rozetleri eklendi. Yeni bağımlılık veya frontend framework eklenmedi.
- `base.html`, giriş, dashboard, hedef, politika, senaryo, koşu listesi/ayrıntısı, timeline ve rapor ekranları bütüncül bir visual shell ile yenilendi. Mevcut URL'ler, formlar, CSRF, owner-scope, API uçları, worker polling veri öznitelikleri, replay ve iş kuralları korunmuştur. Yürütme durumu ile ürün outcome'u arayüzde ayrı sunulmaya devam eder.
- Doğrulama: dashboard ve evidence template akışları ile ilgili paket `17/17` geçti; `python platform/manage.py check` başarılı; `git diff --check` temiz. Canlı yerel servisler yeniden başlatıldı ve üç `/health/` endpointi `HTTP 200` döndü. Tarayıcıda yenilenen giriş ekranı görsel olarak incelendi. Kimlik doğrulamalı sayfaların görsel incelemesi, kullanıcı geri bildirimiyle yapılacak sonraki tasarım turuna bırakıldı.
- Devir: Bu ilk görsel iterasyondur. Kullanıcı tarayıcıda dashboard, hedef/politika/senaryo, koşu ve rapor ekranlarını gözden geçirdikten sonra renk yoğunluğu, bilgi yoğunluğu veya responsive ayrıntılar için hedefli revizyon yapılacaktır.

## Arayüz tasarım iterasyonu 2 — 2026-12-17

- Referanslar yalnız okunur incelendi: YamaSirasi'nın `#0a0a0a`, `#0e0e0e`, `#c7c0b3`, `#292824`, `#f2968d`, `#e7c380` ve `#eab395` tabanlı sıcak koyu paleti DataJourney'nin ortak tokenlarına alındı. `emlak_backend` içindeki “Taşınmazımı Satmak İstiyorum” butonunun ölçülü hover yükselmesi, yumuşak geçişi ve ince hareketli kenarlık davranışı DataJourney butonlarına kendi paletiyle uyarlandı. Referans projelerde değişiklik yapılmadı.
- Genel bakış rotası, şablonu ve sol menü girişi kaldırıldı. Kimliği doğrulanmış `/` isteği ve giriş sonrası varsayılan yönlendirme `/targets/` adresine gider; anonim kullanıcılar giriş sayfasına yönlendirilir. Logo da Hedefler sayfasına bağlanır.
- Ortak shell, giriş, Hedefler, Politikalar, Senaryolar, Koşular, ayrıntı, zaman çizelgesi ve rapor şablonları sadeleştirildi. Sloganlar, üst etiketler ve tekrar eden açıklamalar kaldırıldı; gerekli kanıt sınırı uyarısı, form yardım metinleri ve doğrulama hataları korundu. Giriş alanları ve hedef form etiketleri Türkçeleştirildi.
- Form boyutları, checkbox grupları, tablolar, satır içi işlemler ve status badge'leri ortak CSS ile hizalandı. Badge içindeki dekoratif durum noktaları kaldırıldı; yürütme durumu ile ürün sonucu ayrı alanlar olarak kalır.
- Django mesajları artık yerleşimi itmeyen, sağ altta görünen ve kapatılabilen toast'lardır. Başarı/bilgi mesajları 4.6 saniye sonra kaybolur; hata mesajları kullanıcı kapatana kadar kalır.
- Kullanıcının sağladığı `martin-martz-xA4v5VqLATs-unsplash.jpg`, `platform/static/img/` altına eklendi. Tüm sayfalarda sabit, ekranı kaplayan ve %50 koyulaştırılmış ortak arka plan olarak kullanılır.
- Doğrulama: Dashboard/auth hedefli paketi `13/13` geçti; `python platform/manage.py check`, ilgili Ruff ve `git diff --check` başarılı. Yerel kontrol için servisler farklı portlarda başlatıldı: platform `8010`, Reference SUT `8011`, Secondary SUT `8012`; platform kökü `302`, CSS `200`, arka plan JPEG'i `200` döndü. Önceki worker veritabanı kilidini korumak için bu kontrol oturumunda yeni worker başlatılmadı.
