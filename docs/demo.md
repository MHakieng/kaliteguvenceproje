# P0 demo ve clean-clone akışı

1. Yeni klonda `.env.example` dosyasını `.env` olarak kopyalayın; yalnız yerel test değerlerini girin.
2. `./.venv/bin/python scripts/local.py setup` ile bağımlılık, üç proje migration'ı ve sistem kontrollerini hazırlayın.
3. `./.venv/bin/python scripts/local.py start --worker` çalıştırın; ikinci terminalde `./.venv/bin/python scripts/local.py smoke` ile üç health endpointini doğrulayın.
4. Kapsamlı P0 kapısı için `bash scripts/verify_p0.sh` çalıştırın. Bu, T03'ü içeren T01–T05 paketini; T08 healthy/faulty/replay; T14 ve T16 gerçek HTTP/worker kontrollerini kapsar.
5. Tarayıcı demosunda `/accounts/login/` sonrası Hedefler → Politikalar → Senaryolar → Koşular akışını izleyin. T08 için Timeline/Rapor bağlantıları evidence, frozen export ve yeni-run replay'i gösterir.

Deney CSV'si yalnız gerçek terminal run UUID'leriyle `docs/experiments/protocol.md` içindeki komutla üretilir. Başlangıç sonuç dosyalarında metrik veya başarı oranı bulunmaz.
