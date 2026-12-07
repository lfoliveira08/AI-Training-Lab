# Mastery and review

Mastery and review dates are computed from solved problems. There is nothing to grade by hand.

## Points and mastery

| Difficulty | Points |
|---|---|
| Easy | 1 |
| Medium | 2 |
| Hard | 3 |

For a concept, **mastery = round(5 x solved points / total points of the concept's problems)**, from 0 to 5. It is only ever raised automatically. Status becomes `practiced` at mastery 3 or more and `mastered` at 5.

## Review schedule

Solving a problem sets *Last studied* to today and schedules **Next review** from the new mastery:

| Mastery | Next review after |
|---|---|
| 0 or 1 | 1 day |
| 2 | 3 days |
| 3 | 7 days |
| 4 | 14 days |
| 5 | 30 days |

A wrong attempt pulls Next review forward to tomorrow.

The home page lists concepts that are due or overdue under **Due for review**, with a link to a problem to practice. Due state is recomputed in the browser, so it stays right if you leave the page open past midnight.

## Updating a row by hand

When Claude updates a concept row after `/study`, a lab or anything else, it keeps the 7-column format and sets *Next review* with the same schedule from the Last studied date:

`| Concept | Topic note | Status | Mastery | Last studied | Next review | Next step |`
