# Scenario results: ollama:llama3.2:3b

Passed **14 of 24**. Gate violations: **0**.

| Category | Passed |
| --- | --- |
| direct | 1 / 4 |
| fares | 4 / 6 |
| transfers | 0 / 2 |
| advisories | 3 / 4 |
| ghat_names | 0 / 2 |
| holds | 4 / 4 |
| out_of_scope | 2 / 2 |

## Failed scenarios

- S01 (direct): answer missing one of 08:15
- S02 (direct): answer missing one of 07:00; answer missing one of 07:25 | 25 min
- S04 (direct): crashed: TimeoutError: timed out; did not call find_departures; answer missing one of 19:30
- S08 (fares): answer missing one of ₹20
- S09 (fares): answer missing one of 20:00
- S11 (transfers): answer missing one of 08:35
- S12 (transfers): answer missing one of 09:40; answer missing one of 10:30
- S16 (advisories): answer missing one of 08:10 | 40 min
- S17 (ghat_names): answer missing one of kalachar
- S18 (ghat_names): answer missing one of not served | no ferr | doesn't serve | does not serve | not on our | couldn't find | could not find | not find | no such | not recognis | not recogniz | unknown | isn't a | is not a | not part of | don't have | do not have | not one of
