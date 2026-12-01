# Crypto Research Atlas

[Открыть каталог](https://tanakotoshiro.github.io/crypto-research-atlas/) · [English catalog](https://tanakotoshiro.github.io/crypto-research-atlas/#/en/systems)

Открытый каталог: 4 119 конфигураций, 15 исследований, 88 семейств и 18 939 сохранённых измерений. Карточки содержат параметры, исходные формулы, результаты и фактическую глубину проверки. Для 2 995 конфигураций на свечах есть автономный расчёт сигналов из CSV.

Public catalog, 29 November 2026. 4119 individually inspectable records, 15 studies, 88 families, 18939 saved measurements.

- [Русский обзор](ru/overview.md) · [English overview](en/overview.md)
- [Individual systems CSV](catalog/systems.csv)
- [All measurements CSV](catalog/results.csv)
- [Complete records JSONL](catalog/records.jsonl)
- [Studies and protocols JSON](catalog/studies.json)

The reconstruction update (1 December 2026) adds 117 study/family source recipes and an offline CSV signal adapter for 2,995 records. Open a record’s “Rules, code and reconstruction” section. Read `reproduction/README.md` for exact example commands, data schemas, source-parity scope and known missing inputs. Recipe JSON is available from every record. The reconstruction ZIP includes the code and catalog records; the source ZIP also includes the website builder.

Source files and catalog data are on `main`; the built website is on `gh-pages`. Run `python tools/build.py` to generate `site/` locally; see `SITE_GUIDE.md`. The website provides separate documentary and source ZIP downloads.

Each entry includes actual parameters, available measurements and its test status. Empty or absent results mean untested or unavailable, never zero. Catalog entries, parameter variations and overlapping episodes are not independent discoveries. Some rules were screened only; others received historical transfer. No consistently profitable system is confirmed within the published tests.

This is the complete approved public selection, not the full author's working inventory. Other research is outside the edition and is not described. Source-derived rule helpers and selected ledger references are included; no complete frozen execution environment, original raw market archive, credentials or working repository history is distributed. Synthetic signal parity is not full historical equity reproduction. A reuse license has not yet been selected.
