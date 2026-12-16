# ADR 0001 — P0 mimari sınırları

- **Durum:** Kabul edilmiş
- **Karar:** Platform Django + DRF ve Django Templates kullanır; referans ve secondary SUT ayrı Django projeleridir.

Platform SUT modellerini veya SQLite dosyalarını doğrudan açmaz; yalnız izinli loopback HTTP adapterlarıyla konuşur. Oracle saf Python değerlendirmesidir; ORM/HTTP/HTML bağımlılığı yoktur. Worker, tarayıcı isteğinden ayrı yönetim komutunda çalışır.

Bu sınırlar P0 boyunca React, FastAPI, Celery, Redis, Kafka ve üretim hedeflerine doğrudan müdahale eklenmesini engeller. `UNAVAILABLE`, `ABSENT` değildir; execution state ile product outcome ayrı kalır. Ground truth, Oracle kararının girdisi değildir.
