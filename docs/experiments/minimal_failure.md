# G060 Minimal Failure Story

Bu opsiyonel araç, olay dizisini log kırparak değil, her aday diziyi normal worker ile yeniden çalıştırıp aynı `ViolationClass` sonucunu doğrulayarak küçültür. Varsayılan olarak kapalıdır:

```bash
MINIMAL_FAILURE_STORY_ENABLED=True
MINIMAL_FAILURE_STORY_MAX_ATTEMPTS=12
```

Çağıran katman `minimize_failure_story()` fonksiyonuna bir kaynak ihlal sınıfı ve her aday için yeni run çalıştıran bir `replay_candidate` fonksiyonu verir. Dönüşteki `retained_indices`, her denenen adayın sonucu ve olay sayıları incelenebilir. `COMPLETE` sonucu yalnız denenen çıkarımlar için 1-minimal hikâyeyi ifade eder; küresel en-kısa kanıt iddiası değildir.

`BUDGET_EXHAUSTED` ve `CANCELLED` sonuçları son doğrulanmış aday diziyi döndürür, ancak minimal olduğu iddia edilmez. Her candidate normal timeout/cleanup/cancel kurallarını kullanmalıdır; sonuçta kaynak run UUID'si, aday run UUID'leri, başlangıç ve azaltılmış olay sayıları birlikte saklanmalıdır.
