# Supplemental unseen evaluation (8 companies, c6 tree 9913d346, 2026-11-28)

Universe frozen before any journey (`UNSEEN_SUPPLEMENT.json`, sha256 in
`UNSEEN_SUPPLEMENT.sha256`). Each name and domain was checked absent from the
catalog, the validation manifest, the prospect-100 unseen universe and every
research-memory directory; 12 overlapping candidates were discarded. Entry is
typed name + website only. One shard, no concurrent guard, AC power, empty
research memory. Original rubric (`qualify100.grade`) unchanged.

| Company | Cat | Score | Search | Indep. | Econ | Strategy | Present. | History | Class (journey) |
|---|---|---|---|---|---|---|---|---|---|
| Hex | C1 | 6.5 | FAIL | FAIL | BOUNDED | BOUNDED | PASS | BOUNDED | INSUFFICIENT_EVIDENCE (0 origins) |
| Hightouch | C1 | 8.0 | FAIL | PASS | PASS | PASS | BOUNDED | BOUNDED | DECISION_GRADE |
| Keelvar | C2 | 6.5 | FAIL | FAIL | PASS | BOUNDED | BOUNDED | BOUNDED | INSUFFICIENT_EVIDENCE (0 origins) |
| Pactum | C2 | 7.5 | FAIL | BOUNDED | BOUNDED | PASS | PASS | BOUNDED | DECISION_GRADE |
| Tipalti | C3 | 8.0 | FAIL | PASS | BOUNDED | PASS | PASS | BOUNDED | DECISION_GRADE |
| Workiva | C3 | 8.0 | FAIL | PASS | BOUNDED | PASS | BOUNDED | PASS | DECISION_GRADE |
| Drata | C4 | 7.5 | FAIL | PASS | BOUNDED | PASS | PASS | BOUNDED | DECISION_GRADE |
| Thoughtworks | C4 | 8.0 | FAIL | PASS | BOUNDED | PASS | PASS | BOUNDED | DECISION_GRADE |

Mean **7.5**, 0/8 at 10/10, 8/8 FUNCTIONAL_WITH_DEFECTS. Identity, visual
(12 widths x 2 themes) and performance 8/8 PASS; CORE p50 12.1 s, max 17.0 s.
Expanded history standard (separate): 3 PASS / 3 BOUNDED / 2 FAIL.

Comparators on c4 (original rubric): development 70 = 8.143, validation 14 =
8.393, untouched 14 = 8.286.

## What this shows

* **Search does not generalise (the headline finding).** 0/8 by the original
  metric, which requires the catalog entity id an unseen company cannot have.
  Measured, not assumed: 6 of 8 names return nothing; "Hex" offers Hexcel
  Corp; only Workiva (a current SEC registrant) is offered as itself. The
  98/98 search result on the qualification set was earned by registering
  those companies. Thoughtworks is absent because the registrant table holds
  current tickers only (delisted 2024). The typed-website path works for all
  8, which is why every journey still ran.
* **The rest of the system holds.** Excluding search, the unseen eight score
  in the range of the development, validation and untouched sets. Two
  specialist private companies (Hex, Keelvar) find no independent origin --
  the same channel-coverage ceiling recorded for 27 development companies.
* Post-exposure: this set is now exposed and is not reusable as unseen.
