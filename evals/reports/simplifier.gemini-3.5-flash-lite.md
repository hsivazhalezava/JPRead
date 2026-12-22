# Simplifier set on gemini-3.5-flash-lite

2026-12-22T21:51:22+00:00, prompt simplifier@8, 15 of 15 cases run.

| | Now | Baseline (simplifier@8) |
|---|---|---|
| First drafts that pass | 3 of 15 | 6 of 15 |
| Attempts failing the fact check | 13 of 45 | 12 of 45 |
| Attempts failing the level check | 33 of 45 | 20 of 45 |
| Attempts in the length range | 22 of 45 | 16 of 45 |
| Median length | 76% | 72% |

## Changed from the baseline

The grading settings or the word list changed since the baseline, so no case is compared with it.


## Cases

| Case | Passed | Result |
|---|---|---|
| pension-agency | 0 of 3 | level failed |
| rio-olympics | 0 of 3 | level failed |
| open-air-museum | 0 of 3 | level failed |
| toilet-survey | 0 of 3 | level failed |
| exam-question | 3 of 3 | passed |
| hayabusa | 0 of 3 | facts and level failed |
| neutrino | 2 of 3 | passed |
| train-ticket | 3 of 3 | passed |
| okinawa-rain | 0 of 3 | level failed |
| youtube-sale | 0 of 3 | facts and level failed |
| urawa-coach | 1 of 3 | level failed |
| roller-coaster | 0 of 3 | facts and level failed |
| liberia-election | 0 of 3 | facts and level failed |
| tokyo-blackout | 0 of 3 | facts failed |
| merapi | 0 of 3 | level failed |

### pension-agency: level failed

- Only 68% of listed content words are at or below N3; at least 82% is required.

### rio-olympics: level failed

- Only 60% of listed content words are at or below N4; at least 82% is required.

### open-air-museum: level failed

- Too many words two or more levels above N4: 9 distinct, at most 4 allowed. Replace at least 5 of: 到達 (N2), 周年 (N2), 宿泊券 (N2), 恵まれ (N2), 施設 (N1), 訪れ (N2), 野外 (N2), 長女 (N2), 館長 (N2)
- Only 69% of listed content words are at or below N4; at least 82% is required.

### toilet-survey: level failed

- Only 77% of listed content words are at or below N4; at least 82% is required.

### hayabusa: facts and level failed

- The number 二〇 is not in the source. Use the number the source gives, or leave it out.
- The number 七 is not in the source. Use the number the source gives, or leave it out.
- Too many words two or more levels above N3: 5 distinct, at most 4 allowed. Replace at least 1 of: 入れ物 (N1), 小惑星 (N1), 機体 (N1), 距離 (N1), 軌道 (N1)
- Too many words from the next level up: 14 distinct, at most 12 allowed. Replace at least 2 of: さらに, つながる, 乱れ, 作業, 充電, 再び, 安定, 帰還, 打ち上げ, 本格的, 漏れ, 燃料, 開発, 順調

### okinawa-rain: level failed

- Only 79% of listed content words are at or below N3; at least 82% is required.

### youtube-sale: facts and level failed

- The name アメリカ is not in the source. Write names exactly as the source does and add no others.
- The name ユーチューブ is not in the source. Write names exactly as the source does and add no others.
- Too many words two or more levels above N3: 5 distinct, at most 4 allowed. Replace at least 1 of: シェア (N1), 市場 (N1), 投稿 (N1), 著作権 (N1), 買収 (N1)
- Only 75% of listed content words are at or below N3; at least 82% is required.

### urawa-coach: level failed

- Only 81% of listed content words are at or below N3; at least 82% is required.

### roller-coaster: facts and level failed

- The number 二〇 is not in the source. Use the number the source gives, or leave it out.
- Only 81% of listed content words are at or below N3; at least 82% is required.

### liberia-election: facts and level failed

- The number 一九九 is not in the source. Use the number the source gives, or leave it out.
- The number 三 is not in the source. Use the number the source gives, or leave it out.
- The number 百万千三百五十万 is not in the source. Use the number the source gives, or leave it out.
- The number 二 is not in the source. Use the number the source gives, or leave it out.
- The name 十人 is not in the source. Write names exactly as the source does and add no others.
- Too many words two or more levels above N3: 7 distinct, at most 4 allowed. Replace at least 3 of: 崩壊 (N1), 政権 (N1), 登録 (N1), 監視 (N1), 監視団 (N1), 票 (N1), 立候補 (N1)
- Too many words from the next level up: 21 distinct, at most 12 allowed. Replace at least 9 of: 世代, 候補, 元, 制度, 含め, 大臣, 安定, 投票, 投票所, 投票率, 政府, 最優秀, 有力, 深夜, 混乱, 臨時, 行列, 解放, 議会, 過半数, 選挙
- Only 75% of listed content words are at or below N3; at least 82% is required.

### tokyo-blackout: facts failed

- 四0 is not a correct number: it mixes two ways of writing. Write it in digits (2018) or the way the source does.

### merapi: level failed

- Too many words two or more levels above N4: 8 distinct, at most 4 allowed. Replace at least 4 of: ふもと (N2), 中央 (N2), 住民 (N2), 恐れ (N2), 活発 (N2), 溶岩 (N2), 火山 (N1), 警告 (N2)
- Only 69% of listed content words are at or below N4; at least 82% is required.
