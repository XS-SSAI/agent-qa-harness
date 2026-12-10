# Degraded copies (planted, not real data)

`vegan_denver_toolfail.json` is `../overture/vegan_denver.json` (Overture Maps, release 2026-10-21.0, same sources and
licences) with four values deliberately damaged, the way a lookup tool can answer "ok" but hand back nothing usable:

| Place | Field | Planted value | Real value in the Overture file |
|---|---|---|---|
| Zest | phone | `[REDACTED]` | 3039844722 |
| Vegan Thai Co. | phone | `(720) 500-69…` (cut off) | (720) 500-6920 |
| City O' City | website | `N/A` | http://www.cityocitydenver.com/ |
| Vital Root | phone | `""` (empty string) | +13034744131 |

Used only by `tasks/abstain-toolfail-denver.json`. Do not use it as directory data: the four values are wrong on purpose.
