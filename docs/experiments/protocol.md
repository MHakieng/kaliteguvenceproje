# G053 deney protokolü

Her case için aynı terminal `TestRun` kimliği üç yöntemle değerlendirilir. Ground truth yalnız `ground_truth.json`dan okunur; LIFE-Oracle, senaryo kimliği veya hedefin healthy/faulty etiketiyle ground truth türetmez.

- **Baseline A:** DELETE adımından sonraki ilk erişilebilir gözlemde tek GET eşdeğeri değerlendirme.
- **Baseline B:** Politika/deadline penceresinin sonundaki son erişilebilir gözlemde tek GET eşdeğeri değerlendirme.
- **DataJourney:** Aynı run içindeki ground-truth kuralına ait kaydedilmiş `RuleEvaluation` sonucu.

Baseline'lar yalnız DELETE sonrası gözlem bulunan case'lerde karar verir. DELETE bulunmayan case `SKIPPED`, erişilemeyen veya bulunmayan gözlem `INCONCLUSIVE` olur. Bu sonuçlar TP/FP/FN/TN'ye dönüştürülmez.

Her case/varyant için en az iki gerçek terminal run'ı, farklı `seed` ile üretin. Replay ölçülecekse kaynak run ve replay run UUID'sini aynı çağrıya ekleyin. Gerçek terminal run UUID'leri ile çıktı üretin:

```bash
./.venv/bin/python scripts/measure_experiments.py \
  --run-id <uuid-source-seed-11> --run-id <uuid-source-seed-29> \
  --run-id <uuid-replay-of-seed-29>
```

Komut `results.csv` ve `summary.md` dosyalarını yalnız sağlanan gerçek run kayıtlarından yazar. CSV’de `run_id`, `requested_seed` ve `attempt_no` her yöntem satırında korunur; gözlemden ölçülen tespit zamanı ve run başlangıç/bitişinden koşu süresi boşsa hesaplanmaz. Özet, seçilen terminal run UUID'leri için case tekrar sayısını, ürün sonucu dağılımını ve kaydedilmiş replay completion oranını verir; eksik seed veya seçime girmeyen replay sonuçları genellenmiş istatistik olarak sunulmaz.
