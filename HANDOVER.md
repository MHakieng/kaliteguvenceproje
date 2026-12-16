# DataJourney ekip devri

DataJourney, sentetik kullanıcı verisinin oluşturma, güncelleme ve silme sonrasında farklı sistem görünümlerinde tutarlı kalıp kalmadığını test eder. Silme yayılımı, verinin yeniden görünmesi, eski sürümün güncel veriyi ezmesi, yakınsama ve geçici arıza sonrası toparlanma başlıca senaryolardır.

## Mevcut durum

- G001–G060 onaylandı. G055, iki bağımsız clean-clone insan kaydı için REVIEW'de kalır. G061 — varsayılan kapalı, insan onaylı politika taslak sınırı inceleme sırasındadır; bu teslimden sonra ek geliştirme başlatılmayacaktır.
- Python 3.12.12, Django 5.2 LTS, DRF, Django ORM, SQLite, httpx, Django Templates ve gerektiğinde vanilla JavaScript kullanılıyor. Test araçları pytest, pytest-django ve Ruff. Geliştirme yerel Git ile yapılır ve ekip GitHub deposu üzerinden paylaşır.
- Üç ayrı Django projesi loopback üzerinden haberleşir. Platform, SUT veritabanlarına doğrudan erişmez.

| Proje | Port | Sorumluluk |
| --- | --- | --- |
| `platform` | 8000 | Hedef kaydı ve capability snapshot, politika ve senaryo revizyonları, REST, kuyruk, worker ve koşu gözlemleri |
| `sut_reference` | 8001 | Profil REST API, transactional outbox, dispatcher, primary/cache/search SQLite görünümleri ve token korumalı test kontrolü |
| `sut_secondary` | 8002 | Ayrı SQLite üzerinde üye CRUD ve black-box gözlem |

Platformda `targets` bağlantı ayarlarını yönetir. `policies` kural tanımlarını ve sabit politika revizyonlarını tutar. `scenarios` katalog, DSL, revizyon ve planlama işlerini yapar. `executions` koşu API’si, lease, adımlar, polling, fault, iptal ve cleanup sahibidir. `evaluations`, `evidence` ve `dashboard` ilerideki Oracle, rapor ve UI çalışmalarını barındırır. `platform/common` paylaşılan veri sözleşmeleri, izinli HTTP ve adapterları içerir.

## İlk çalıştırma

Klonladıktan sonra işletim sisteminize uygun komutları proje kökünde çalıştırın. `setup` bağımlılıkları kurar ve platform, referans SUT’nin üç SQLite alias’ı ve ikinci SUT için migration uygular. Eksik `.env` dosyasını `.env.example` üzerinden oluşturur.

### macOS

Homebrew ve pyenv ile Python 3.12.12 kurulum örneği:

```bash
git clone https://github.com/MHakieng/kaliteguvenceproje.git
cd kaliteguvenceproje
brew install pyenv
pyenv install -s 3.12.12
pyenv exec python scripts/local.py setup
./.venv/bin/python platform/manage.py load_scenario_catalog
./.venv/bin/python scripts/local.py start --worker
```

Ayrı terminalde proje kökünden `./.venv/bin/python scripts/local.py smoke` çalıştırın. İlk platform kullanıcısı için `./.venv/bin/python platform/manage.py createsuperuser` komutunu kullanabilirsiniz.

### Windows

```powershell
python scripts/local.py setup
$python = '.\.venv\Scripts\python.exe'
& $python platform/manage.py migrate --noinput
& $python platform/manage.py load_scenario_catalog
& $python scripts/local.py start --worker
```

Referans SUT test kontrolü için yerel `.env` içinde `LOCAL_TEST_MODE=True` ve `SUT_REFERENCE_TEST_TOKEN` için yerel bir değer tanımlayın. Hedef kaydında yalnız değişken adını saklayın. SUT migration’ları değiştiğinde `setup` tekrar çalıştırılabilir. Ayrı terminalde `& $python scripts/local.py smoke` ile üç HTTP servisini kontrol edin. `Ctrl+C` denetleyicinin başlattığı süreçleri durdurur. Portlar ve ayrıntılı kurulum [README.md](README.md) dosyasında.

## Testler

macOS:

```bash
./.venv/bin/python -m pytest -q
for project in platform sut_reference sut_secondary; do
    ./.venv/bin/python -m pytest -q -o "pythonpath=$project" --ds=config.settings.test "$project" || break
    ./.venv/bin/python "$project/manage.py" check || break
    ./.venv/bin/python "$project/manage.py" makemigrations --check --dry-run || break
done
./.venv/bin/ruff check .
```

Windows:

```powershell
& $python -m pytest -q
foreach ($project in 'platform', 'sut_reference', 'sut_secondary') {
    & $python -m pytest -q -o "pythonpath=$project" --ds=config.settings.test $project
    if ($LASTEXITCODE) { break }
    & $python "$project/manage.py" check
    & $python "$project/manage.py" makemigrations --check --dry-run
}
& .\.venv\Scripts\ruff.exe check .
```

