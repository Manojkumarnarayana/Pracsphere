# Domain Glossary

| Term | Meaning |
|---|---|
| data_class | one of `public`, `internal`, `client_confidential`, `personal_sensitive` (SUITE-CONTRACTS section 3); decides which models may see the data |
| effective class | the most restrictive class among the caller's, the task's minimum and the collections used |
| local provider | a model server on loopback, a private address or the internal Docker network (llama.cpp, Ollama) |
| external provider | any other model API (Anthropic Claude, OpenAI); used only when the class and tenant flags allow |
| DPA | data processing agreement with a provider; flag `has_dpa` set by a tenant admin |
| no-training agreement | provider terms that API data is not used to train models; flag `no_training_agreement` |
| allowed set | the models a run may use, computed once per run; fallback stays inside it |
| task / task version | a named prompt job (`task_key`) and an immutable published version with schemas |
| run / attempt | one call to pracAI / one model call inside it (retries and fallbacks are attempts) |
| PII vault | encrypted store for identifiers and secrets; returns tokens `pii:<uuid>` |
| reveal | returning a vault value, masked or full; always logged with purpose |
| mask | display form showing only the last characters, e.g. `XXXXXX234F` |
| MultiFernet | `cryptography` construct holding several Fernet keys: encrypts with the first, decrypts with any; basis of key rotation |
| rewrap | re-encrypting stored values under the newest key (`MultiFernet.rotate`) |
| redaction / placeholder | replacing PII with `[PAN_1]`, `[PERSON_2]` before a call; restore puts values back |
| known_entities | names and addresses a caller supplies so they can be redacted |
| collection / chunk / embedding | a knowledge set, a ~500-token piece of a document, its vector |
| citation | the document, chunk and quote supporting an answer |
| purpose | why data is processed (`roc_filing`, `kyc`, ...); required on every run (DPDP) |
| basis | `consent` or `legitimate_use` (DPDP Act s.6, s.7) |
| retention | how long run text and documents are kept (default 90 days) |
| legal hold | a party-level block on deletion |
| GGUF / Q4_K_M | llama.cpp model file format / 4-bit quantisation level that fits 7B models in about 5 GB |
| tokens/s | generation speed; about 5-8 for 7B Q4 on this CPU |
| CIN, DIN, DPIN, PAN, GSTIN, TAN, LLPIN, IFSC | Indian identifiers (formats in PLATFORM-CONTRACTS) |
| MCA form fields | field ids of MCA V3 e-forms (e.g. DIR-12, SH-7, MGT-7) that `map_ocr_to_mca_form` targets |
