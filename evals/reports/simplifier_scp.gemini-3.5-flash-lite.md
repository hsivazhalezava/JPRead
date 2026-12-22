# Simplifier_scp set on gemini-3.5-flash-lite

2026-12-22T22:00:31+00:00, prompt simplifier_scp@3, 8 of 8 cases run.

| | Now | Baseline (simplifier_scp@1) |
|---|---|---|
| First drafts that pass | 3 of 8 | 4 of 8 |
| Attempts failing the fact check | 3 of 24 | 2 of 24 |
| Attempts failing the level check | 13 of 24 | 9 of 24 |
| Attempts in the length range | 16 of 24 | 23 of 24 |
| Median length | 87% | 87% |

## Changed from the baseline

The grading settings or the word list changed since the baseline, so no case is compared with it.


## Cases

| Case | Passed | Result |
|---|---|---|
| grave-marbles | 0 of 3 | level failed |
| rain-piano | 3 of 3 | passed |
| urban-legends | 0 of 3 | level failed |
| new-years-eve | 2 of 3 | passed |
| smoke-alarm | 0 of 3 | level failed |
| crying-door | 2 of 3 | passed |
| watermelon | 0 of 3 | level failed |
| taco-dog | 1 of 3 | facts failed |

### grave-marbles: level failed

- Too many words from the next level up: 16 distinct, at most 12 allowed. Replace at least 4 of: わずか, 一瞬, 下, 出来事, 呟く, 姿, 完了, 持ち上げ, 新規, 決断, 無縁, 現状, 瞬間, 蒸し暑い, 見逃し, 認識

### urban-legends: level failed

- Too many words two or more levels above N4: 13 distinct, at most 4 allowed. Replace at least 9 of: さらに (N2), ダイヤモンド (N2), 伝説 (N1), 勢い (N2), 姿 (N2), 次元 (N1), 激しく (N2), 特殊 (N2), 盛り上げ (N2), 組織 (N2), 部隊 (N1), 都市 (N2), 集会 (N2)
- Only 69% of listed content words are at or below N4; at least 82% is required.

### smoke-alarm: level failed

- Too many words from the next level up: 15 distinct, at most 12 allowed. Replace at least 3 of: ネジ, 両面, 加わる, 区域, 固定, 地域, 外れ, 対象, 支える, 本来, 用心, 立ち上がり, 連続, 遠ざかる, 離れ

### watermelon: level failed

- Too many words two or more levels above N4: 5 distinct, at most 4 allowed. Replace at least 1 of: ネット (N2), 悲鳴 (N1), 投稿 (N1), 現象 (N2), 職員 (N2)

### taco-dog: facts failed

- The number 一二 is not in the source. Use the number the source gives, or leave it out.
- The number 七 is not in the source. Use the number the source gives, or leave it out.