Windows geçici klasörü erişimi kısıtlıysa platform pytest çağrısına `--basetemp=.pytest_cache/platform-tests` ekleyin. Katalog testleri JSON sözleşmesini doğrular. Gerçek HTTP testleri ayrı Django süreçleri ve izole test veritabanları kullanır.

## Devralırken dikkat edilecekler

- Katalog `scenario_catalog/` altında 12 P0 ve 4 P1 senaryosunu içerir. Beklenen sonuçlar `docs/experiments/ground_truth.json` dosyasında bağımsız tutulur. Yükleyici, değişmeyen tanıma tekrar revizyon açmaz.
- Worker; temel CRUD, kontrollü fault/dispatch, monotonic polling ve koşuya özel cleanup çalıştırır. T08 sağlıklı ve kusurlu sıraları gerçek referans HTTP gözlemleriyle doğrulandı. `EVALUATE` ve ürün kararları G036–G041'de bağlandı. T14 erişilemeyen search gözlemi `UNAVAILABLE/UNKNOWN` olarak korunur ve R1 `INCONCLUSIVE` üretir; T16 secondary black-box create-delete-read ile doğrulandı. G056 T06 cache deadline ve T11 run-scoped non-idempotent duplicate akışlarını, G057 T13 recovery failure ile T15 healthy/faulty reorder akışlarını gerçek reference HTTP/worker testinde bağladı. G058, mevcut dashboard'da owner-scoped koşu filtreleri, sayaç özeti, erişilebilir klavye/focus ve polling hata durumlarını ekledi. G059 ölçüm CSV'sine dondurulmuş seed ve deneme numarasını, özete seçilen gerçek run'lar için case tekrarları/outcome dağılımı/replay oranını ekledi; gerçek terminal UUID verilmeden kalıcı deney sonucu üretilmez. G060 varsayılan kapalıdır; normal worker ile yeniden yürütülen adaylardan yalnız aynı ihlal sınıfını üretenleri korur ve bütçe/iptalde minimal iddiası yapmaz. G061 varsayılan kapalıdır; redakte edilmiş OpenAPI ve kullanıcı iş kuralları açık izin olmadan sağlayıcıya gönderilmez, dönen taslak etkin policy veya Oracle kararı olmaz. G055 için iki bağımsız clean-clone kaydı release checklist'te dış doğrulama olarak bekler.
- `execution_state` işleyişi, `test_outcome` ürün kararını gösterir. Cleanup hata ayrıntısı ayrıdır. Referans olay izi reset öncesinde `cleanup_result.event_trace` altında korunur. G042 bu izi kanıt tabakasına bağlayabilir. Black-box cleanup yalnız CREATE yanıtında kaydedilen kimlikleri kullanır. Belirsiz CREATE ve doğrulanamayan cleanup hedefi bloke eder. Gözlemler ve adım kayıtları korunur.
- [TASKS.md](TASKS.md) görev durumlarının kaynağıdır. İnceleme sonrası DONE, geliştirme tesliminde REVIEW kullanın. [PROGRESS.md](PROGRESS.md) dosyasına kararları, çalıştırılan komutları, gerçek sonuçları ve devri ekleyin. G036–G061 yeni ekip üyesine aittir.

## Kaynaklar ve kalan aşamalar

- [Django Teknik Mimari V2](docs/technical/DataJourney_Django_Teknik_Kapsam_Mimari_V2.pdf) teknik sözleşmeler, özellikle 10–12 ve 19–22. bölümler.
- [Ana Kapsam V4](docs/product/DataJourney_Proje_Ana_Kapsam_Master_V4.pdf) ürün kapsamı, T01–T16 ve kabul ölçütleri.
- [Nihai Kapsam V3.1](docs/product/DataJourney_Nihai_Kapsam_Raporu_V3_1.pdf) önceki kapsam ve kararların bağlamı.

G036–G041 Oracle çekirdeği, R1–R5 ve karar kaydı. G042–G045 kanıt, timeline, rapor ve replay. G046–G049 senaryo kabulü. G050 temel template shell/hedef/politika/senaryo, G051 run başlatma/durum/sonuç, G052 timeline/report/replay ekranlarını sağlar. G053 gerçek run tabanlı ölçüm altyapısını, G054 tam P0 regresyon/smoke kapısını, G055 teslim/devir belgelerini, G056 T06/T11 ve G057 T13/T15 P1 gerçek senaryo çiftlerini, G058 dashboard UX iyileştirmelerini sağlar. G059, bu ölçümlerde gerçek UUID/seed/deneme ve replay tamamlanma bağlarını özetler. G060, normal worker aday replay'iyle doğrulanan, opsiyonel ve bütçeli Minimal Failure Story küçültmesidir. G061, dış sağlayıcıya açık izinli/redakte edilmiş girdiyle sınırlı, etkinleşmeyen politika taslağı önerisidir.
