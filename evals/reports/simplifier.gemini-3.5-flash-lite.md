# Simplifier set on gemini-3.5-flash-lite

2026-12-19T00:30:03+00:00, prompt simplifier@8, 15 of 15 cases run.

| | Now | Baseline (simplifier@8) |
|---|---|---|
| First drafts that pass | 6 of 15 | 6 of 15 |
| Attempts failing the fact check | 12 of 45 | 12 of 45 |
| Attempts failing the level check | 20 of 45 | 20 of 45 |
| Attempts in the length range | 16 of 45 | 16 of 45 |
| Median length | 72% | 72% |

## Changed from the baseline

No case changed.

## Cases

| Case | Passed | Result |
|---|---|---|
| pension-agency | 3 of 3 | passed |
| rio-olympics | 0 of 3 | level failed |
| open-air-museum | 2 of 3 | passed |
| toilet-survey | 0 of 3 | level failed |
| exam-question | 3 of 3 | passed |
| hayabusa | 1 of 3 | level failed |
| neutrino | 3 of 3 | passed |
| train-ticket | 0 of 3 | level failed |
| okinawa-rain | 3 of 3 | passed |
| youtube-sale | 0 of 3 | facts failed |
| urawa-coach | 3 of 3 | passed |
| roller-coaster | 0 of 3 | level failed |
| liberia-election | 0 of 3 | facts failed |
| tokyo-blackout | 0 of 3 | facts and level failed |
| merapi | 0 of 3 | level failed |

### rio-olympics: level failed

- Only 72% of listed content words are at or below N4; at least 85% is required.

### toilet-survey: level failed

- Only 79% of listed content words are at or below N4; at least 85% is required.

### hayabusa: level failed

- Too many words two or more levels above N3: 4 distinct, at most 3 allowed. Replace at least 1 of: 小惑星 (N1), 掲載 (N1), 漏れ (N1), 軌道 (N1)

### train-ticket: level failed

- Too many words from the next level up: 12 distinct, at most 10 allowed. Replace at least 2 of: グループ, ルール, 今回, 円, 分, 変更, 担当者, 料金, 減っ, 発表, 種類, 連続
- Only 75% of listed content words are at or below N4; at least 85% is required.

### youtube-sale: facts failed

- The name アメリカ is not in the source. Write names exactly as the source does and add no others.
- The name ユーチューブ is not in the source. Write names exactly as the source does and add no others.

### roller-coaster: level failed

- Too many words two or more levels above N3: 7 distinct, at most 3 allowed. Replace at least 4 of: スペース (N1), ボルト (N1), 固定 (N1), 定期点検 (N1), 手当て (N1), 点検 (N1), 走行中 (N1)

### liberia-election: facts failed

- The number 二 is not in the source. Use the number the source gives, or leave it out.

### tokyo-blackout: facts and level failed

- The number 十四万 is not in the source. Use the number the source gives, or leave it out.
- The number 三十五 is not in the source. Use the number the source gives, or leave it out.
- The number 五 is not in the source. Use the number the source gives, or leave it out.
- 四0 is not a correct number: it mixes two ways of writing. Write it in digits (2018) or the way the source does.
- Too many words two or more levels above N3: 4 distinct, at most 3 allowed. Replace at least 1 of: クレーン (N1), ボルト (N1), 世帯 (N1), 閉じ込め (N1)

### merapi: level failed

- Too many words from the next level up: 19 distinct, at most 10 allowed. Replace at least 9 of: カラ, 中央, 今回, 住民, 副大統領, 可能性, 命令, 局, 州, 恐れ, 活動, 活火山, 活発, 火山, 火砕流, 煙, 現在, 警告, 願っ
- Only 57% of listed content words are at or below N4; at least 85% is required.
