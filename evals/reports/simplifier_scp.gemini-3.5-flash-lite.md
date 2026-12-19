# Simplifier_scp set on gemini-3.5-flash-lite

2026-12-19T11:20:20+00:00, prompt simplifier_scp@1, 8 of 8 cases run.

Saved as the baseline.

| | Result |
|---|---|
| First drafts that pass | 4 of 8 |
| Attempts failing the fact check | 2 of 24 |
| Attempts failing the level check | 9 of 24 |
| Attempts in the length range | 23 of 24 |
| Median length | 87% |

## Cases

| Case | Passed | Result |
|---|---|---|
| grave-marbles | 3 of 3 | passed |
| rain-piano | 1 of 3 | level failed |
| urban-legends | 0 of 3 | level failed |
| new-years-eve | 3 of 3 | passed |
| smoke-alarm | 2 of 3 | passed |
| crying-door | 3 of 3 | passed |
| watermelon | 0 of 3 | level failed |
| taco-dog | 1 of 3 | facts failed |

### rain-piano: level failed

- Only 84% of listed content words are at or below N4; at least 85% is required.

### urban-legends: level failed

- Too many words from the next level up: 20 distinct, at most 10 allowed. Replace at least 10 of: ダイヤ, ヨロシク, ワイン, 動かし, 勢い, 参加者, 姿, 宇宙, 思い出, 旅, 普段, 本物, 特殊, 盛り上げ, 秘密, 組織, 超える, 都市, 隠し, 集会
- Only 71% of listed content words are at or below N4; at least 85% is required.

### watermelon: level failed

- Too many words two or more levels above N4: 4 distinct, at most 3 allowed. Replace at least 1 of: プログラム (N2), 出血 (N1), 悲鳴 (N1), 確率 (N2)
- Too many words from the next level up: 12 distinct, at most 10 allowed. Replace at least 2 of: たたい, 不思議, 人間, 専用, 情報, 検査, 現象, 直前, 瞬間, 職員, 脳, 起こる
- Only 78% of listed content words are at or below N4; at least 85% is required.

### taco-dog: facts failed

- The number 十二 is not in the source. Use the number the source gives, or leave it out.
- The number 七 is not in the source. Use the number the source gives, or leave it out.
