# G061 Optional LLM policy drafts

Bu modül varsayılan kapalıdır ve dış sağlayıcı veya API anahtarı yapılandırmaz. Açılması tek başına veri göndermez; çağıranın hem OpenAPI belgesini hem kullanıcı iş kurallarını sağlaması, hem de her çağrıda açık `allow_external_data=True` izni vermesi gerekir.

Sağlayıcıya yalnız redakte edilmiş OpenAPI ve iş kuralları içeren `PolicySuggestionRequest` verilir. Token, cookie, parola, gizli anahtar ve yetkilendirme isimli alanlar `[REDACTED]` olur. Sağlayıcı sonucu mevcut `validate_policy_definition()` sözleşmesinden geçmezse reddedilir.

Geçerli sonuç yalnız `PolicyDraftSuggestion` nesnesidir: veritabanına yazılmaz, politika revizyonu oluşturmaz/etkinleştirmez ve Oracle kararlarına katılmaz. İnsan, taslağı inceleyip mevcut politika formu veya API revizyon akışına bilerek göndermelidir.
