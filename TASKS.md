# DataJourney — TASKS.md

> **Görev yönetimi dosyası**
> **Durum:** Güncel görev durumları aşağıdaki durum panosundadır.
> **Teknoloji:** Django + Django REST Framework + Django Templates/HTML/CSS + gerektiği kadar vanilla JavaScript. React, FastAPI, Pydantic, Celery, Redis, LLM çekirdek teknoloji değildir.
> **Ekip:** 3 kişi · hedef süre 4–6 hafta · **61 görev: 55 P0, 4 P1, 2 P2.**
> **Codex'e yalnızca “G004’ü yap” demeden önce bu dosya ile aşağıdaki kaynak dokümanları okutun.**

## 0. BU DOSYAYI OKUMADAN GÖREVE BAŞLAMA — Repo işleyiş sözleşmesi

`TASKS.md` proje kökündeki resmî görev panosudur. Ekip GitHub’daki paylaşılan `main` dalını esas alır. `PROGRESS.md` yapılan işlerin, kontrollerin ve açık konuların geçmişini tutar.

**Kaynak önceliği:** (1) Kullanıcının son açık kararları, (2) `docs/technical/DataJourney_Django_Teknik_Kapsam_Mimari_V2.pdf`, (3) `docs/product/DataJourney_Proje_Ana_Kapsam_Master_V4.pdf`, (4) `docs/product/DataJourney_Nihai_Kapsam_Raporu_V3_1.pdf`, (5) `TASKS.md` görev uygulama kuralları. Gerçek kapsam veya mimari değişikliği gerekiyorsa kullanıcı kararı alınır.

**Git akışı:** Proje deposunda çalış. Görev tesliminde kodla birlikte görev panosu ve geliştirme günlüğü değişikliklerini paylaş. Yalnızca gerçekten gerçekleşen commit, inceleme ve test adımlarını kaydet.

### 0.1 Görev yaşam döngüsü

`TODO` → `IN_PROGRESS` → `REVIEW` → `DONE`; gerekiyorsa `BLOCKED` (gerekçe zorunlu) veya `REWORK` (incelemeden döndü). `DONE` **Codex’in kendi beyanıyla oluşmaz**: Kod+test kanıtı kullanıcı tarafından burada paylaşılıp incelendikten, inceleme onayı alındıktan sonra `DONE` yapılır. Kanıt olmadan asla tamamlandı işaretleme.

- **Görev alma:** `git status` ile çalışma ağacını kontrol et. Bağımlılıklar `DONE` ise koordinatör ile görevi ayır. Koordinatör `main` üzerinde `IN_PROGRESS`, sorumlu ve branch bilgisini küçük bir yerel commit ile kaydeder. Sonra görev branch’ine geçilir. İstisnalar ekibin yazılı onayıyla ADR’ye kaydedilir.
- **Çalışma:** Gerektiğinde `task/GNNN-kisa-ad` biçiminde yerel branch kullan. Görev kapsamı içinde kal. Zorunlu kapsam dışı değişikliğin nedenini önce kaydet. Çakışma varsa ekip aynı dosyadaki işi sıraya alır.
- **Görev teslimi:** Değişiklikleri yerel commit ile kaydet. `PROGRESS.md` kaydını ve aşağıdaki teslim şablonunu gerçek komutlarla doldur. Koordinatör `main` üzerinde `REVIEW`, branch ve varsa yerel SHA bilgilerini yazar. Test çalıştırılmadıysa `NOT_RUN` yaz.
- **İnceleme:** Ekip yerel diff, test logları ve kanıtları inceler. Düzeltme gerekiyorsa koordinatör `main` üzerinde `REWORK` yazar ve aynı görev ID’siyle devam edilir. Onaydan sonra ekip görev branch’ini yerelde ana branch’e birleştirir. Koordinatör onay, kanıt ve gerçek SHA ile `DONE` durumunu kaydeder.
- **Devam:** Yeni geliştirici önce durum tablosunu, son devri ve bağımlılıkları okur; en küçük ID’li `TODO` + bağımlılıkları `DONE` olan P0 görevi seçer. **Aynı anda birden fazla görevi ancak bağımsızlarsa** dağıtın. Sırf sıradaki sayı diye bağımlılığı geçmeyin.
- **Engel:** `BLOCKED` durumunda neden, etkilenen görevler, çözüm için sorumlu ve son deneme kaydedilir. Sessizce kapsam küçültülmez.
- **Plan değişikliği:** P0/P1/P2, endpoint, model veya sözleşme değişikliği yalnız kullanıcı onayı + `docs/adr/` kaydıyla yapılır. `TASKS.md` de güncellenir. **Durum tablosunun tek yazarı o anki ekip koordinatörüdür**; diğerleri ona inceleme/atama talebi iletir, çakışan doğrudan düzenlemeler yapmaz.

**Tek geçerli görev durumu `## 1. Durum Panosu` tablosundadır**; kartların içinde ayrıca statik TODO alanı tutulmaz. Bu sayede devreden kişiler tutarsız iki statü görmez. Ekip koordinatörü değişirse yeni sorumlu `Son Devir Kaydı`na yazılır.

**Önemli:** Görev tablosunun `Kişi` sütunundaki başlangıç değerleri **rol önerisidir**, gerçek atama değildir. SUT=referans/ikinci test sistemleri, Motor=adapter/worker/oracle/e2e, Platform=Django yönetim/API/UI, Ortak=üç kişilik kontrol. Görev sahipleri kişi adı girilene kadar atanmış sayılmaz.

### 0.2 Görevi teslim ederken zorunlu kanıt şablonu

```text
Görev: GNNN — [başlık]
Sorumlu / branch: ... / task/GNNN-...
Yerel commit SHA (varsa): ...
Değişen dosyalar: ...
Yapılan işler: ...
Çalıştırılan gerçek komutlar ve sonuçları: ...
Test özeti: PASS / FAIL / NOT_RUN (gerçek bilgi)
Migration durumu: ...
Örnek API yanıtı / çıktı / screenshot / run_id: ...
Bilinen sorun ve sınırlamalar: ...
TASKS.md değişikliği: TODO→IN_PROGRESS→REVIEW
İnceleyene sorulacak sorular: ...
```

**Her görev için asgari kalite:** İlgili Django projesinde `manage.py check`; model değiştiyse `makemigrations --check --dry-run` ve test DB migrate; ilgili `pytest`; ilgili `ruff check`; değişen endpoint için status/permission/validation testleri. Araç veya ortam eksikse niçin çalışmadığını dürüstçe yaz. `python manage.py runserver` tek başına test kanıtı değildir. **Bir görevin tamamlanması yalnız dosya oluşturmak değil, kabul ölçütlerinin ispatıdır.**

### 0.3 Codex'e bir görevi verme şablonu

```text
Bu repo DataJourney projesidir. Önce kökteki TASKS.md dosyasını ve içindeki kaynak önceliğini oku.
GNNN görevini uygula. Yalnızca bu görevin kapsamı ve zorunlu bağımlılık düzeltmeleri üzerinde çalış.
En son onaylı Django + DRF + Django Templates/HTML-CSS mimarisini uygula; FastAPI, Pydantic veya React ekleme.
Önce görev bağımlılıklarını ve mevcut Git durumunu denetle; eksikse tahminde bulunma, dur ve açıkla.
İşe başlamadan önce main üzerindeki TASKS.md durumunun koordinatörce IN_PROGRESS yapıldığını doğrula.
Bitince değişiklikleri ve gerçek test çıktılarını koordinatöre bildir; main üzerinde REVIEW durumuna
alınmasını iste. Kendin DONE yapma.
Görev sonunda değişen dosyaları, migrationları, çalıştırdığın test komutlarını, başarı/başarısızlıkları,
git commit SHA'sını, riskleri ve bana inceleme için gerekli kanıtları ver.
Yeni görev başlatma; onay bekle.
```

### 0.4 Ekip devri ve günlük başlangıç

**Güncel durum:** Resmî görev durumları için Durum Panosu’na, çalışma özeti ve inceleme kanıtı için `PROGRESS.md` dosyasına bak.

Her yeni oturumda `git status`, `PROGRESS.md`, Durum Panosu, Son Devir Kaydı, seçilen görev ve Teknik V2 belgesini sırayla incele. Aynı görevi ikinci kişi başlatmaz. Bağımsız paralel işler için iş dağıtımını kaydet.

### 0.5 Durum ve öncelik tanımları

- **P0:** Projenin kabulü için zorunlu çekirdek (T01–T05, T07–T10, T12, T14, T16 = 12 senaryo, R1–R5, API iki hedef, T08 gerçek imza, replay, deney).
- **P1:** Çekirdeğin ardından T06/T11/T13/T15, arayüz ve deney iyileştirmeleri.
- **P2:** Minimal Failure Story ve opsiyonel LLM. P0 bitmeden P2'ye girilmez.
- **S/M/L:** Göreceli iş büyüklüğü (yaklaşık S yarım gün, M 1 gün, L 1–2+ gün; kesin süre taahhüdü değil). Bu sınıflamaya göre P0 **kabaca en az 81 kişi-gün** eder. Üç kişi için 4 hafta (yaklaşık 60 kişi-gün) bu genişliği karşılamaz; 6 hafta (yaklaşık 90 kişi-gün) bile inceleme, sürpriz hata ve raporlama tamponu açısından sıkışıktır. Süre hedefi **riskli tahmindir**, garanti değil. G016 ve G035 sonrasında kalan iş ve gerçek hızı ölçerek kapsam/zaman kararını yeniden onaylatın; P2 hemen çıkarılır, P1 ertelenir, P0 azaltılacaksa kullanıcı kararı şarttır.

## 1. Durum Panosu — Bu tablo Git ile güncellenecek

**Kural:** Aşağıdaki tablo yalnızca gerçekten yapılmış işlemleri yansıtır. Örnek commit hash veya uydurma tamamlanma tarihi yazmayın.

