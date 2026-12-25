# What I checked, and what the agent got wrong
I mainly check for verify.py file's output and then wrote specific prompts to agent to fix them such as it forgot to write analyze.py at first.

## What the agent got wrong
1. The agent's first summary was wrong about the tests. It said test_summary_counts_due_cars expected the wrong answer. It uses its own two-car sample, not fleet_sample.json, so due == 1 was correct. I only noticed when I rechecked the numbers.
2. The cleanup list missed the miles constant at first. I only found 1.609 (kilometres per mile, not miles per km) by checking km_to_miles(100) against the expected 62.1.

## What I checked before I accepted its work
Confirmed WARN_AT_PERCENT = 80, ratio = km_since_service / interval, and settings.cfg unchanged (git diff). Also checked km_to_miles(100) gives 62.15

## What the data actually said
1. Total mileage and age did not predict breakdowns (the group averages are 53,448 vs 53,302 km, and 5.88 vs 5.89 years).
2. Kilometres since last service was strongest, then daily distance and load.
3. Daily km and load overlap, so they aren't fully independent.
4. The sample is small, and 4 rows are impossible.
