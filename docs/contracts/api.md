# P0 API sözleşmesi

Tüm `/api/v1/` uçları Django session authentication gerektirir. Tarayıcıdan yapılan değiştiren istekler CSRF token taşır. Yanıtlar JSON'dur; hata gövdesi ortak `error.code`, `message` ve `details` yapısını kullanır.

| Alan | Uçlar | P0 davranışı |
|---|---|---|
| Targets | `GET/POST /targets/`, `GET/PATCH /targets/<id>/`, `POST /targets/<id>/check/` | Sahiplik filtrelenir; yalnız izinli loopback hedefleri ve environment-variable auth key kabul edilir. |
| Policies | `GET/POST /policies/`, `POST /policies/<id>/revisions/` | Her revizyon frozen ve değişmezdir. |
| Scenarios | `GET /scenarios/`, `GET /scenarios/<id>/` | T01–T16 katalog tanımı ve capability uygunluğu okunur. |
| Runs | `POST /runs/`, `GET /runs/<id>/status/`, `POST /runs/<id>/cancel/` | Başlatma `202` ile `QUEUED` run oluşturur; worker ayrı süreçte yürütür. |
| Evidence | `GET /runs/<id>/timeline/`, `GET /runs/<id>/report/?format=json|html`, `POST /runs/<id>/replay/` | Timeline gözlemseldir; report frozen/sanitize edilir; replay yeni run oluşturur. |

`execution_state` (`ERROR`, `CANCELLED` dahil) işleme yaşam döngüsüdür. `test_outcome` bağımsız ürün kararını (`PASS`, `FAIL`, `INCONCLUSIVE`, `SKIPPED`) taşır; execution `ERROR` ürün `FAIL` anlamına gelmez.
