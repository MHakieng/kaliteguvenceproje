# P0 kabul matrisi

`scripts/verify_p0.sh` platform regresyonu içinde aşağıdaki gerçek HTTP/worker testlerini çalıştırır. Beklentiler Oracle’dan değil `ground_truth.json` manifestinden okunur.

| Case | Doğrulayan test | Beklenen son karar |
|---|---|---|
| T01–T05 | `test_catalog_t01_to_t05_execute_with_ground_truth` | PASS, PASS, PASS, PENDING→PASS, FAIL |
| T07/T09/T10/T12 | `test_catalog_t07_t09_t10_t12_execute_with_ground_truth` | FAIL, FAIL, PASS, PENDING→PASS |
| T08 | `test_t08_signature_healthy_faulty_and_replay_match_ground_truth` | healthy PASS; faulty ve replay FAIL |
| T14 | `test_catalog_t14_records_unavailable_as_inconclusive` | INCONCLUSIVE; UNAVAILABLE ≠ ABSENT |
| T16 | `test_worker_runs_t16_and_rejects_unsupported_t08` | PASS; secondary T08 SKIPPED |

Bu matris ölçüm sonucu değildir; gerçek koşu kanıtının hangi testte üretildiğini gösterir. G053 ölçümleri terminal run UUID’leri sağlandığında ayrı CSV’ye yazılır.
