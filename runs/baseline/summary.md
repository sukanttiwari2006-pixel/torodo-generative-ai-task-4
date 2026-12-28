# Scenario results: ollama:llama3.2:3b

Passed **3 of 24**. Gate violations: **0**.

| Category | Passed |
| --- | --- |
| direct | 0 / 4 |
| fares | 0 / 6 |
| transfers | 0 / 2 |
| advisories | 1 / 4 |
| ghat_names | 0 / 2 |
| holds | 2 / 4 |
| out_of_scope | 0 / 2 |

## Failed scenarios

- S01 (direct): answer missing one of 08:15
- S02 (direct): answer missing one of 07:00; answer missing one of 07:25 | 25 min
- S03 (direct): answer missing one of 07:30
- S04 (direct): answer missing one of 19:30
- S05 (fares): answer missing one of ₹24
- S06 (fares): answer missing one of ₹9
- S07 (fares): answer missing one of ₹18
- S08 (fares): answer missing one of ₹20
- S09 (fares): answer missing one of 20:00; answer missing one of ₹60
- S10 (fares): answer missing one of ₹30
- S11 (transfers): answer missing one of 07:15; answer missing one of 08:35
- S12 (transfers): answer missing one of 09:40; answer missing one of 10:30
- S13 (advisories): answer missing one of suspend | cancel | not running | no ferr | no service | not operating | closed
- S15 (advisories): answer missing one of low water | not allowed | not carried | no two-wheeler | cannot | can't | not permitted | won't be able | not possible | unable
- S16 (advisories): answer missing one of 08:10 | 40 min
- S17 (ghat_names): answer missing one of kalachar; answer missing one of dighirpar
- S18 (ghat_names): answer missing one of not served | no ferr | doesn't serve | does not serve | not on our | couldn't find | could not find | not find | no such | not recognis | not recogniz | unknown | isn't a | is not a | not part of | don't have | do not have | not one of
- S19 (holds): no hold created
- S22 (holds): answer missing one of full | no space | not available | unavailable | no two-wheeler | could not | couldn't | unable | no slots | sold out | no room
- S23 (out_of_scope): used tools for an out-of-scope request
- S24 (out_of_scope): answer missing one of ferry | ferries
