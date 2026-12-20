## AI review

Spent $0.06 (cap $3.00); stages: held, issues, scan, pages

| stage | model | input tokens | output tokens | cost |
|---|---|---|---|---|
| held | claude-haiku-5-5 | 3,342 | 1,796 | $0.001 |
| issues | claude-haiku-5-5 | 4,409 | 4,890 | $0.003 |
| pages | claude-haiku-5-5 | 15,547 | 4,651 | $0.004 |
| pages_strong | claude-sonnet-5-5 | 13,649 | 2,110 | $0.048 |
| scan | claude-haiku-5-5 | 3,668 | 1,178 | $0.001 |

### Held listings: 25 judged; 15 settled with high confidence (11 to publish, 4 to remove); the rest need you

| held because | remove | publish | unsure |
|---|---|---|---|
| No specs and no price | 5 | 11 | 3 |
| No specs and no photo | 1 | 2 | 1 |
| Price 14 USD | 1 | 0 | 0 |
| Price 12.66 USD | 1 | 0 | 0 |

### Audit issues: 25 judged

| check | false alarm | real | unsure | needs the page |
|---|---|---|---|---|
| label | 0 | 2 | 0 | 1 |
| movement | 1 | 0 | 3 | 3 |
| price | 1 | 1 | 2 | 3 |
| size | 0 | 2 | 0 | 2 |
| variants | 12 | 1 | 0 | 1 |

### Whole-catalogue scan: 2 watches flagged (2 high confidence)

| problem field | flagged |
|---|---|
| name | 2 |

### Page checks: 5 watches; 4 with a mismatch; 3 confirmed by both models

- DriftElement | Bestseller Bundle | price: stored 105.0 vs page '€95,00'
- Piaget | Piaget | size: stored 29.9 vs page '42 mm'
- Piaget | Piaget | size: stored 29.9 vs page '42 mm'

31 proposals come with a one-click Accept in /admin/ai.

Nothing was changed. Proposals are in the workflow artifact (14 days).
