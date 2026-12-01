# Crypto Research Atlas

This static site opens directly into a searchable catalog, not a landing page. It includes individual system records, parameters, saved measurements, study protocols and documents. The design uses a compact top navigation, filters and a data table; the initial documentary edition remains a separate snapshot.

## Preview

From this repository root with Python 3.10 or newer, first build with `python tools/build.py`. Then:

```sh
python -m http.server 4178 --bind 127.0.0.1 --directory site
```

Open http://127.0.0.1:4178/. Stop with Ctrl+C. A local HTTP server is required for JSON loading; opening index.html as a file is insufficient.

## Navigation

- Systems: full-text search, study/family/asset/timeframe/status filters and pagination.
- Record: exact rule source, helper functions, data/execution contract, warm-up, parameters, all approved measurements and recipe JSON download.
- Studies: data and evaluation context, with a link to all records of a study.
- Methods: readable English/Russian documents.
- Downloads: complete documentary ZIP, definitions CSV, results CSV and integrity manifest.
- Say thanks: voluntary author support with asset/network labels and address-copy buttons; the same public addresses are used by Bitcoin Puzzle Research.

English is the default language when opening the bare site URL. Explicit `#/ru/` links and the RU button select Russian. The language switch preserves the current view, record and query. Direct links use hash routes and work under a GitHub Pages project subpath. Filter state is stored in the URL. No analytics, CDN, account connection or third-party runtime API is used.

The two introductory cards above the filters explain how to use the public archive with an AI agent and how to read account metrics, horizons and JSON parameters. The parameter example has a five-minute signal grid; its bar counts are not universal units for other definitions.

The agent download, `site/downloads/source.zip`, contains the explicit approved source inventory, including README.md, AGENTS.md, reports, catalog data and the site builder. After extraction, run `python tools/build.py` to generate the site. The smaller `site/downloads/catalog.zip` is the documentary data download. Both include the approved reconstruction references and offline adapters. Neither includes the private working repository, original market panels or a complete frozen trading environment. The separate reconstruction ZIP contains the rule package and catalog records.

## Rebuild

```sh
python tools/build.py --output site-new
```

Choose a fresh output directory. The builder reads only the explicit approved inventory; it does not scan neighboring working directories. The publication manifest hashes source files and catalog data, not scientific correctness.

## Hosting

Public repository: [TanakoToshiro/crypto-research-atlas](https://github.com/TanakoToshiro/crypto-research-atlas). Source and catalog data are on `main`. The generated contents of `site/` are published from the root of the separate `gh-pages` branch. Pushing a new generated version to that branch triggers GitHub Pages deployment. The working research repository and its history are outside this repository. See the [official GitHub Pages source guide](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).

Website: [Crypto Research Atlas](https://tanakotoshiro.github.io/crypto-research-atlas/). The archive is a selected public catalog; source market data and a full trading engine are not included. A reuse license has not yet been selected.

## Reconstruction update

The 1 December 2026 update adds 117 study/family recipes for all 4,119 public records and CSV signal adapters for 2,995. All formulas are loaded from explicit public JSON. Read reproduction/README.md for data contracts and source-parity scope. The static builder still uses only Python standard library; numeric dependencies are needed only to run the offline adapters. Recipe JSON preserves historical metrics and adds source formulas without silently recomputing them.
