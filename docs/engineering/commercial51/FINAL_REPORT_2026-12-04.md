# Commercial-51: status at the end of 2026-12-04

Branch `qual/commercial51` (`~/ie-commercial51`), pushed. Final frozen candidate:
`~/ie-c51-trees/c4-8da2b6be`. Machine-readable state: `PROGRESS_MANIFEST.json`.
Individual scorecard: `FINAL_51_MATRIX_c4.{json,md}`. Per-company readiness
records (identity, question, basis, uncertainty, route): `EXECUTIVE_READINESS_c4.json`.

**Not complete.** No company reaches 10/10 on the original rubric, and 9 of 51
meet the commercial-readiness criterion frozen before round c3 was scored.

## Rounds (original rubric imported unchanged from `qualify100.grade`)

| | baseline | c1 | c2 | c4 (final) |
|---|---|---|---|---|
| mean | 7.843 | 7.265* | 8.225 | **8.235** |
| 10/10 | 0 | 0 | 0 | 0 |
| search | 10 | 41 | 41 | 41 |
| identity | 51 | 51 | 51 | 51 |
| coverage | 46 | 46 | 47 | 45 |
| independence | 23 | 20 | 17 | 17 |
| economics | 9 | 3 | 3 | 3 |
| strategy (decision-grade) | 33 | 29 | 28 | 30 |
| presentation | 40 | 40 | 39 | 38 |
| history | 35 | 35 | 35 | 35 |
| visual (12 widths x 2 themes) | 51 | n/m | 51 | 51 |
| performance | 51 | 51 | 51 | 51 |
| question from a filed 8-K commitment | 0 | 0 | 0 | 8 |
| question is a class template | ~45 | | 45 | 38 |
| commercially ready (frozen criterion) | | | 5 | **9** |

*c1 was scored without the browser matrix (visual not measured).

Commercially ready on c4: FactSet, Brex, ServiceTitan, Gong, Lindsay, Standex,
JELD-WEN, Vita Coco, UFP Technologies. Criterion (frozen before c3): existing
commercial view C fully qualified, a decision-grade reading, and a strategic
question that is not one of the eight measured class templates.

## What changed in the shared system (all tested, guarded, pushed)

1. Identity: 51/51 verified from SEC filings and the product's fetcher; Utz
   (Intersnack, closed 2026-11-20), Dragos (Accenture majority), Brex (Capital
   One), Fivetran (dbt Labs), D&B (Clearlake) and 15 dated corporate events.
2. Search: casing, hyphen and word-order variants; 31 verified catalog rows.
3. Physical economy: 16 keyless FRED series (one kind each), 15 company-gated
   exposure specs, a FREIGHT channel. Published to an ISOLATED state
   (23 conditions vs production's 5); production untouched.
4. Filed commitments: material 8-Ks are selected, read and turned into the
   decision question on every executive surface (intro, X-Ray, brief, full,
   narrative), with the filed sentence quoted.
5. Quote quality: boilerplate self-descriptions refused; abbreviation-safe
   sentence splitting.

## Why scores did not rise further (measured, not assumed)

* **Economics 9 -> 3 is a rubric property.** The original rubric passes
  economics only when the decision is evidence-led; once measured physical
  channels reach six industrials their decisions read ECON_LED. Not changed.
* **Independence 23 -> 17.** Half the companies vary run to run (outside
  discovery is not deterministic); for SEC filers a competitor's 10-K that
  merely lists the subject as a peer stops counting once the CIK is known.
  Independent evidence remains the binding constraint (17/51).
* **38 questions are still class templates.** The commitment path reaches only
  companies with a recent qualifying 8-K that the run reads. Known misses:
  Columbus McKinnon (a September credit-amendment 8-K outranks the Kito Crosby
  closing), curated-profile companies (classification_inputs returns before
  reading filings), private companies (no 8-K).
* **History 35**: original level A requires a multi-year SEC series.

## Known remaining defects

* Gibraltar (c4): the commitment quote is also cited as evidence on the same
  page (EVIDENCE_NO_DUPLICATES).
* Bare "Utz" finds nothing by open-world discovery (catalog row now covers it).
* 4-letter-name typos and genuine shared prefixes ("Snap", "Five") are bounded.

## Production

* Market runtime 2216bd07 and learning runtime bf0481bc untouched; Dec 11
  forward-forecast resolution not touched.
* Finding, not acted on: a Cloudflare belief re-formed 2026-11-30 from a site
  navigation menu classified as M&A activity.
* The physical-economy channels reach the live product only after a market
  runtime upgrade (after Dec 11) through the established backup/rollback path.

## Public deployment gap (handoff; nothing deployed)

* Render tracks `feat/founder-market-integration` (cc04b23a, 2026-11-09).
  Local candidate: `qual/commercial51` 6a9d405f.
* Missing publicly: everything above, the prospect-98 work, the commercial-51
  catalog, and the economic state (the public deployment has no market root).
* To deploy (needs your approval): merge `qual/commercial51` into the Render
  branch; confirm `/version` reports the new commit; run
  `scripts/commercial51/run_round.sh` against the public URL for 3 companies
  (Astec, JELD-WEN, Marten); rollback = redeploy cc04b23a in Render.

## Backups

`~/ie-backups/commercial51_20261204.tar` (+ .sha256) and `.tar.enc`
(AES-256, same key file as before: `~/ie-backups/keys/prospect100_20261126.key`),
decrypt verified byte-identical. Off-machine copy still needs a destination you
choose. WIP recovered from prospect98: `~/ie-backups/wip/`.
