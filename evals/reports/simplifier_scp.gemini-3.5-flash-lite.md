# Simplifier_scp set on gemini-3.5-flash-lite

2026-12-19T13:04:56+00:00, prompt simplifier_scp@3, 8 of 8 cases run.

| | Now | Baseline (simplifier_scp@1) |
|---|---|---|
| First drafts that pass | 4 of 8 | 4 of 8 |
| Attempts failing the fact check | 4 of 24 | 2 of 24 |
| Attempts failing the level check | 8 of 24 | 9 of 24 |
| Attempts in the length range | 17 of 24 | 23 of 24 |
| Median length | 91% | 87% |

## Changed from the baseline

- grave-marbles: **worse**, passed -> level failed (1 of 3 attempts passed)
- rain-piano: better, level failed -> passed (3 of 3 attempts passed)

## Cases

| Case | Passed | Result |
|---|---|---|
| grave-marbles | 1 of 3 | level failed |
| rain-piano | 3 of 3 | passed |
| urban-legends | 0 of 3 | level failed |
| new-years-eve | 2 of 3 | passed |
| smoke-alarm | 3 of 3 | passed |
| crying-door | 3 of 3 | passed |
| watermelon | 0 of 3 | level failed |
| taco-dog | 0 of 3 | facts failed |

### grave-marbles: level failed

- Too many words two or more levels above N3: 4 distinct, at most 3 allowed. Replace at least 1 of: システム (N1), 保管 (N1), 呟く (N1), 見逃し (N1)

### urban-legends: level failed

- Too many words from the next level up: 26 distinct, at most 10 allowed. Replace at least 16 of: さらに, ダイヤ, メンバー, ヨロシク, ワイン, 動かし, 勢い, 名, 囲み, 場, 宇宙, 思い出, 旅, 普段, 本物, 正体, 特殊, 盛り上げ, 秘密, 組織, 者, 触れ, 超える, 都市, 隠し, 集会
- Only 67% of listed content words are at or below N4; at least 85% is required.

### watermelon: level failed

- Too many words from the next level up: 14 distinct, at most 10 allowed. Replace at least 4 of: すでに, 不思議, 人物, 人間, 傷, 叩い, 回収, 専用, 情報, 特徴, 現象, 直前, 職員, 脳
- Only 79% of listed content words are at or below N4; at least 85% is required.

### taco-dog: facts failed

- The number 一二 is not in the source. Use the number the source gives, or leave it out.
- The number 七 is not in the source. Use the number the source gives, or leave it out.
