# DataJourney Geliştirme Günlüğü

## Güncel Durum

- Son onaylanan görev: Henüz yok.
- Devam eden: Yok.
- İnceleme bekleyen: G001 — Repo, kaynak belgeler ve ekip çalışma kuralları.
- Engel: G002 için G001 inceleme onayı ve `DONE` kaydı gerekiyor.
- Sıradaki uygun görev: G001 onayından sonra G002 — Django bağımlılıkları, kalite araçları ve pytest altyapısı.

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