| ID | Görev | Öncelik | Bağımlılık | Sorumlu rol (kişi atanınca değişir) | Durum | Branch / SHA |
|---|---|---|---|---|---|---|
| [G001](#g001) | Repo, kaynak belgeler ve ekip çalışma kuralları | P0 | — | Ortak | `DONE` | main |
| [G002](#g002) | Django bağımlılıkları, kalite araçları ve pytest altyapısı | P0 | G001 | Platform | `DONE` | main / c8cdcee |
| [G003](#g003) | Üç bağımsız Django+DRF projesinin iskeleti | P0 | G002 | Platform | `DONE` | main / 0a5f8fa |
| [G004](#g004) | Yerel kurulum, servis başlatma ve geliştirici kılavuzu | P0 | G003 | Platform | `DONE` | main / db6cb10 |
| [G005](#g005) | Normalize veri sözleşmesi, hata tipleri ve HTTP güvenlik temeli | P0 | G003 | Motor | `DONE` | main / c102907 |
| [G006](#g006) | Referans SUT çoklu SQLite, DB router ve projection modelleri | P0 | G003 | SUT | `DONE` | main / 423ecc2 |
| [G007](#g007) | Kullanıcı profil alan modeli, sürüm ve tombstone | P0 | G006 | SUT | `DONE` | main / 8c2e59b |
| [G008](#g008) | Transactional outbox ve consumer delivery modelleri | P0 | G007 | SUT | `DONE` | main / 487d52b |
| [G009](#g009) | Referans SUT profile CRUD REST ve HTTP sözleşmesi | P0 | G007, G008 | SUT | `DONE` | main / 8d019c8 |
| [G010](#g010) | Sağlıklı cache/search consumer ve sürüm koruması | P0 | G006, G008 | SUT | `DONE` | main / 2fc6ca3 |
| [G011](#g011) | Seçici event dispatcher ve delivery durum makinesi | P0 | G008, G010 | SUT | `DONE` | main / 44d9750 |
| [G012](#g012) | LOCAL_TEST_MODE korumaları ve yetenek bildirimi | P0 | G009 | SUT | `DONE` | main / 5a235e8 |
| [G013](#g013) | Run-scoped fixture reset, durum ve event trace gözlemi | P0 | G011, G012 | SUT | `DONE` | main / e34b7a5 |
| [G014](#g014) | Delivery HOLD/RELEASE uçları ve güvenilir T08 olay sırası | P0 | G011, G012, G013 | SUT | `DONE` | main / 62792a6 |
| [G015](#g015) | DROP/DUPLICATE/REORDER ve kusurlu consumer varyasyonları | P0 | G014 | SUT | `DONE` | main / 0851086 |
| [G016](#g016) | Geçici hata/restore ve referans SUT kabul paketi | P0 | G015 | SUT | `DONE` | main / 1e819d4 |
| [G017](#g017) | İkinci SUT: farklı şemalı bağımsız Django REST API | P0 | G003, G005 | SUT | `DONE` | main / e410c3b |
| [G018](#g018) | Platform Django app başlangıcı ve oturum yetkileri | P0 | G003, G005 | Platform | `DONE` | main / 1dba9e4 |
| [G019](#g019) | Target modeli, kayıt API’si ve hedef URL validasyonu | P0 | G018 | Platform | `DONE` | main / 838c9dc |
| [G020](#g020) | TargetAdapter protokolü, HTTP ve capability normalizasyonu | P0 | G005, G019 | Motor | `DONE` | main / 79023c4 |
| [G021](#g021) | Referans SUT adapterı ve gözlem/fault mapping | P0 | G016, G020 | Motor | `DONE` | main / d5421a3 |
| [G022](#g022) | İkinci SUT adapterı ve black-box özellik sınırı | P0 | G017, G020 | Motor | `DONE` | main / 5e85f7d |
| [G023](#g023) | LifecyclePolicy ve değiştirilemez revizyon modeli | P0 | G018 | Platform | `DONE` | main / 9136b5d |
| [G024](#g024) | Beş politika kuralı doğrulaması ve DRF/form girişi | P0 | G023, G005 | Platform | `DONE` | main / 0c192ad |
| [G025](#g025) | Senaryo/revizyon ORM ve güvenli DSL validasyonu | P0 | G018, G005 | Motor | `DONE` | main / a55c011 |
| [G026](#g026) | T01–T16 katalog seed ve bağımsız beklenen sonuç manifesti | P0 | G025, G024 | Motor | `DONE` | main / 2975886 |
| [G027](#g027) | Senaryo planlayıcı, capability kontrolü ve skip kararı | P0 | G020, G024, G026 | Motor | `DONE` | main / 1c1ced2 |
| [G028](#g028) | Platform REST katalog/hedef/politika ortak sözleşmeleri | P0 | G019, G024, G027 | Platform | `DONE` | main / 3598319 |
| [G029](#g029) | TestRun/RunStep/Observation/FaultAction/RunLease ORM | P0 | G018, G023, G025 | Motor | `DONE` | main / dda3f86 |
| [G030](#g030) | Koşu başlatma DRF API, frozen snapshot ve plan kontrolü | P0 | G027, G028, G029 | Motor | `DONE` | main / fd7a022 |
| [G031](#g031) | Tek worker, lease, hedef kilidi ve worker hatası toparlama | P0 | G029, G030 | Motor | `DONE` | main / 508277a |
| [G032](#g032) | Orchestrator ve temel CRUD/RESET step handlerları | P0 | G021, G022, G030, G031 | Motor | `DONE` | main / 1cd2741 |
| [G033](#g033) | Fault/sequence step handlerları ve yetenek güvenliği | P0 | G032, G021 | Motor | `DONE` | main / 4e5c105 |
| [G034](#g034) | Gözlem pollerı, deadline/monotonic zaman ve WAIT_UNTIL | P0 | G032, G005 | Motor | `DONE` | main / a569c4c |
| [G035](#g035) | Cleanup, cancel, retry güvenliği ve run durum geçişleri | P0 | G031, G032, G033, G034 | Motor | `DONE` | main / dddd5ec930969a9326715fa395df8b6c964c0216 |
| [G036](#g036) | LIFE-Oracle saf çekirdek, verdict modelleri ve aggregation | P0 | G005, G024, G029 | Motor | `DONE` | main / 60da0b20947f9549c44313c0f04bdd3e9c98b68e |
| [G037](#g037) | R1 DELETE_PROPAGATION ve R4 CONVERGENCE_DEADLINE | P0 | G034, G036 | Motor | `DONE` | main / f4bfa97e673e33fc43d09193e4e4fffd9c1794a3 |
| [G038](#g038) | R2 NO_RESURRECTION ve silme sonrası gözlem penceresi | P0 | G034, G036 | Motor | `DONE` | main / bcfc1ab4920aae0c373293d831ed0ac14a3d4de2 |
| [G039](#g039) | R3 NO_STALE_OVERWRITE ve sürüm sırası kanıtı | P0 | G034, G036 | Motor | `DONE` | main / 6f81383a14617bb81302535ada0c2366315bbca5 |
| [G040](#g040) | R5 RECOVERY_CONSISTENCY ve restore başlangıç kanıtı | P0 | G034, G036 | Motor | `DONE` | main / 538b28f569059419a94cb9b914ec0acec60a6c94 |
| [G041](#g041) | Oracle persistence, kural başına verdict ve run sonucu | P0 | G035, G036, G037, G038, G039, G040 | Motor | `DONE` | main / 51b75b6bfd9c2dcb55f04b454c0d73644719ec51 |
| [G042](#g042) | Kanıt depolama, korelasyon, event trace ve redaksiyon | P0 | G013, G034, G041 | Platform | `DONE` | main / 64c3242d2a39e1476d4eccda935f73f329ef4afa |
| [G043](#g043) | Nedensellik iddiasını aşmayan olay zaman çizelgesi | P0 | G042 | Platform | `DONE` | main / bc20e0b66480596018eff0a39cbbbf6d58bdf948 |
| [G044](#g044) | Sanitize JSON/HTML raporu ve frozen report snapshot | P0 | G042, G043 | Platform | `DONE` | main / fcc1d292e06b4dc5182cc7092f33f5015b992380 |
| [G045](#g045) | Gerçek yeni koşu oluşturan replay | P0 | G035, G042, G044 | Motor | `DONE` | main / 438135e53177c9e879a5336d72f37be8c8a3d3ba |
| [G046](#g046) | T01–T05: başarılı akış, gecikme ve timeout E2E | P0 | G016, G021, G026, G032, G034, G037, G041 | Motor | `DONE` | main / 04984e10236e01d6fd42a35a448fc4c4d1709bb8 |
| [G047](#g047) | T07/T09/T10/T12: kusur, sürüm, duplicate ve recovery E2E | P0 | G016, G021, G026, G033, G034, G037, G039, G040, G041 | Motor | `DONE` | main / a60840b45099852fc50fc0b22fa5c2c478c2f1ab |
| [G048](#g048) | T08 imza testi: gerçek resurrection ve sağlıklı karşı örnek | P0 | G014, G015, G016, G021, G026, G033, G034, G038, G041, G042, G043, G045 | Ortak | `DONE` | main / 35531b64f34f81fd44440352a89734b32469b743 |
| [G049](#g049) | T14, T16 ve unsupported capability uçtan uca kabulü | P0 | G017, G022, G026, G027, G032, G034, G041, G042 | Motor | `DONE` | main / b668ae8de17330981cb66beb37aa74b7b2e64109 |
| [G050](#g050) | Django Templates: temel shell, hedef/politika/senaryo ekranları | P0 | G018, G019, G024, G027, G028 | Platform | `DONE` | main / 535c79705f9c7ec9b949022267ef0bc1297b195e |
| [G051](#g051) | Django Templates: run başlatma, durum polling ve sonuç ekranı | P0 | G030, G035, G041, G050 | Platform | `DONE` | main / a4ef12182b1fcdaacd18c3d3e38c21328600f1bb |
| [G052](#g052) | Timeline/rapor/replay ekranları ve indirme akışı | P0 | G043, G044, G045, G051 | Platform | `DONE` | main / 1f26e63a461fc0cf79d9540f9f35830f5837f928 |
| [G053](#g053) | Deney baseline A/B, ground truth ve ölçüm raporu | P0 | G046, G047, G048, G049 | Motor | `DONE` | main / afb3b0db5f3421d03184f09dfd4e7b4bf0302190 |
| [G054](#g054) | P0 tam regresyon, güvenlik ve yeni geliştirici smoke kapısı | P0 | G004, G018, G046, G047, G048, G049, G050, G051, G052, G053 | Ortak | `DONE` | main / 6bac7067d6613d8619d987ff957c04d60953081e |
| [G055](#g055) | Repo teslimi, dokümantasyon ve ekip devir kontrolü | P0 | G054 | Ortak | `REVIEW` | main |
| [G056](#g056) | P1: T06 ve T11 ek senaryo çiftleri | P1 | G054 | Motor | `DONE` | main / 121bd7b4a1f17784b2ade9faaecaedfd0974db12 |
| [G057](#g057) | P1: T13 ve T15 ek recovery/reorder senaryoları | P1 | G054 | Motor | `DONE` | main / 3b666eb75c63a6fa16fe36b8335069f7a27cd0da |
| [G058](#g058) | P1: Dashboard UX, error states ve rapor iyileştirmeleri | P1 | G055 | Platform | `DONE` | main / a772911b341b82837a559c75335375d25fc3d3aa |
| [G059](#g059) | P1: Çoklu tekrar deneyleri ve ölçüm sağlamlaştırma | P1 | G053, G054 | Motor | `DONE` | main / 0e2f72d89725e6d684b0b781d15be6391c8cec76 |
| [G060](#g060) | P2: Minimal Failure Story için tekrar çalıştırılabilir küçültme | P2 | G045, G048, G055 | Motor | `DONE` | main / 2cc49fbb11ff826d0351231543ef02f4f12c6c95 |
| [G061](#g061) | P2: İsteğe bağlı LLM test politikası taslak önericisi | P2 | G024, G055 | Platform | `REVIEW` | main |

## 2. Ayrıntılı görev kartları

Her kartın **iş tanımı, dokunulacak dosyalar, kabul ölçütü ve inceleme çıktısı** vardır. Dosya yolları Django V2 mimari önerisinin başlangıç konumlarıdır; küçük isim farkı ancak gerekçeli bir ADR ile değiştirilebilir. Bazı dosyalar daha önce oluşmuş olabilir; görev başlarken önce mevcut kodu incele, aynı modeli/endpointi ikinci kez oluşturma.

## F0 — Temel kurulum

<a id="g001"></a>
### G001 — Repo, kaynak belgeler ve ekip çalışma kuralları

- **Öncelik:** P0 · **Rol:** Ortak · **Tahmini büyüklük:** S · **Bağımlılık:** Yok.
- **Yapılacak iş:** Yerel Git deposunun klasör iskeletini kur. TASKS.md dosyasını kökte, üç teknik ve ürün PDF’sini docs/ altında sakla. README, .gitignore, .env.example, PROGRESS.md ve yerel görev/inceleme akışını hazırla. Yalnızca mevcut uygulama durumunu belgele.
- **İlgili dosya/klasörler:** `README.md; TASKS.md; PROGRESS.md; .gitignore; .env.example; docs/product/; docs/technical/; docs/adr/`.
- **Kabul ölçütü:** Repo yeni klonda belgeleri açar; `.env`, `*.sqlite3`, token ve yerel kanıt dosyaları Git tarafından izlenmez. Belgeler arasında teknoloji önceliği açık.
- **İncelemeye gönderilecek kanıt:** Temiz `git status`, `git ls-files`, repo ağaç özeti, commit SHA.

<a id="g002"></a>
### G002 — Django bağımlılıkları, kalite araçları ve pytest altyapısı

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** S · **Bağımlılık:** G001.
- **Yapılacak iş:** Django 5.2 LTS uyumlu güncel patch, DRF, httpx, pytest, pytest-django, Ruff ve gerekirse Faker sürümlerini pinle; Python sürümünü sabitle. Django test ayarlarını ve temel CI kalite komutlarını belirle. FastAPI/Pydantic/React/Celery ekleme.
- **İlgili dosya/klasörler:** `pyproject.toml; requirements*.txt veya kilit dosyası; pytest.ini; ruff yapılandırması; README.md`.
- **Kabul ölçütü:** `python -m pip install ...`, `pytest --version`, `ruff check .` komutları temiz ortamda çalışır; sürüm listesi kaydedilir.
- **İncelemeye gönderilecek kanıt:** Pinlenmiş bağımlılık listesi, ortam komutları ve gerçek çalıştırma çıktıları.

<a id="g003"></a>
### G003 — Üç bağımsız Django+DRF projesinin iskeleti

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G002.
- **Yapılacak iş:** `platform`, `sut_reference`, `sut_secondary` Django projelerini ve asgari settings/urls/health endpoint düzenini oluştur. Her biri ayrı port ve ayrı DB kullanacak. Platformda Django Templates altyapısı tanımlı olsun.
- **İlgili dosya/klasörler:** `platform/config/; sut_reference/config/; sut_secondary/config/; */manage.py; */tests/`.
- **Kabul ölçütü:** Üç ayrı `manage.py check` ve `GET /health/` başarılı; servisler birbirinin Django modellerini import etmez.
- **İncelemeye gönderilecek kanıt:** 3 health yanıtı, proje ağaç çıktısı ve check sonuçları.

<a id="g004"></a>
### G004 — Yerel kurulum, servis başlatma ve geliştirici kılavuzu

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G003.
- **Yapılacak iş:** Örnek çevre değişkenlerini, 8000/8001/8002 portlarını ve platform worker sürecini başlatma/durdurma akışını tanımla. Scriptler yanlış port, eksik environment ve migration hatasını açık raporlasın; daha sonra gelecek app migrationlarını destekleyebilsin.
- **İlgili dosya/klasörler:** `scripts/local.py; .env.example; README.md`.
- **Kabul ölçütü:** Temiz kurulum yönergeleri tekrarlanabilir; scripts hata durumunda başarı mesajı basmaz. Windows kullanımı varsayılmıyorsa sınırı yaz.
- **İncelemeye gönderilecek kanıt:** Kurulum logu, health smoke sonucu, varsa bilinen eksikler.

<a id="g005"></a>
### G005 — Normalize veri sözleşmesi, hata tipleri ve HTTP güvenlik temeli

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G003.
- **Yapılacak iş:** ORM bağımsız `EntityRef`, `NormalizedObservation`, `EventTraceRecord`, `RuleVerdict` gibi dataclass/TypedDict sözleşmelerini ve sabit enumları tanımla. `ABSENT` ile `UNAVAILABLE` farkını; wall-clock zaman ile monotonic elapsed ayrımını belirt. Outbound HTTP için timeout, redirect kapalı, localhost allowlist ve header redaksiyonu temelini kur.
- **İlgili dosya/klasörler:** `platform/common/schemas/; common/http/; common/clocks/; common/security/; platform/tests/unit/`.
- **Kabul ölçütü:** Sözleşme dönüşüm ve URL izin testleri geçer; izinli localhost dışına çağrı reddedilir; token loga yazılmaz.
- **İncelemeye gönderilecek kanıt:** Model şema örnekleri, normalizasyon ve SSRF/timeout test çıktıları.

## F1 — Referans SUT

<a id="g006"></a>
### G006 — Referans SUT çoklu SQLite, DB router ve projection modelleri

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** L · **Bağımlılık:** G003.
- **Yapılacak iş:** `primary/default`, `cache_db`, `search_db` için üç bağımsız SQLite alias ve migration router kur. `CacheProfile`, `SearchProfile` modellerini ilgili aliaslara yerleştir; veritabanları arasında FK ve tek transaction varsayma.
- **İlgili dosya/klasörler:** `sut_reference/config/settings/; config/db_router.py; apps/projections/models.py; migrations/`.
- **Kabul ölçütü:** Her alias için migrate olur; model doğru DB üzerinde bulunur, yanlış DB üzerinde oluşmaz; Django multi-DB testleri mevcut.
- **İncelemeye gönderilecek kanıt:** Her DB migration listesi ve router test kanıtı.

<a id="g007"></a>
### G007 — Kullanıcı profil alan modeli, sürüm ve tombstone

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** M · **Bağımlılık:** G006.
- **Yapılacak iş:** `ProfileRecord` UUID/sentetik e-posta/sürüm/ACTIVE-DELETED/timestamp alanları ve create-update-delete servislerini oluştur. Delete, primary üzerinde sürümü artıran tombstone yazmalı; fiziksel tüm veri silindi iddiası yok.
- **İlgili dosya/klasörler:** `sut_reference/apps/accounts/{models.py,services/,tests/}; migrations/`.
- **Kabul ölçütü:** Create v1, update v2, delete v3; silinmiş profilde business read ACTIVE göstermiyor; yanlış güncelleme durumu testle reddediliyor.
- **İncelemeye gönderilecek kanıt:** Django model/servis test çıktıları, örnek durum geçişleri.

<a id="g008"></a>
### G008 — Transactional outbox ve consumer delivery modelleri

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** L · **Bağımlılık:** G007.
- **Yapılacak iş:** OutboxEvent, EventDelivery (ayrı event_id ve delivery_id) ve primary işlemle aynı `transaction.atomic(default)` içindeki olay yazımını gerçekleştir. Cache/search için bağımsız delivery kayıtları oluştur; rollback davranışını test et.
- **İlgili dosya/klasörler:** `sut_reference/apps/outbox/{models.py,services/,tests/}; accounts/services/`.
- **Kabul ölçütü:** Profil yazma ve outbox beraber commit/rollback olur; her event için hedef consumer delivery kayıtları oluşur; HTTP çağrısı DB transaction içinde çalışmaz.
- **İncelemeye gönderilecek kanıt:** Atomicity ve rollback testleri, DB kayıt örneği.

<a id="g009"></a>
### G009 — Referans SUT profile CRUD REST ve HTTP sözleşmesi

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** M · **Bağımlılık:** G007, G008.
- **Yapılacak iş:** DRF üzerinde POST/PATCH/DELETE/GET `/api/v1/profiles/` endpointlerini oluştur. JSON hata kodları, sentetik test sahipliği, idempotency/correlation ID alanları ve DELETE yanıtının yalnız primary+outbox anlamı belirlensin.
- **İlgili dosya/klasörler:** `sut_reference/apps/accounts/{serializers.py,views.py,urls.py,permissions.py,tests/}`.
- **Kabul ölçütü:** APIClient ile create/update/delete/read ve geçersiz payload testleri; 200/204 DELETE hiçbir zaman tüm kopyaların temizliğini garanti ettiğini söylemez.
- **İncelemeye gönderilecek kanıt:** Örnek request/response ve HTTP contract testleri.

<a id="g010"></a>
### G010 — Sağlıklı cache/search consumer ve sürüm koruması

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** L · **Bağımlılık:** G006, G008.
- **Yapılacak iş:** Projection event handlerlarını sağlıklı davranışla yaz: idempotent duplicate, daha eski sürümün reddi, silme tombstone bilgisinin korunması. CACHE/SEARCH ayrı DB aliaslarında güncellensin.
- **İlgili dosya/klasörler:** `sut_reference/apps/outbox/services/consumers/; apps/projections/services/; tests/`.
- **Kabul ölçütü:** Update(v2), Delete(v3) sonrası geç gelen v2 sağlıklı consumer tarafından ACTIVE yapamaz; aynı delivery tekrarında yan etki yok.
- **İncelemeye gönderilecek kanıt:** Tombstone, sürüm gerileme ve idempotency test raporu.

<a id="g011"></a>
### G011 — Seçici event dispatcher ve delivery durum makinesi

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** L · **Bağımlılık:** G008, G010.
- **Yapılacak iş:** PENDING/HELD/DELIVERED/DROPPED/FAILED teslim durumlarını işleyen dispatcher kur. HELD olan bir delivery diğer deliveryleri FIFO baştan engellememeli. Event ID ile delivery ID ayrımı korunmalı; kontrollü dispatch çağrısı bulunmalı.
- **İlgili dosya/klasörler:** `sut_reference/apps/outbox/services/dispatcher.py; models.py; tests/`.
- **Kabul ölçütü:** Update(v2) search HELD iken Delete(v3) search işlenebilir; teslim durumları tutarlı ve her consumer ayrı.
- **İncelemeye gönderilecek kanıt:** Seçici dispatch entegrasyon testi ve olay akış kaydı.

<a id="g012"></a>
### G012 — LOCAL_TEST_MODE korumaları ve yetenek bildirimi

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** M · **Bağımlılık:** G009.
- **Yapılacak iş:** `testcontrol` uygulamasında local-only routing, test token/permission, belirli host ve port izinleri, capability endpointi oluştur. Test hooklar production ayarında URL düzeyinde kapalı olmalı.
- **İlgili dosya/klasörler:** `sut_reference/apps/testcontrol/{permissions.py,urls.py,views.py,tests/}; config/urls.py`.
- **Kabul ölçütü:** LOCAL_TEST_MODE=False iken `/test-control/` 404; test mode açık olsa da token olmadan destructive istek 403.
- **İncelemeye gönderilecek kanıt:** Yetki negatif testleri ve capabilities örneği.

<a id="g013"></a>
### G013 — Run-scoped fixture reset, durum ve event trace gözlemi

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** L · **Bağımlılık:** G011, G012.
- **Yapılacak iş:** Sadece run tarafından üretilen sentetik profilleri temizleyen reset; primary/cache/search `/state/` gözlemi ve correlation filtreli `/events/` izleri ekle. Veri yok/erişilemiyor ayrımını kaydet.
- **İlgili dosya/klasörler:** `sut_reference/apps/testcontrol/services/{reset.py,observation.py}; views.py; tests/`.
- **Kabul ölçütü:** Başka run fixtureı resetle silinmez; component state versiyonu görünür; UNAVAILABLE/ABSENT ayrımı korunur.
- **İncelemeye gönderilecek kanıt:** İki run fixture izolasyonu ve gözlem testleri.

<a id="g014"></a>
### G014 — Delivery HOLD/RELEASE uçları ve güvenilir T08 olay sırası

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** L · **Bağımlılık:** G011, G012, G013.
- **Yapılacak iş:** Seçili delivery için hold/release HTTP uçları ekle. v2 update delivery HELD tutulurken v3 delete delivery işlenebilsin; sonra v2 release edilsin. ACK/event IDs aynı run altında izlenebilsin.
- **İlgili dosya/klasörler:** `sut_reference/apps/testcontrol/services/deliveries.py; views.py; outbox/dispatcher.py; tests/`.
- **Kabul ölçütü:** Gerçek ORM üzerinde hold(v2)→delete(v3)→release(v2) sırası kanıtlanıyor; sahte önceden hazırlanmış JSON ile test geçmiyor.
- **İncelemeye gönderilecek kanıt:** Delivery trace ve bağımsız SUT testi.

<a id="g015"></a>
### G015 — DROP/DUPLICATE/REORDER ve kusurlu consumer varyasyonları

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** L · **Bağımlılık:** G014.
- **Yapılacak iş:** Kontrollü drop/duplicate/reorder işlemlerini ve adlandırılmış kusurlu stratejileri uygula (ör. stale_update_after_delete, ignore_version_on_update). Kusur seçimi görünür, bounded ve run-scope olmalı; random davranış kullanma.
- **İlgili dosya/klasörler:** `sut_reference/apps/testcontrol/services/faults.py; outbox/services/variants.py; tests/`.
- **Kabul ölçütü:** Her fault uygulandığı delivery üzerinde doğrulanır; sağlıklı varyant değişmez; silinme sonrası ACTIVE sadece bozuk consumer üzerinde oluşur.
- **İncelemeye gönderilecek kanıt:** Sağlıklı/bozuk farkını gösteren otomatik test çıktıları.

<a id="g016"></a>
### G016 — Geçici hata/restore ve referans SUT kabul paketi

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** L · **Bağımlılık:** G015.
- **Yapılacak iş:** TEMPORARY_FAILURE ve RESTORE mekanizması, bir kez başarısız teslim/retry ve T08 düşük seviye smoke testi ekle. Orkestrasyon testleri için fixture reset ve state kontrol akışını belgele.
- **İlgili dosya/klasörler:** `sut_reference/apps/testcontrol/services/recovery.py; outbox/tests/; scripts/`.
- **Kabul ölçütü:** Restore ACK ile toparlanma ölçülebilir; gerçek DB üzerinden T08 healthy=DELETED, faulty=ACTIVE; referans SUT testleri geçer.
- **İncelemeye gönderilecek kanıt:** SUT smoke komutu, T08 olay çıktısı, kurtarma örneği.

## F2 — Hedefler ve politikalar

<a id="g017"></a>
### G017 — İkinci SUT: farklı şemalı bağımsız Django REST API

- **Öncelik:** P0 · **Rol:** SUT · **Tahmini büyüklük:** M · **Bağımlılık:** G003, G005.
- **Yapılacak iş:** `sut_secondary` içinde basit member kayıt/okuma/güncelleme/silme API sistemi geliştir. `/v2/members/`, `memberId/fullName/accountStatus` gibi farklı route ve payload kullan; ayrı SQLite DB. İç cache/olay kontrolü tasarlama.
- **İlgili dosya/klasörler:** `sut_secondary/apps/profiles/{models.py,serializers.py,views.py,urls.py,tests/}`.
- **Kabul ölçütü:** REST API bağımsız port ve DB ile gerçek çalışır; black-box create/delete/status sorguları testle doğrulanır.
- **İncelemeye gönderilecek kanıt:** Secondary API örnek sözleşmesi ve APIClient sonuçları.

<a id="g018"></a>
### G018 — Platform Django app başlangıcı ve oturum yetkileri

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G003, G005.
- **Yapılacak iş:** Platformda `targets/policies/scenarios/executions/evaluations/evidence/dashboard` app yapılarını register et; varsayılan Django User/session login, CSRF ve DRF IsAuthenticated ayarlarını kur. Basit ortak hata yanıtı oluştur.
- **İlgili dosya/klasörler:** `platform/config/{settings/,urls.py}; platform/apps/*/apps.py; templates/registration/`.
- **Kabul ölçütü:** Anonim API POST reddedilir; Django login ve CSRF form koruması çalışır; üç proje settings karışmaz.
- **İncelemeye gönderilecek kanıt:** Auth/CSRF testleri ve platform check çıktısı.

<a id="g019"></a>
### G019 — Target modeli, kayıt API’si ve hedef URL validasyonu

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G018.
- **Yapılacak iş:** `TestTarget`, `TargetCapabilitySnapshot`, hedef create/list/check akışını yaz. Localhost allowlist, port ve environment kontrolü var; auth token yerine env key referansı saklanır. Yalnız güvenli hedeflere outbound istek.
- **İlgili dosya/klasörler:** `platform/apps/targets/{models.py,serializers.py,views.py,urls.py,services/,tests/}`.
- **Kabul ölçütü:** Local 8001/8002 kabul edilir; dış URL/redirect/rebind denemesi reddedilir; health başarısızsa target valid duruma geçmez.
- **İncelemeye gönderilecek kanıt:** Target API testleri ve izinli/izinsiz URL matrisi.

<a id="g020"></a>
### G020 — TargetAdapter protokolü, HTTP ve capability normalizasyonu

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G005, G019.
- **Yapılacak iş:** ORM bağımsız `TargetAdapter` protokolünü ve adapter registry’yi uygula. Common HTTP client ile timeout, JSON mapping, capability set, `SKIPPED_UNSUPPORTED_CAPABILITY` gerekçesi için ortak sözleşme oluştur.
- **İlgili dosya/klasörler:** `platform/common/adapters/{base.py,registry.py}; common/http/; common/schemas/; tests/unit/`.
- **Kabul ölçütü:** Fake adapter ile veri ve fault sözleşmesi test edilir; API özel alan adları oracle’a geçmez.
- **İncelemeye gönderilecek kanıt:** Adapter sözleşmesi/normalization testleri, capability örneği.

<a id="g021"></a>
### G021 — Referans SUT adapterı ve gözlem/fault mapping

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G016, G020.
- **Yapılacak iş:** Reference adapter CRUD, state, events, reset, hold/release/drop/duplicate/reorder/failure ve health bilgilerini normal forma çevirsin. Header redaksiyonu, correlation ID ve timeout politikası ortak client üzerinden gelsin.
- **İlgili dosya/klasörler:** `platform/common/adapters/reference.py; platform/tests/integration/`.
- **Kabul ölçütü:** Referans SUT gerçek HTTP yanıtından normalize gözlem çıkıyor; test hooks yetki/capability yokken çağrılmıyor.
- **İncelemeye gönderilecek kanıt:** Reference adapter contract testleri ve örnek normalize JSON.

<a id="g022"></a>
### G022 — İkinci SUT adapterı ve black-box özellik sınırı

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G017, G020.
- **Yapılacak iş:** İkinci API’nin farklı route ve alan adlarını normalize eden adapter yaz. Fault injection, internal event trace ve version kanıtı iddia etme; desteklenmeyen yetenekleri açık göster.
- **İlgili dosya/klasörler:** `platform/common/adapters/secondary.py; platform/tests/api/`.
- **Kabul ölçütü:** Create/update/delete/read mapper çalışıyor; T08 gibi unsupported işlem FAIL üretmiyor; capabilities truthy/false doğru.
- **İncelemeye gönderilecek kanıt:** Secondary adapter gerçek HTTP/sözleşme testleri.

<a id="g023"></a>
### G023 — LifecyclePolicy ve değiştirilemez revizyon modeli

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G018.
- **Yapılacak iş:** `LifecyclePolicy` ve `PolicyRevision` ORM modellerini; active revision, monoton version, SHA-256 hash, frozen snapshot semantiğini uygula. Geçmiş koşuya bağlı revision yerinde değiştirilemesin.
- **İlgili dosya/klasörler:** `platform/apps/policies/{models.py,services/snapshot.py,migrations/,tests/}`.
- **Kabul ölçütü:** Yeni kural kaydında yeni revision oluşur; eski run’a işaret eden hash/JSON değişmeden kalır.
- **İncelemeye gönderilecek kanıt:** Revizyon immutability ORM testleri.

<a id="g024"></a>
### G024 — Beş politika kuralı doğrulaması ve DRF/form girişi

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G023, G005.
- **Yapılacak iş:** R1–R5 kodları, bileşen, scope, timeout/window alanlarını ortak validatörde doğrula. Django Form/ModelForm ve DRF serializer aynı domain validatörünü kullansın; kod veya keyfi expression çalıştırılmasın.
- **İlgili dosya/klasörler:** `platform/apps/policies/{services/validation.py,forms.py,serializers.py,views.py,urls.py,tests/}`.
- **Kabul ölçütü:** Geçerli politika revision oluşturur; negative deadline, bilinmeyen rule/code reddedilir; 3000ms yalnız örnek değer olarak açıklanır.
- **İncelemeye gönderilecek kanıt:** Form + DRF policy testleri ve örnek policy JSON.

<a id="g025"></a>
### G025 — Senaryo/revizyon ORM ve güvenli DSL validasyonu

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G018, G005.
- **Yapılacak iş:** `TestScenario`, `ScenarioRevision` ve sadece allowlist action tiplerini kabul eden DSL validatörü oluştur. Alias, step argümanları ve action parametreleri doğrulansın; shell, Python, SQL çalıştırma yok.
- **İlgili dosya/klasörler:** `platform/apps/scenarios/{models.py,services/validation.py,tests/}; scenario_catalog/`.
- **Kabul ölçütü:** Bilinmeyen action reddediliyor; senaryolar revizyonlu ve immutable; hatalı referanslar açık mesaj üretiyor.
- **İncelemeye gönderilecek kanıt:** Schema ve adversarial negative validation testleri.

<a id="g026"></a>
### G026 — T01–T16 katalog seed ve bağımsız beklenen sonuç manifesti

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G025, G024.
- **Yapılacak iş:** 16 senaryo şablonunu katalog olarak kaydet; P0: T01,T02,T03,T04,T05,T07,T08,T09,T10,T12,T14,T16. P1: T06,T11,T13,T15. Ayrı ground-truth manifestleri ve sağlıklı/bozuk variant tanımları oluştur; henüz testler yapılmış gibi sonuç yazma.
- **İlgili dosya/klasörler:** `scenario_catalog/T01.json…T16.json; docs/experiments/ground_truth.json; scenarios/services/catalog.py`.
- **Kabul ölçütü:** 16 benzersiz kod, P0=12/P1=4, tüm seedler şema doğrulamasından geçer; oracle verdict manifestlerden türetilmez.
- **İncelemeye gönderilecek kanıt:** Katalog doğrulama çıktısı ve P0/P1 listesi.

<a id="g027"></a>
### G027 — Senaryo planlayıcı, capability kontrolü ve skip kararı

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G020, G024, G026.
- **Yapılacak iş:** DSL’yi yürütülebilir adım sırasına çeviren planlayıcı oluştur; target capabilities, alias lifecycle ve precondition denetle. Unsupported capability’de açıklamalı SKIPPED üret; gözlem eksikliği ile unsupported farkını koru.
- **İlgili dosya/klasörler:** `platform/apps/scenarios/services/planning.py; services/capabilities.py; tests/`.
- **Kabul ölçütü:** T08 ref targetta planlanır, secondary targetta SKIPPED; yanlış sıradaki alias veya bağımlılıklar reddedilir.
- **İncelemeye gönderilecek kanıt:** Scenario planner unit test ve T08/T16 capability çıktıları.

<a id="g028"></a>
### G028 — Platform REST katalog/hedef/politika ortak sözleşmeleri

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G019, G024, G027.
- **Yapılacak iş:** `/api/v1/targets`, `/policies`, `/scenarios` endpoint cevap formatlarını, pagination/error standardını ve permission kurallarını birleştir. Bağlantı kontrolünden sonra capability snapshot’ı kaydet; ürün UI için view model temelini sağla.
- **İlgili dosya/klasörler:** `platform/config/urls.py; platform/apps/{targets,policies,scenarios}/views.py; tests/api/`.
- **Kabul ölçütü:** Anonim işlemler reddedilir, geçerli kayıtlar listelenir, yanlış UUID/kapasite için tutarlı JSON hata kodu döner.
- **İncelemeye gönderilecek kanıt:** DRF contract testleri ve örnek API yanıtları.

## F3 — Test yürütme

<a id="g029"></a>
### G029 — TestRun/RunStep/Observation/FaultAction/RunLease ORM

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G018, G023, G025.
- **Yapılacak iş:** Run kimliği, execution state ile test outcome ayrımı; frozen target/policy/scenario snapshot, step input/output, gözlem, fault ve lease modellerini migration ile hazırla.
- **İlgili dosya/klasörler:** `platform/apps/executions/{models.py,migrations/,tests/}`.
- **Kabul ölçütü:** Durum enumları ve FK ilişkileri, `execution_state=ERROR` olduğunda otomatik `test_outcome=FAIL` yazmama kuralıyla doğrulanır.
- **İncelemeye gönderilecek kanıt:** Model migration ve durum geçişi testleri.

<a id="g030"></a>
### G030 — Koşu başlatma DRF API, frozen snapshot ve plan kontrolü

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G027, G028, G029.
- **Yapılacak iş:** `POST /api/v1/runs/` target, scenario, policy, variant, seed doğrulayarak kısa transaction içinde QUEUED kaydetsin ve 202 + run_id dönsün. Adım planı web request içinde koşmasın.
- **İlgili dosya/klasörler:** `platform/apps/executions/{views.py,serializers.py,urls.py,services/run_service.py,tests/}`.
- **Kabul ölçütü:** Geçersiz scenario/policy/capability için açık hata; başarılı istek 202; snapshot sonradan değişen kaynaklardan etkilenmez.
- **İncelemeye gönderilecek kanıt:** DRF start API testleri; 202 örnek yanıt.

<a id="g031"></a>
### G031 — Tek worker, lease, hedef kilidi ve worker hatası toparlama

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G029, G030.
- **Yapılacak iş:** `run_test_worker` management komutunu ve tek aktif worker/target politikasını uygula. SQLite `select_for_update`’a dayanma; lease ve kısa DB transaction kullan, dış HTTP çağrılarını transaction dışında bırak.
- **İlgili dosya/klasörler:** `platform/apps/executions/management/commands/run_test_worker.py; services/scheduler.py; tests/`.
- **Kabul ölçütü:** Queued run worker tarafından alınır; aynı targetta iki koşu çakışmaz; worker restart/lease expiry durumları temiz tanımlanır.
- **İncelemeye gönderilecek kanıt:** Worker işleyiş logu ve concurrency negative testi.

<a id="g032"></a>
### G032 — Orchestrator ve temel CRUD/RESET step handlerları

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G021, G022, G030, G031.
- **Yapılacak iş:** Orkestratör ile RESET, CREATE, UPDATE ve DELETE temel adımlarını doğru adapter üzerinden çalıştır; OBSERVE ve EVALUATE adımları için ayrı handler kancaları oluştur. Alias çözümleme, correlation ID, step başlama/bitme ve hatalı işlem kodlarını kaydet.
- **İlgili dosya/klasörler:** `platform/apps/executions/services/{orchestrator.py,step_handlers.py}; tests/`.
- **Kabul ölçütü:** Bir örnek create-update-delete planı workerdan gerçek HTTP ile işler; platform SUT ORM’sine doğrudan erişmez.
- **İncelemeye gönderilecek kanıt:** Worker adım izi, CRUD entegrasyon testi.

<a id="g033"></a>
### G033 — Fault/sequence step handlerları ve yetenek güvenliği

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G032, G021.
- **Yapılacak iş:** HOLD, RELEASE, DROP, DUPLICATE, REORDER ve TEMP_FAIL/RESTORE işlemlerini yalnız desteklenen instrumented hedefte çalıştır. Fault ACK ile run/fault kaydını eşle; bounded parametre, eksik yetkide SKIPPED üret.
- **İlgili dosya/klasörler:** `platform/apps/executions/services/{step_handlers.py,faults.py}; tests/`.
- **Kabul ölçütü:** Reference targetta hedef delivery değişir; secondary targeta hata enjeksiyonu isteği gönderilmez; fault ack kayıtlı.
- **İncelemeye gönderilecek kanıt:** Fault handler birim ve HTTP integration testleri.

<a id="g034"></a>
### G034 — Gözlem pollerı, deadline/monotonic zaman ve WAIT_UNTIL

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G032, G005.
- **Yapılacak iş:** WAIT_UNTIL, tekrarlı observe, süre bütçesi, monotonic elapsed ve sıkı step timeout ekle. UNAVAILABLE asla ABSENT’e çevrilmez; politika penceresinde ara PENDING durumu gösterilebilir.
- **İlgili dosya/klasörler:** `platform/apps/executions/services/{observation.py,poller.py}; common/clocks/; tests/`.
- **Kabul ölçütü:** İzinli gecikme süreden önce hata değildir; deadline aşımında gerçek gözlem saklanır; transport timeout karşısında durum belirsiz kalır.
- **İncelemeye gönderilecek kanıt:** Fake clock ve canlı gözlem testleri.

<a id="g035"></a>
### G035 — Cleanup, cancel, retry güvenliği ve run durum geçişleri

- **Durum:** `DONE` · **İnceleme onayı:** 2026-12-15 · **Geliştirme commit'i:** `dddd5ec930969a9326715fa395df8b6c964c0216`.
- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G031, G032, G033, G034.
- **Yapılacak iş:** Run terminal state, cleanup result, cancel request, target reset ve koşu başarısız olunca izolasyon kontrolü ekle. Körlemesine tekrarlanan mutasyon yapma; yeniden deneme sadece idempotent sözleşmeyle.
- **İlgili dosya/klasörler:** `platform/apps/executions/services/{cleanup.py,recovery.py}; views.py; tests/`.
- **Kabul ölçütü:** CANCELLED/ERROR ayrı; yarım kalan test verileri açıkça raporlanır; cleanup başarısız target üzerinde otomatik yeni run engellenir.
- **İncelemeye gönderilecek kanıt:** İptal/timeout/cleanup hata testleri.

## F4 — LIFE-Oracle

<a id="g036"></a>
### G036 — LIFE-Oracle saf çekirdek, verdict modelleri ve aggregation

- **Durum:** `DONE` · **İnceleme onayı:** 2026-12-15 · **Geliştirme commit'i:** `60da0b20947f9549c44313c0f04bdd3e9c98b68e`.
- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G005, G024, G029.
- **Yapılacak iş:** Django’dan bağımsız verdict fonksiyon sözleşmesi, PASS/FAIL/PENDING/INCONCLUSIVE/SKIPPED ve koşu-level sonuç toplama kurallarını oluştur. Gerekli kanıt yokken PASS/FAIL çıkarma.
- **İlgili dosya/klasörler:** `platform/apps/evaluations/oracle/{base.py,aggregate.py}; tests/unit/`.
- **Kabul ölçütü:** Tüm karar öncelikleri fixturelarla testli; execution ERROR ürün test FAIL sonucu olarak karışmaz.
- **İncelemeye gönderilecek kanıt:** Saf Python oracle tests ve karar tablosu.

<a id="g037"></a>
### G037 — R1 DELETE_PROPAGATION ve R4 CONVERGENCE_DEADLINE

- **Durum:** `DONE` · **İnceleme onayı:** 2026-12-15 · **Geliştirme commit'i:** `f4bfa97e673e33fc43d09193e4e4fffd9c1794a3`.
- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G034, G036.
- **Yapılacak iş:** Silmenin etkin kopyalara belirtilen sürede yayılması ve güncellemenin hedef sürüme zamanında yakınsaması kurallarını uygula. Per-component deadline ve izinli gecikme gösterimi olmalı.
- **İlgili dosya/klasörler:** `platform/apps/evaluations/oracle/{delete_propagation.py,convergence.py}; tests/unit/`.
- **Kabul ölçütü:** Her kural için PASS/FAIL/PENDING/INCONCLUSIVE/SKIPPED; unobservable ile absent farklı; fake clock testli.
- **İncelemeye gönderilecek kanıt:** R1/R4 karar matrisi ve unit test çıktıları.

<a id="g038"></a>
### G038 — R2 NO_RESURRECTION ve silme sonrası gözlem penceresi

- **Durum:** `DONE` · **İnceleme onayı:** 2026-12-15 · **Geliştirme commit'i:** `bcfc1ab4920aae0c373293d831ed0ac14a3d4de2`.
- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G034, G036.
- **Yapılacak iş:** Önceden doğrulanmış DELETED/ABSENT durumunu ve sonrasındaki ACTIVE gözlemlerini kronolojik/sürüm kanıtıyla değerlendir. İlk delete response’dan tek başına silindi sonucu çıkarma.
- **İlgili dosya/klasörler:** `platform/apps/evaluations/oracle/no_resurrection.py; tests/unit/`.
- **Kabul ölçütü:** DELETED v3 ardından ACTIVE v2 => FAIL; pencere içinde ACTIVE yok => PASS; gözlem yok => INCONCLUSIVE.
- **İncelemeye gönderilecek kanıt:** R2 timeline fixtureları ve beş sonuç dalı testi.

<a id="g039"></a>
### G039 — R3 NO_STALE_OVERWRITE ve sürüm sırası kanıtı

- **Durum:** `DONE` · **Geliştirme tamamlandı:** 2026-12-15 · **İnceleme onayı:** 2026-12-16 · **Geliştirme commit'i:** `6f81383a14617bb81302535ada0c2366315bbca5`.
- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G034, G036.
- **Yapılacak iş:** Sürüm azalması ve eski olayın yeni sürüm üzerine yazması durumlarını analiz et. Version olmayan black-box API’de timestamps üzerinden uydurma kesinlik oluşturma.
- **İlgili dosya/klasörler:** `platform/apps/evaluations/oracle/no_stale_overwrite.py; tests/unit/`.
- **Kabul ölçütü:** v3→v2 yazım FAIL; stabil/artan sürüm PASS; sürüm gözlenemeyen hedefte SKIPPED veya INCONCLUSIVE.
- **İncelemeye gönderilecek kanıt:** R3 değişik sürüm/kanıt testleri.

<a id="g040"></a>
### G040 — R5 RECOVERY_CONSISTENCY ve restore başlangıç kanıtı

- **Durum:** `DONE` · **Geliştirme tamamlandı:** 2026-12-16 · **İnceleme onayı:** 2026-12-16 · **Geliştirme commit'i:** `538b28f569059419a94cb9b914ec0acec60a6c94`.
- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G034, G036.
- **Yapılacak iş:** Arıza gerçekten enjekte edilmiş ve RESTORE ACK dönmüşse toparlanma deadline’ını başlat; restore yapılmadıysa recovery PASS/FAIL icat etme.
- **İlgili dosya/klasörler:** `platform/apps/evaluations/oracle/recovery.py; tests/unit/`.
- **Kabul ölçütü:** Restore sonrası zamanında tutarlılık PASS, sürede halen ihlal FAIL, restore kanıtsız INCONCLUSIVE/skip; deadline fake-clock testli.
- **İncelemeye gönderilecek kanıt:** R5 karar senaryoları ve unit test sonuçları.

<a id="g041"></a>
### G041 — Oracle persistence, kural başına verdict ve run sonucu

- **Durum:** `DONE` · **Geliştirme tamamlandı:** 2026-12-16 · **İnceleme onayı:** 2026-12-16 · **Geliştirme commit'i:** `51b75b6bfd9c2dcb55f04b454c0d73644719ec51`.
- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G035, G036, G037, G038, G039, G040.
- **Yapılacak iş:** `RuleEvaluation`, `RuleViolation`, evaluate_run servisi ve run outcome aggregation ekle; orchestrator EVALUATING sırasında kaydı günceller. CONFIRMED_VIOLATION vs hypothesis ayrımını sakla.
- **İlgili dosya/klasörler:** `platform/apps/evaluations/{models.py,services/,migrations/,tests/}; executions/services/`.
- **Kabul ölçütü:** Aynı run’da 5 kural ayrı okunur; FAIL önceliklidir; gerekli gözlem yoksa INCONCLUSIVE; ERROR ayrı kalır.
- **İncelemeye gönderilecek kanıt:** Django persistence + evaluator entegrasyon testleri.

## F5 — Kanıt ve replay

<a id="g042"></a>
### G042 — Kanıt depolama, korelasyon, event trace ve redaksiyon

- **Durum:** `DONE` · **Geliştirme tamamlandı:** 2026-12-16 · **İnceleme onayı:** 2026-12-16 · **Geliştirme commit'i:** `64c3242d2a39e1476d4eccda935f73f329ef4afa`.
- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** L · **Bağımlılık:** G013, G034, G041.
- **Yapılacak iş:** EventTrace, EvidenceArtifact, ReportSnapshot, ReplayRequest modelleri ve event/observation/fault collector uygula. Correlation/run/event/delivery ID’lerini kaydet; auth token, secret ve gerçek PII yazma.
- **İlgili dosya/klasörler:** `platform/apps/evidence/{models.py,services/collector.py,services/redaction.py,tests/}`.
- **Kabul ölçütü:** T08 olayları tek run’da birleşir; token hiçbir exporter/log/DB metadata içinde görünmez; kanıt URI ve hash mevcut.
- **İncelemeye gönderilecek kanıt:** Sanitize edilmiş örnek evidence JSON ve redaction testleri.

<a id="g043"></a>
### G043 — Nedensellik iddiasını aşmayan olay zaman çizelgesi

- **Durum:** `DONE` · **Geliştirme tamamlandı:** 2026-12-16 · **İnceleme onayı:** 2026-12-16 · **Geliştirme commit'i:** `bc20e0b66480596018eff0a39cbbbf6d58bdf948`.
- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G042.
- **Yapılacak iş:** Event created/delivered/held/released ve observed alanlarını sıralayan timeline view-model ve DRF endpointini kur. Kesin ihlal, desteklenen hipotez ve bilinmeyen neden ayrımını göster.
- **İlgili dosya/klasörler:** `platform/apps/evidence/services/timeline.py; views.py; urls.py; tests/`.
- **Kabul ölçütü:** T08’de v2 HELD/v3 DELETE/v2 RELEASE sırası anlaşılır; eksik time stamp mevcutmuş gibi doldurulmaz.
- **İncelemeye gönderilecek kanıt:** Timeline JSON örneği ve sıralama testleri.

<a id="g044"></a>
### G044 — Sanitize JSON/HTML raporu ve frozen report snapshot

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G042, G043.
- **Yapılacak iş:** Tek koşunun politika/scenario snapshotı, verdictleri, zaman çizelgesi, cleanup sonucu ve evidence referanslarıyla versioned report.json ve okunabilir HTML üret. PDF zorunlu değil.
- **İlgili dosya/klasörler:** `platform/apps/evidence/services/export.py; templates/evidence/; tests/`.
- **Kabul ölçütü:** Tamamlanmış run çıktısı yeniden yüklenebilir; secret/PII yok; rapor test sonuçlarını yeniden hesaplamadan frozen içerikten çıkar.
- **İncelemeye gönderilecek kanıt:** Örnek sanitized report.json ve HTML çıktısı.

<a id="g045"></a>
### G045 — Gerçek yeni koşu oluşturan replay

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G035, G042, G044.
- **Yapılacak iş:** Kaynak run’ın frozen scenario/policy/seed/fault reçetesi üzerinden yeni run id ile yeniden test başlat; senaryonun sentetik fixtureı reset/yeniden oluşturulsun. Eski verdict kopyalanmaz.
- **İlgili dosya/klasörler:** `platform/apps/evidence/services/replay.py; views.py; urls.py; tests/`.
- **Kabul ölçütü:** Replay source ile yeni run ID farklı; yeni event ve observation kayıtları üretilir; faulty varyantta aynı ihlal sınıfı tekrar gözlenebilir.
- **İncelemeye gönderilecek kanıt:** Orijinal/replay ID ve outcome kanıtı.

## F6 — Senaryo kabulü

<a id="g046"></a>
### G046 — T01–T05: başarılı akış, gecikme ve timeout E2E

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G016, G021, G026, G032, G034, G037, G041.
- **Yapılacak iş:** Gerçek üç servis/worker üstünde T01 normal create, T02 update, T03 delete, T04 deadline içi gecikme, T05 deadline aşımı senaryolarını koştur. Golden expectations bağımsız ground truth’tan oku.
- **İlgili dosya/klasörler:** `scenario_catalog/T01…T05.json; platform/tests/e2e/; docs/experiments/`.
- **Kabul ölçütü:** T01/T02/T03 PASS; T04 ara PENDING→PASS; T05 R4 FAIL; fake JSON veya yalnız fixture assertion yeterli değil.
- **İncelemeye gönderilecek kanıt:** Beş run ID, case verdict tablosu, komut çıktıları.

<a id="g047"></a>
### G047 — T07/T09/T10/T12: kusur, sürüm, duplicate ve recovery E2E

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G016, G021, G026, G033, G034, G037, G039, G040, G041.
- **Yapılacak iş:** Search silme drop (T07), reorder stale overwrite (T09), sağlıklı duplicate (T10), geçici hata sonrası restore (T12) için otomatik E2E koşularını tamamla.
- **İlgili dosya/klasörler:** `scenario_catalog/T07,T09,T10,T12.json; platform/tests/e2e/`.
- **Kabul ölçütü:** T07 FAIL R1; T09 FAIL R3; T10 idempotent PASS; T12 ACK sonrası PASS; her koşuda event/fault evidence kayıtlı.
- **İncelemeye gönderilecek kanıt:** 4 E2E test runı ve evidence ID’leri.

<a id="g048"></a>
### G048 — T08 imza testi: gerçek resurrection ve sağlıklı karşı örnek

- **Öncelik:** P0 · **Rol:** Ortak · **Tahmini büyüklük:** L · **Bağımlılık:** G014, G015, G016, G021, G026, G033, G034, G038, G041, G042, G043, G045.
- **Yapılacak iş:** Update(v2) search delivery’sini HELD yap; Delete(v3) search’te tamamlanırken v2 tutulmuş kalsın; sonra v2 release et. Kusurlu consumer gerçek SearchProfile üzerinde ACTIVE/v2 oluştursun; sağlıklı consumer reddetsin. LIFE-Oracle R2 FAIL/PASS; replay de geçsin.
- **İlgili dosya/klasörler:** `scenario_catalog/T08.json; platform/tests/e2e/test_t08_*.py; docs/experiments/`.
- **Kabul ölçütü:** Sekiz aşamalı T08 teknik kabul prosedürü bütünüyle kanıtlanır: gerçek ORM+HTTP, event/delivery/version/timestamp, koşu bazlı evidence ve yeni-run replay; statik JSON kabul edilmez.
- **İncelemeye gönderilecek kanıt:** Faulty+healthy+replay için 3 ayrı run ID ve timeline/kanıt paketleri.

<a id="g049"></a>
### G049 — T14, T16 ve unsupported capability uçtan uca kabulü

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G017, G022, G026, G027, G032, G034, G041, G042.
- **Yapılacak iş:** T14 unreachable gözlemde INCONCLUSIVE; T16 ikinci Django API’de create-delete-read ile black-box kontrol; ikinci API’ye T08 atanırsa SKIPPED sonucu doğrula.
- **İlgili dosya/klasörler:** `scenario_catalog/T14,T16.json; platform/tests/e2e/; common/adapters/`.
- **Kabul ölçütü:** UNAVAILABLE/ABSENT ayrımı korunur; T16 farklı JSON mapping ile çalışır; SECONDARY T08 unsupported olduğu için FAIL değil SKIPPED.
- **İncelemeye gönderilecek kanıt:** T14/T16 ve unsupported response JSON çıktıları.

## F7 — Arayüz ve ölçüm

<a id="g050"></a>
### G050 — Django Templates: temel shell, hedef/politika/senaryo ekranları

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** L · **Bağımlılık:** G018, G019, G024, G027, G028.
- **Yapılacak iş:** base.html, login, navbar, hedef listesi/ekle/check, politika revision formu, T01–T16 katalog/uygunluk ekranlarını server-rendered geliştir. HTML/CSS/az JS; React veya SPA açma.
- **İlgili dosya/klasörler:** `platform/templates/{base.html,targets/,policies/,scenarios/,registration/}; static/css/; dashboard/views.py`.
- **Kabul ölçütü:** Tarayıcıdan login→target ekleme→policy oluşturma→scenario seçimi mümkün; CSRF ve açıklayıcı validation var.
- **İncelemeye gönderilecek kanıt:** Sayfa route testi, ekran görüntüleri ve template smoke.

<a id="g051"></a>
### G051 — Django Templates: run başlatma, durum polling ve sonuç ekranı

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** L · **Bağımlılık:** G030, G035, G041, G050.
- **Yapılacak iş:** Run start formu, run list/detail, queued/running/progress, rule bazlı verdict ve cancel UI oluştur. Basit vanilla JS `fetch` 1–2 sn polling; test sonucu tarayıcıda hesaplanmaz.
- **İlgili dosya/klasörler:** `platform/templates/executions/; static/js/run_status.js; apps/dashboard/views.py; tests/`.
- **Kabul ölçütü:** Run sırasında sayfa bloklanmaz, progress güncellenir, ERROR ile FAIL ayrı gösterilir, kurallar tek tek okunur.
- **İncelemeye gönderilecek kanıt:** Tarayıcı akışı ekranları, template/API entegrasyon testleri.

<a id="g052"></a>
### G052 — Timeline/rapor/replay ekranları ve indirme akışı

- **Öncelik:** P0 · **Rol:** Platform · **Tahmini büyüklük:** L · **Bağımlılık:** G043, G044, G045, G051.
- **Yapılacak iş:** Timeline event/delivery filtreleri, beklenen-gerçek karşılaştırması, sanitized report HTML/JSON indirme ve replay başlatma butonunu hazırla. Gözlem ve kesin nedenin ayrı belirtimini koru.
- **İlgili dosya/klasörler:** `platform/templates/evidence/; static/js/timeline.js; apps/dashboard/views.py; tests/`.
- **Kabul ölçütü:** T08 olay geçmişi anlaşılır; kullanıcı rapor indirebilir ve replay ile yeni run açabilir; eksik veri kullanıcıdan gizlenmez.
- **İncelemeye gönderilecek kanıt:** Görüntüler, report dosyaları ve UI smoke kanıtı.

<a id="g053"></a>
### G053 — Deney baseline A/B, ground truth ve ölçüm raporu

- **Öncelik:** P0 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G046, G047, G048, G049.
- **Yapılacak iş:** Baseline A: DELETE + hemen GET; Baseline B: deadline sonunda tek GET; DataJourney: olay geçmişi/pencere/versiyon ile gözlem karşılaştırması. Ground truth oracle’dan bağımsız etiketlenecek; TP/FP/FN/TN, detection time, inconclusive, koşu süresi ölç.
- **İlgili dosya/klasörler:** `docs/experiments/{protocol.md,ground_truth.json,results.csv,summary.md}; scripts/; platform/tests/`.
- **Kabul ölçütü:** Aynı case seti üç yönteme uygulanır; sahte başarı yüzdesi yazılmaz; INCONCLUSIVE otomatik FAIL/PASS sayılmaz.
- **İncelemeye gönderilecek kanıt:** Gerçek run ID’lerine bağlı CSV ve hesaplama kontrol testleri.

<a id="g054"></a>
### G054 — P0 tam regresyon, güvenlik ve yeni geliştirici smoke kapısı

- **Öncelik:** P0 · **Rol:** Ortak · **Tahmini büyüklük:** L · **Bağımlılık:** G004, G018, G046, G047, G048, G049, G050, G051, G052, G053.
- **Yapılacak iş:** Tüm P0 12 senaryoyu (T01–T05,T07–T10,T12,T14,T16), oracle unit branchlerini, multi-DB migration, SSRF, test hooks local-only, auth/CSRF, cleanup/replay ve lint kapılarını tek komutta doğrula.
- **İlgili dosya/klasörler:** `scripts/smoke_test.sh; scripts/verify_p0.sh; platform/tests/; sut_reference/tests/; sut_secondary/tests/`.
- **Kabul ölçütü:** Temiz clone yönergesiyle üç servis+worker açılır; 12 P0 koşusu beklenen kararları verir; T08 healthy/faulty+replay, T14, T16 ayrıca kanıtlı.
- **İncelemeye gönderilecek kanıt:** Test matrisi (başarılı/başarısız), check/pytest/ruff gerçek logları, bilinen sınırlamalar.

<a id="g055"></a>
### G055 — Repo teslimi, dokümantasyon ve ekip devir kontrolü

- **Öncelik:** P0 · **Rol:** Ortak · **Tahmini büyüklük:** M · **Bağımlılık:** G054.
- **Yapılacak iş:** README kurulumu, demo akışı, API sözleşmeleri, karar kayıtları, senaryo matrisi, deney sonuç bağlantıları ve TASKS.md’nin son durumunu güncelle. Her ekip üyesi yeni clone’dan bir P0 koşusu çalıştırabilsin.
- **İlgili dosya/klasörler:** `README.md; docs/technical/; docs/adr/; docs/experiments/; TASKS.md; .env.example`.
- **Kabul ölçütü:** Başka ekip üyesi aynı kurulum komutlarıyla T03,T08,T14,T16’yı çalıştırabilir; P0 için açık blocker yoktur.
- **İncelemeye gönderilecek kanıt:** Clean-clone kurulum tutanağı, iki bağımsız gözden geçirme, son SHA.

## F8 — İyileştirmeler

<a id="g056"></a>
### G056 — P1: T06 ve T11 ek senaryo çiftleri

- **Öncelik:** P1 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G054.
- **Yapılacak iş:** T06 cache stale davranışı ve T11 duplicate faulty consumer senaryolarını golden fixture, fault ACK ve oracle/evidence ile bağla.
- **İlgili dosya/klasörler:** `scenario_catalog/T06,T11.json; platform/tests/e2e/; docs/experiments/`.
- **Kabul ölçütü:** Beklenen yanlış/sağlıklı varyasyonları doğrular; 12 P0 regresyonu bozulmaz.
- **İncelemeye gönderilecek kanıt:** Yeni iki run ID ve regresyon logu.

<a id="g057"></a>
### G057 — P1: T13 ve T15 ek recovery/reorder senaryoları

- **Öncelik:** P1 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G054.
- **Yapılacak iş:** T13 başarısız toparlanma ve T15 hızlı arka arkaya update/reorder testi için bağımsız golden beklentiler ve gerçek HTTP akışı yaz.
- **İlgili dosya/klasörler:** `scenario_catalog/T13,T15.json; platform/tests/e2e/; docs/experiments/`.
- **Kabul ölçütü:** T13 recovery FAIL, T15 varyanta uygun PASS/FAIL; idempotency/versiyon kanıtları var.
- **İncelemeye gönderilecek kanıt:** T13/T15 çıktıları ve regresyon tablosu.

<a id="g058"></a>
### G058 — P1: Dashboard UX, error states ve rapor iyileştirmeleri

- **Öncelik:** P1 · **Rol:** Platform · **Tahmini büyüklük:** M · **Bağımlılık:** G055.
- **Yapılacak iş:** Arayüz boş/hatalı/beklemede durumlarını, erişilebilir klavye akışını, hata mesajlarını ve basit grafik/filtreyi iyileştir. Karmaşık SPA/PDF zorunluluğu ekleme.
- **İlgili dosya/klasörler:** `platform/templates/; static/css/; static/js/; dashboard/tests/`.
- **Kabul ölçütü:** P0 kullanıcı akışı regresyonu geçer; tüm sonucun HTML/JSON çıktısı kullanılabilir kalır.
- **İncelemeye gönderilecek kanıt:** Önce-sonra ekranlar ve UI smoke.

<a id="g059"></a>
### G059 — P1: Çoklu tekrar deneyleri ve ölçüm sağlamlaştırma

- **Öncelik:** P1 · **Rol:** Motor · **Tahmini büyüklük:** M · **Bağımlılık:** G053, G054.
- **Yapılacak iş:** Aynı case setini farklı seed/tekrarlarla yeniden koş, replay oranı ve sonuç dağılımını raporla. Yalnız gerçek ölçümlerle kısa sınırlılık analizi yaz.
- **İlgili dosya/klasörler:** `docs/experiments/; scripts/; platform/tests/`.
- **Kabul ölçütü:** Tekrarlı deney çıktıları run ID ile izlenebilir, baseline hesapları bağımsız doğrulanır.
- **İncelemeye gönderilecek kanıt:** Reprodüksiyon komutları, CSV ve özet.

## F9 — Opsiyonel yenilikler

<a id="g060"></a>
### G060 — P2: Minimal Failure Story için tekrar çalıştırılabilir küçültme

- **Öncelik:** P2 · **Rol:** Motor · **Tahmini büyüklük:** L · **Bağımlılık:** G045, G048, G055.
- **Yapılacak iş:** Olay dizisini delta-debugging benzeri yöntemle azaltmayı, her aday diziyi yeniden koşup aynı ihlal sınıfının oluşmasını sınayarak uygula. Tek seferlik log kırpmasını algoritmik minimum diye sunma.
- **İlgili dosya/klasörler:** `platform/apps/evidence/services/minimal_failure.py; tests/; docs/experiments/`.
- **Kabul ölçütü:** Kısaltılan dizinin replay’i aynı ihlali yeniden üretir; bütçe/cancel sınırları var; özellik kapatılabilir.
- **İncelemeye gönderilecek kanıt:** Orijinal/kısaltılmış olay sayısı ve başarılı yeniden üretim kanıtı.

<a id="g061"></a>
### G061 — P2: İsteğe bağlı LLM test politikası taslak önericisi

- **Öncelik:** P2 · **Rol:** Platform · **Tahmini büyüklük:** L · **Bağımlılık:** G024, G055.
- **Yapılacak iş:** Yalnız izinli OpenAPI + kullanıcının verdiği iş kurallarından politika taslağı öneren bağımsız modül düşün. LLM sonucu onaysız etkinleşmez ve PASS/FAIL kararı vermez; ana sistem çevrimdışı çalışmaya devam eder.
- **İlgili dosya/klasörler:** `platform/apps/policies/services/llm_suggestions.py veya ayrı opsiyonel modül; tests/`.
- **Kabul ölçütü:** LLM kapalı iken P0 tam çalışır; yanlış taslak reddedilir; gizli veri dış API’ye izinsiz gönderilmez.
- **İncelemeye gönderilecek kanıt:** Opsiyonel demosu, onay ve fallback testleri.


## 3. Proje geneli değişmez kabul koşulları

1. Ana ürün yalnız Django + DRF + Django Templates/HTML/CSS/az JS ile çalışır. Test motoru Django views içine gömülmez; oracle saf Python ile normalize girdileri değerlendirir.
2. Üç Django projesi ayrı port ve ayrı veritabanı bağlamında çalışır. Platform, referans SUT modellerini veya SQLite dosyalarını açarak test etmez; HTTP üzerinden erişir.
3. Referans SUT primary/outbox tek transaction, cache/search ayrı DB ve kontrollü delivery ile modellenir; `HOLD` kuyruk başını kilitlemez.
4. Beş kural: R1 DELETE_PROPAGATION, R2 NO_RESURRECTION, R3 NO_STALE_OVERWRITE, R4 CONVERGENCE_DEADLINE, R5 RECOVERY_CONSISTENCY.
5. P0 senaryolar: T01,T02,T03,T04,T05,T07,T08,T09,T10,T12,T14,T16. Diğer dördü P1. Senaryo sonucu yalnız gösterim değil gerçek gözlem/kanıtla üretilir.
6. Normalizer: `UNAVAILABLE` ≠ `ABSENT`. İzinli gecikme `PENDING`; gözlem yoksa `INCONCLUSIVE`; yetenek yoksa `SKIPPED`; worker arızası `ERROR` ve otomatik kalite `FAIL` değil.
7. T08: v2 update delivery HOLD → v3 delete search'te işlenir → delete görünür → v2 release → faulty gerçek DB'de ACTIVE → R2 FAIL; healthy sürüm korur → PASS. Yeni run replay sonucu yeniden üretir.
8. İkinci Django API black-box yetenekleri dürüst raporlanır: `T16` çalışır, unsupported T08 `SKIPPED` olur. Dış API iç bileşenlerini görüyormuş gibi yapılmaz.
9. Destructive testler yalnız lokal, token korumalı, izinli hedefte ve run-scoped sentetik varlıklarda. SSRF koruması ve rapor/log redaksiyonu zorunlu.
10. Deney karşılaştırması sahte sonuç içermez; baseline ve LIFE-Oracle çıktıları bağımsız gold label üzerinden değerlendirilir.
11. Proje demo için **en az** üç servisin health'i, bir worker, 12 P0 senaryo, T08 healthy/faulty/replay, rapor ve ikinci API uyarlanabilirliği çalışmalı.
12. P0 eksikken yeni framework/LLM/WebSocket/Celery/Kafka/Redis/PostgreSQL/React ekleme; fikir iyi olsa dahi kapsam kararı gerektirir.

## 4. Son Devir Kaydı (append-only, en yeni üstte)

**Güncelleme kuralı:** Her inceleme/kabul/engel sonrası bu bölüme tarih, görev, durum, branch/commit, kanıt ve sıradaki hazır görev yaz. Önceki kayıtları silme; sadece hatalı bilgi varsa gerekçeli düzeltme notu ekle. Burayı uydurma ilerleme ile doldurma.

| Tarih | Kim | Görev | Geçiş | Branch / SHA | Test ve kanıt | Devam/engel |
|---|---|---|---|---|---|---|
| 2026-12-16 | Codex (hazırlayan) | G061 | TODO → IN_PROGRESS → REVIEW | main | Opsiyonel inert policy-draft 5/5; politika doğrulama 13/13; P0 kapısı 385 pytest + 3 check/migration, Ruff/diff geçti. | G061 inceleme onayı; ek geliştirme başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G060 | REVIEW → DONE | main / 2cc49fb | Minimal Failure Story bütçe/iptal ve aynı ihlal sınıfı küçültmesi onaylandı. | G061 başlatıldı; G055 REVIEW kalır. |
| 2026-12-16 | Codex (hazırlayan) | G060 | TODO → IN_PROGRESS → REVIEW | main | Delta-debugging çekirdeği 3/3; Ruff ve diff geçti. | G060 inceleme onayı; G061 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G059 | REVIEW → DONE | main / 0e2f72d | Gerçek T08 repeat+replay ölçüm raporlama kabulü onaylandı. | G060 başlatıldı; G055 REVIEW kalır. |
| 2026-12-16 | Codex (hazırlayan) | G059 | TODO → IN_PROGRESS → REVIEW | main | Gerçek HTTP/worker T08 repeat+replay 1/1; ölçüm paketi 2/2; ölçüm betiği yardım çağrısı, Ruff ve diff geçti. | G059 inceleme onayı; G060 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G058 | REVIEW → DONE | main / a772911 | Dashboard UX/error-state/rapor iyileştirmesi onaylandı. | G059 başlatıldı; G055 REVIEW kalır. |
| 2026-12-16 | Codex (hazırlayan) | G058 | TODO → IN_PROGRESS → REVIEW | main | Dashboard/run/evidence UI paketi 7/7; Ruff ve diff geçti. | G058 inceleme onayı; G059 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G057 | REVIEW → DONE | main / 3b666eb | T13 recovery failure ile T15 healthy/faulty reorder kabulü onaylandı. | G058 başlatıldı; G055 REVIEW kalır. |
| 2026-12-16 | Codex (hazırlayan) | G057 | TODO → IN_PROGRESS → REVIEW | main | Gerçek reference HTTP/worker T13 + T15 healthy/faulty 1/1; ilgili Ruff ve diff geçti. | G057 inceleme onayı; G058 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G056 | REVIEW → DONE | main / 121bd7b | T06 cache deadline ve T11 duplicate consumer kabulü onaylandı. | G057 başlatıldı; G055 REVIEW kalır. |
| 2026-12-16 | Codex (hazırlayan) | G056 | TODO → IN_PROGRESS → REVIEW | main | Gerçek reference HTTP/worker T06+T11 1/1; katalog/planlama 13/13; reference consumer 6/6; Ruff ve diff geçti. | G056 inceleme onayı; G057 başlatılmadı. |
| 2026-12-16 | Codex (hazırlayan) | G055 | TODO → IN_PROGRESS → REVIEW | main | README/demo/API/ADR/deney/devir belgeleri ve ignore/secret izleme kontrolü geçti; iki bağımsız clean-clone incelemesi dış kayıt bekliyor. | G055 inceleme onayı; G056 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G054 | REVIEW → DONE | main / 6bac706 | P0 kapısı: 371 pytest, check/migration/Ruff/diff ve 3-service+worker smoke onaylandı. | G055 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G054 | TODO → IN_PROGRESS → REVIEW | main | `verify_p0.sh`: toolchain 2, platform 285, reference 75, secondary 9 = 371 pytest; 3 check, 3 migration-drift, Ruff, diff ve 3-service+worker smoke geçti. | G054 inceleme onayı; G055 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G053 | REVIEW → DONE | main / afb3b0d | Gerçek run bağlı deney/ground-truth ölçüm altyapısı onaylandı. | G054 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G053 | TODO → IN_PROGRESS → REVIEW | main | Gerçek ORM run UUID bağlı deney/CSV paketi 1/1; ölçüm betiği yardım çağrısı, Ruff ve diff geçti. | G053 inceleme onayı; G054 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G052 | REVIEW → DONE | main / 1f26e63 | Timeline, frozen report indirme ve yeni-run replay ekranları onaylandı. | G053 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G052 | TODO → IN_PROGRESS → REVIEW | main | Timeline/report/replay UI paketi 2/2; ilgili dashboard/auth paketi 9/9; Ruff ve diff geçti. | G052 inceleme onayı; G053 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G051 | REVIEW → DONE | main / a4ef121 | Run form, polling, verdict ve cancel ekranları onaylandı. | G052 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G051 | TODO → IN_PROGRESS → REVIEW | main | Run form/detail/cancel hedef paketi 2/2; ilgili dashboard/auth paketi 7/7; Ruff ve diff geçti. | G051 inceleme onayı; G052 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G050 | REVIEW → DONE | main / 535c797 | Template shell/hedef/politika/senaryo kabulü onaylandı. | G051 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G050 | TODO → IN_PROGRESS → REVIEW | main | Template route/login/CSRF hedef+kontrol+politika+katalog paketi 2/2; auth ile birlikte 5/5; Ruff ve diff geçti. | G050 inceleme onayı; G051 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G049 | REVIEW → DONE | main / b668ae8 | T14/T16/unsupported secondary kabulü onaylandı. | G050 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G049 | TODO → IN_PROGRESS → REVIEW | main | Gerçek reference T14 HTTP 1/1; gerçek secondary T16 + unsupported T08 HTTP 1/1; katalog/planlama 13/13; Ruff ve diff geçti. | G049 inceleme onayı; G050 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G048 | REVIEW → DONE | main / 35531b6 | T08 healthy/faulty/replay E2E kabulü onaylandı. | G049 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G048 | TODO → IN_PROGRESS → REVIEW | main | Gerçek healthy/faulty/faulty-replay T08 HTTP paketi 1; Ruff ve diff geçti. | G048 inceleme onayı; G049 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G047 | REVIEW → DONE | main / a60840b | T07/T09/T10/T12 ground-truth E2E onaylandı. | G048 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G047 | TODO → IN_PROGRESS → REVIEW | main | Gerçek worker/reference HTTP ile T07,T09,T10,T12 4 run; katalog 13; Ruff ve diff geçti. | G047 inceleme onayı; G048 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G046 | REVIEW → DONE | main / 04984e1 | T01–T05 ground-truth E2E onaylandı. | G047 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G046 | TODO → IN_PROGRESS → REVIEW | main | Gerçek worker/reference HTTP ile T01–T05 5 run; katalog 13; Ruff ve diff geçti. | G046 inceleme onayı; G047 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G045 | REVIEW → DONE | main / 438135e | Yeni run replay ve faulty T08 yeniden üretimi onaylandı. | G046 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G045 | TODO → IN_PROGRESS → REVIEW | main | Replay 3; evidence hedef paketi 13; gerçek faulty T08 replay HTTP 1 geçti. | G045 inceleme onayı; G046 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G044 | REVIEW → DONE | main / fcc1d29 | Frozen JSON/HTML snapshot onaylandı. | G045 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G044 | TODO → IN_PROGRESS → REVIEW | main / fcc1d29 | Export 4; evidence/evaluator hedef paketi 18; platform check, migration-drift, Ruff ve diff geçti. | G044 inceleme onayı; G045 başlatılmadı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G043 | REVIEW → DONE | main / bc20e0b | Timeline endpoint ve T08 sıralama kontrolleri geçti. | G044 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G043 | TODO → IN_PROGRESS → REVIEW | main | Timeline 3; evidence hedef paketi 14; gerçek T08 HTTP 2 geçti. | G043 inceleme onayı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G042 | REVIEW → DONE | main / 64c3242 | Evidence collector, T08 HTTP ve redaction kontrolleri geçti. | G043 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G042 | TODO → IN_PROGRESS → REVIEW | main | Collector 3; G041/evidence hedef paketi 27; gerçek T08 HTTP 2 geçti. | G042 inceleme onayı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G041 | REVIEW → DONE | main / 51b75b6 | Oracle persistence, T08 HTTP ve tam regresyon 345 geçti. | G042 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G041 | TODO → IN_PROGRESS → REVIEW | main | Evaluator 8; T08 healthy/faulty HTTP 2; tam regresyon 345 geçti. | G041 inceleme onayı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G040 | REVIEW → DONE | main / 538b28f | R5 dahil Oracle paketi 73 geçti; hedefli Ruff ve diff temiz. | G041 başlatıldı. |
| 2026-12-16 | Codex (hazırlayan) | G040 | TODO → IN_PROGRESS → REVIEW | main | R5 dahil Oracle paketi 73 geçti; hedefli Ruff ve diff temiz. | G040 inceleme onayı. |
| 2026-12-16 | Kullanıcı (inceleme), Codex (kayıt) | G039 | REVIEW → DONE | main / 6f81383 | R3 dahil Oracle paketi 60 geçti; hedefli Ruff ve diff temiz. | G040 başlatıldı. |
| 2026-12-15 | Codex (hazırlayan) | G039 | TODO → IN_PROGRESS → REVIEW | main | R3 dahil Oracle paketi 60 geçti; hedefli Ruff ve diff temiz. | G039 inceleme onayı. |
| 2026-12-15 | Kullanıcı (inceleme), Codex (kayıt) | G038 | REVIEW → DONE | main / bcfc1ab | R2 dahil Oracle paketi 48 geçti. | G039 başlatıldı. |
| 2026-12-15 | Codex (hazırlayan) | G038 | TODO → IN_PROGRESS → REVIEW | main | R2 dahil Oracle paketi 48 geçti; hedefli Ruff ve diff temiz. | G038 inceleme onayı. |
| 2026-12-15 | Kullanıcı (inceleme), Codex (kayıt) | G037 | REVIEW → DONE | main / f4bfa97 | R1/R4 Oracle paketi 36 ve tam regresyon 300 geçti. | G038 başlatıldı. |
| 2026-12-15 | Codex (hazırlayan) | G037 | TODO → IN_PROGRESS → REVIEW | main | R1/R4 saf Oracle testleri 22; Oracle paketi 36; tam regresyon 300 geçti. | G037 inceleme onayı. |
| 2026-12-15 | Kullanıcı (inceleme), Codex (kayıt) | G036 | REVIEW → DONE | main / 60da0b2 | Oracle 14, T08 deadline düzeltmesi ve platform regresyonu 192 geçti. | G037 başlatıldı. |
| 2026-12-15 | Codex (hazırlayan) | G036 | TODO → IN_PROGRESS → REVIEW | main | Saf Oracle aggregation testleri 14, deadline-sınırı poller testleri 8, T08 HTTP varyantları 2 ve platform regresyonu 192 geçti. | G036 inceleme onayı. |
| 2026-12-15 | Kullanıcı (inceleme), Codex (kayıt) | G035 | REVIEW → DONE | main / dddd5ec | Önceki devralma denetimi: 263 pytest; G035 odaklı 29; seçilmiş HTTP/T08 3 geçti. | G036 başlatıldı. |
| 2026-12-14 | Codex (hazırlayan) | G035 | TODO → IN_PROGRESS → REVIEW | main | 263 pytest, cleanup, iptal ve ekip devri doğrulandı. | G036 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G034 | REVIEW → DONE | main / a569c4c | Kullanıcı incelemesi onaylandı. | G035 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G034 | TODO → IN_PROGRESS → REVIEW | main | 256 pytest, sahte saat ve gerçek HTTP ile süreli gözlem doğrulandı. | G035 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G033 | REVIEW → DONE | main / 4e5c105 | Kullanıcı incelemesi onaylandı. | G034 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G033 | TODO → IN_PROGRESS → REVIEW | main | 247 pytest, T08 sağlıklı ve kusurlu HTTP gözlemleri doğrulandı. | G034 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G032 | REVIEW → DONE | main / 1cd2741 | Kullanıcı incelemesi onaylandı. | G033 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G032 | TODO → IN_PROGRESS → REVIEW | main | 241 pytest, worker ile gerçek HTTP CRUD/RESET ve timeout kaydı doğrulandı. | G033 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G031 | REVIEW → DONE | main / 508277a | Kullanıcı incelemesi onaylandı. | G032 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G031 | TODO → IN_PROGRESS → REVIEW | main | 239 pytest, atomik claim, lease recovery ve dört süreçli yerel smoke doğrulandı. | G032 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G030 | REVIEW → DONE | main / fd7a022 | Kullanıcı incelemesi onaylandı. | G031 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G030 | TODO → IN_PROGRESS → REVIEW | main | 235 pytest, 202 koşu kaydı ve sabit snapshot doğrulandı. | G031 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G029 | REVIEW → DONE | main / dda3f86 | Kullanıcı incelemesi onaylandı. | G030 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G029 | TODO → IN_PROGRESS → REVIEW | main | 224 pytest, yürütme modelleri ve migration doğrulandı. | G030 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G028 | REVIEW → DONE | main / 3598319 | Kullanıcı incelemesi onaylandı. | G029 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G028 | TODO → IN_PROGRESS → REVIEW | main | 220 pytest, REST sözleşmesi ve hedef uyumluluğu doğrulandı. | G029 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G027 | REVIEW → DONE | main / 1c1ced2 | Kullanıcı incelemesi onaylandı. | G028 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G027 | TODO → IN_PROGRESS → REVIEW | main | 216 pytest, T08/T16 planlama ve yetenek kararları doğrulandı. | G028 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G026 | REVIEW → DONE | main / 2975886 | Kullanıcı incelemesi onaylandı. | G027 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G026 | TODO → IN_PROGRESS → REVIEW | main | 206 pytest, 16 seed ve tekrar yükleme doğrulandı. | G027 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G025 | REVIEW → DONE | main / a55c011 | Kullanıcı incelemesi onaylandı. | G026 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G025 | TODO → IN_PROGRESS → REVIEW | main | 203 pytest, senaryo doğrulaması ve değişmez revizyonlar doğrulandı. | G026 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G024 | REVIEW → DONE | main / 0c192ad | Kullanıcı incelemesi onaylandı. | G025 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G024 | TODO → IN_PROGRESS → REVIEW | main | 182 pytest, ortak kural doğrulaması ve revizyon kaydı doğrulandı. | G025 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G023 | REVIEW → DONE | main / 9136b5d | Kullanıcı incelemesi onaylandı. | G024 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G023 | TODO → IN_PROGRESS → REVIEW | main | 169 pytest, revizyon değişmezliği ve migration doğrulandı. | G024 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G022 | REVIEW → DONE | main / 5e85f7d | Kullanıcı incelemesi onaylandı. | G023 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G022 | TODO → IN_PROGRESS → REVIEW | main | 165 pytest, ikinci SUT gerçek HTTP CRUD ve black-box sınırları doğrulandı. | G023 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G021 | REVIEW → DONE | main / d5421a3 | Kullanıcı incelemesi onaylandı. | G022 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G021 | TODO → IN_PROGRESS → REVIEW | main | 164 pytest, gerçek yerel HTTP ve capability kontrolleri doğrulandı. | G022 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G020 | REVIEW → DONE | main / 79023c4 | Kullanıcı incelemesi onaylandı. | G021 başlatıldı. |
| 2026-12-13 | Codex (hazırlayan) | G020 | IN_PROGRESS → REVIEW | main | 158 pytest, adapter sözleşmesi ve hedef bağlantı kontrolü doğrulandı. | G021 TODO. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G019 | REVIEW → DONE | main / 838c9dc | Kullanıcı incelemesi onaylandı. | G020 yürütülüyor. |
| 2026-12-13 | Codex (hazırlayan) | G019 | IN_PROGRESS → REVIEW | main | 150 pytest, hedef kaydı ve URL matrisi doğrulandı. | G019 incelemede. G020 başlamadı. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G018 | REVIEW → DONE | main / 1dba9e4 | Kullanıcı incelemesi onaylandı. | G019 yürütülüyor. |
| 2026-12-13 | Codex (hazırlayan) | G018 | IN_PROGRESS → REVIEW | main | 128 pytest, platform app kaydı, oturum ve CSRF doğrulandı. | G018 incelemede. G019 başlamadı. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G017 | REVIEW → DONE | main / e410c3b | Kullanıcı incelemesi onaylandı. | G018 yürütülüyor. |
| 2026-12-13 | Codex (hazırlayan) | G017 | IN_PROGRESS → REVIEW | main | 125 pytest ve 8002 portunda canlı üye CRUD doğrulandı. | G017 incelemede. G018 başlamadı. |
| 2026-12-13 | Kullanıcı (inceleme), Codex (kayıt) | G016 | REVIEW → DONE | main / 1e819d4 | Kullanıcı incelemesi onaylandı. | G017 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G016 | IN_PROGRESS → REVIEW | main | 118 pytest, recovery ACK/retry ve gerçek Search T08 kabulü başarılı. | G016 incelemede. G017 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G015 | REVIEW → DONE | main / 0851086 | Kullanıcı incelemesi onaylandı. | G016 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G015 | IN_PROGRESS → REVIEW | main | 115 pytest; DROP, DUPLICATE, REORDER ve gerçek resurrection karşılaştırması doğrulandı. | G015 incelemede. G016 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G014 | REVIEW → DONE | main / 62792a6 | Kullanıcı incelemesi onaylandı. | G015 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G014 | IN_PROGRESS → REVIEW | main | 111 pytest, HOLD/RELEASE ve gerçek DELETED/v3 akışı doğrulandı. | G014 incelemede. G015 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G013 | REVIEW → DONE | main / e34b7a5 | Kullanıcı incelemesi onaylandı. | G014 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G013 | IN_PROGRESS → REVIEW | main | 109 pytest; koşu izolasyonu, state ve filtreli event trace doğrulandı. | G013 incelemede. G014 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G012 | REVIEW → DONE | main / 5a235e8 | Kullanıcı incelemesi onaylandı. | G013 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G012 | IN_PROGRESS → REVIEW | main | 104 pytest, URL düzeyinde kapatma ve canlı 403/200 doğrulandı. | G012 incelemede. G013 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G011 | REVIEW → DONE | main / 44d9750 | Kullanıcı incelemesi onaylandı. | G012 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G011 | IN_PROGRESS → REVIEW | main | 93 pytest, seçici dispatch, HELD kuyruğu ve ayrı DB tekrar güvenliği doğrulandı. | G011 incelemede. G012 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G010 | REVIEW → DONE | main / 2fc6ca3 | Kullanıcı incelemesi onaylandı. | G011 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G010 | IN_PROGRESS → REVIEW | main | 88 pytest; iki alias, tombstone, eski sürüm ve idempotency doğrulandı. | G010 incelemede. G011 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G009 | REVIEW → DONE | main / 8d019c8 | Kullanıcı incelemesi onaylandı. | G010 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G009 | IN_PROGRESS → REVIEW | main | 83 pytest, REST sözleşmesi ve 3 olay/6 teslim doğrulandı. | G009 incelemede. G010 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G008 | REVIEW → DONE | main / 487d52b | Kullanıcı incelemesi onaylandı. | G009 yürütülüyor. |
| 2026-12-12 | Codex (hazırlayan) | G008 | IN_PROGRESS → REVIEW | main | 74 pytest, atomik rollback ve eşzamanlı profil/olay sürümleri doğrulandı. | G008 incelemede. G009 başlamadı. |
| 2026-12-12 | Kullanıcı (inceleme), Codex (kayıt) | G007 | REVIEW → DONE | main / 8c2e59b | Kullanıcı incelemesi onaylandı. | G008 yürütülüyor. |
| 2026-12-11 | Codex (hazırlayan) | G007 | IN_PROGRESS → REVIEW | main | 64 pytest, primary tablo dağılımı ve 12 eşzamanlı SQLite güncellemesi doğrulandı. | G007 incelemede. G008 başlamadı. |
| 2026-12-11 | Kullanıcı (inceleme), Codex (kayıt) | G006 | REVIEW → DONE | main / 423ecc2 | Kullanıcı incelemesi onaylandı. | G007 yürütülüyor. |
| 2026-12-11 | Codex (hazırlayan) | G006 | IN_PROGRESS → REVIEW | main | 3 SQLite alias, fiziksel tablolar, 48 pytest ve 3 canlı HTTP 200 doğrulandı. | G006 incelemede. G007 başlamadı. |
| 2026-12-11 | Kullanıcı (inceleme), Codex (kayıt) | G005 | REVIEW → DONE | main / c102907 | Kullanıcı incelemesi onaylandı. | G006 yürütülüyor. |
| 2026-12-11 | Codex (hazırlayan) | G005 | IN_PROGRESS → REVIEW | main | 45 pytest, 3 Django check ve Ruff başarılı. | G005 incelemede. G006 başlamadı. |
| 2026-12-11 | Kullanıcı (inceleme), Codex (kayıt) | G004 | REVIEW → DONE | main / db6cb10 | Kullanıcı incelemesi onaylandı. | G005 yürütülüyor. |
| 2026-12-11 | Codex (hazırlayan) | G004 | IN_PROGRESS → REVIEW | main | Temiz Windows kurulum, üç canlı HTTP 200, güvenli durdurma, 9 pytest ve Ruff başarılı. | G004 incelemesi bekleniyor. G005 başlamadı. |
| 2026-12-11 | Kullanıcı (inceleme), Codex (kayıt) | G003 | REVIEW → DONE | main / 0a5f8fa | Kullanıcı incelemesi onaylandı. | G004 uygun. |
| 2026-12-10 | Codex (hazırlayan) | G003 | IN_PROGRESS → REVIEW | main | 3 Django check, 9 pytest, Ruff, ayrı SQLite ve 3 canlı HTTP 200 doğrulandı. | G003 incelemesi bekleniyor. G004 başlamadı. |
| 2026-12-10 | Kullanıcı (inceleme), Codex (kayıt) | G002 | REVIEW → DONE | main / c8cdcee | Kullanıcı incelemesi onaylandı. | G003 uygun. |
| 2026-12-10 | Codex (hazırlayan) | G002 | IN_PROGRESS → REVIEW | main | Temiz Windows kurulumu, 2 pytest testi, Ruff ve Django sistem kontrolü başarılı. | G002 incelemesi bekleniyor. G003 başlamadı. |
| 2026-12-10 | Kullanıcı (inceleme), Codex (kayıt) | G001 | REVIEW → DONE | main | Tam PDF incelemesi, geçici yerel klon ve depo bağımsızlığı doğrulandı. Ayrıntılar PROGRESS.md dosyasında. | G002 sıradaki uygun görev, başlamadı. |
| 2026-12-10 | Codex (hazırlayan) | G001 | REVIEW | main | Kaynak ve dosya kontrolleri PROGRESS.md kaydında | G001 onayından sonra G002 |
| 2026-10-13 | Planlama | — | İlk backlog oluşturuldu; tüm görevler TODO | Henüz repo bağlı değil | Uygulama/test çalıştırılmadı | G001 ile başlanacak |

### Devralan geliştirici için 90 saniyelik kontrol

1. `git status` ve `git log -1 --oneline` ile yerel çalışma ağacını ve varsa son commit’i kontrol et. `PROGRESS.md` güncel durumunu oku.
2. `## 1. Durum Panosu` tablosundan `IN_PROGRESS`, `REVIEW`, `BLOCKED` ve `DONE` durumlarına bak.
3. `## 4. Son Devir Kaydı`ndan en son kabul edilmiş işi ve açık hataları oku.
4. Bağımlılıkları `DONE` olan bir `TODO` P0 görevi seç ve sorumluluk al.
5. Görev kartı + teknik V2 bölümü + değişecek gerçek dosyaları incele.
6. Codex'e sadece seçilen görev ID'sini, sınırlarını ve kanıt gerekliliğini içeren şablonla görev ver.
7. Çıktıyı inceletmeden `DONE` yapma veya sonraki bağımlı göreve başlama.

## 5. Görev tamamlanma kaydı örneği (yalnız örnek; gerçek ilerleme değildir)

```text
2026-10-20 | Ekip üyesi 2 | G014 | REVIEW -> REWORK | task/G014-hold-release |
pytest test_hold_release.py = FAIL (1 test), olay sırası kanıtında delete v3 bloklandı.
Devam: Sadece G014 düzeltilecek; G048 başlatılmayacak.
```

**Bu örnek satırı Durum Panosu'na veya gerçek Devir Kaydı'na taşımayın.**

---

**Plan ilkesi:** Her görevin sonunda küçük, çalışan ve test edilmiş bir parça bırak. Kod/kanıt/inceleme görmeden sıradaki görevi tamamlandı sayma. Nihai hedef, yalnızca etkileyici bir panel değil, **gerçek olaylardan silinmiş veri resurrection kusuru çıkartan, sonucu kanıtlayan ve tekrar üreten Django tabanlı test platformu** üretmektir.
