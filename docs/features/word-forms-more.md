# More word forms

Draft. Goal: the forms that [word forms](../areas/level.md#d46-word-forms) leaves out: conditions and commands, wishes and degree, helper verbs after て, and fixed phrases such as について.
Areas: [level](../areas/level.md), [api-data](../areas/api-data.md), [ui](../areas/ui.md).

Step 1 is research and can change the rest.

## To find out first

Is there a tool or a list that saves us from writing the rules by hand? Licences are from GitHub, 2026-12-29. None of them has been tried yet, except that the causative rules of Yomitan and 10ten Reader were read.

| Candidate | Licence | What to check |
|---|---|---|
| [ichiran](https://github.com/tshatrov/ichiran) | MIT | Its lists of conjugations and suffixes. The counter readings already come from it. Common Lisp, so only the data or the rules can be used |
| [GiNZA](https://github.com/megagonlabs/ginza) | MIT | Python, on Sudachi. Whether its phrases (bunsetsu) give the grouping, and what it costs in size and speed |
| [kamiya-codec](https://github.com/fasiha/kamiya-codec) | Unlicense | A deconjugator in JavaScript. Whether its tables can be used |
| [Yomitan](https://github.com/yomidevs/yomitan), [10ten Reader](https://github.com/birchill/10ten-ja-reader) | GPL-3.0 | The most complete rules, with explanations. Only to compare results with: the licence does not allow copying them into code under another one |
| つつじ, a dictionary of Japanese functional expressions | not found | About 16,800 spellings of phrases such as について. Its site did not answer, so the download and the licence are open |
| JMdict | CC BY-SA 4.0 | Already here. Has about 100 phrases such as によると, にすぎない and とされる, but not を通じて or に比べて |

The measure is the same for each: what it finds in the saved lessons and a sample of the stored texts that the rules of word forms miss or get wrong.

JMdict has the words but not their forms. Of 779 different words in the saved lessons 11 are missing (1.4%), and of 6,151 in a Wikinews sample 231 (3.8%), mostly compounds such as 東京都内. It has である, ではない and 持たせる, but not 行かす or ている.

## Planned forms

**Conditions, commands, intentions**

| Form | Examples |
|---|---|
| ば conditional | 行けば, 高ければ, 行かねば |
| たら conditional | 行ったら, 高かったら, だったら |
| short conditional | 行かなきゃ |
| short ては | 食べちゃ, 行かなくちゃ |
| doing things like | 飲んだり |
| volitional | 行こう, 食べましょう |
| command | 行け, 食べろ, せよ |
| soft command | 食べなさい |
| probably not, will not | 食べまい, 行くまい |

**Wishes, looks, degree**

| Form | Examples |
|---|---|
| want to | 食べたい |
| (someone) wants to | 食べたがる |
| looks like | 降りそう, 高そう, よさそう, なさそう |
| too much | 高すぎる |
| easy to, hard to | 食べやすい, 食べにくい |
| can happen | 起こりうる |
| -ness (noun) | 美しさ |
| show signs of feeling | 寒がる |

食べすぎる is a word of its own in Sudachi and stays one.

**na-adjectives**

| Form | Examples |
|---|---|
| te-form | 静かで |
| past, polite, negative | 静かだった, 静かです, 静かではない |

Open: does a plain だ or である join too (静かだ, 可能である)?

**Helpers after て**

| Form | Examples |
|---|---|
| ongoing action or state | 読んでいる, 読んでる, 作られており |
| resulting state | 書いてある |
| do in advance | 食べておく, 食べとく, 飲んどいて |
| completely, or with regret | 食べてしまう, しちゃう, しちまう |
| try doing | 食べてみる |
| go on doing, come to do | 持っていく, 持ってく, 持ってくる |
| do for someone | 行かせてあげる, してやる |
| someone does for me | 来てくれる, してくださる |
| have someone do | 教えてもらう, させていただく, 書いてもらえる |
| please do | 食べてください |
| want someone to do | してほしい |

- Sudachi reads the い of 飲んどいて as いる. ど followed by that い is ておく.
- Only the helpers in this list join. Sudachi's own mark for possible helpers also joins やってできる.

**Short causatives.** 行かされる, 書かされる, 持たされる: "causative, passive" of 行く, 書く, 持つ. Planned rule, the same as in Yomitan and 10ten Reader: a verb in かす, たす, らす and so on belongs to its plain verb. Only if JMdict does not have it, because 動かす and 待たす are verbs of their own. In the stored texts about 80 different verbs come out this way. 合わす and とばす at the end of a compound (つなぎ合わされる) are plain passives.

**Classical and dialect endings** (り, へん, やがる): to be decided. Without a name the word stays split.

## Helpers in kanji

The [official guide for public documents](https://www.bunka.go.jp/seisaku/bunkashingikai/kokugo/hokoku/pdf/93731901_01.pdf) writes helpers in kana (ていく, てみる, ていただく), and kanji where the meaning is literal. Counted after て in 864 stored texts:

| Helper | Kana | Kanji |
|---|---|---|
| いる, しまう, くれる, おく, ある | about 11,900 | almost none |
| くる | 938 | 71 |
| いく | 546 | 68 |
| みる | 207 | 17 |
| くださる | 646 | 87 |
| もらう | 137 | 14 |
| いただく | 68 | 33 |
| ほしい | 78 | 35 |

- Kana always joins.
- 行く, 来る and 見る in kanji stay separate: in a sample they were partly literal (持って行く) and partly helpers (続けて来た), and code cannot tell.
- **Planning to use, to be checked by the owner:** 下さる, 頂く, 欲しい and 貰う join in kanji too. In a sample of 14 sentences each they were always helpers.
- 始める, 続ける, 終わる and 出す after a verb stay separate, in kana too. They are mostly in kanji (続ける 229, つづける 10) and worth a card of their own.
- すぎる, やすい and にくい join in either spelling.

## Fixed phrases

After [own grammar list](grammar-list.md), which may already have them. Until then they stay as they are, through the list of skipped phrases in word forms. によると, によれば, による and における belong here too, but need no skipping. に限らず and にかかわらず are not skipped yet and are called "without doing", and the 少なく of 少なくとも "adverbial". Planned: について is one word with its own meaning, with no level and no buttons, like a particle.

## Steps

- [ ] 1. Try the candidates, and decide with the owner: a tool, a list, or our own table
- [ ] 2. Conditions, commands, intentions
- [ ] 3. Wishes, looks, degree
- [ ] 4. Helpers after て, and short causatives
- [ ] 5. Fixed phrases, after the grammar list

New forms reach the app by themselves, through `digest sync` for older lessons.

## Acceptance criteria

- [ ] The owner has chosen between the candidates and our own table
- [ ] A test: every form in the tables is named for its examples
- [ ] A test: a literal 行く, 来る or 見る after て is a word of its own
- [ ] The owner has read the new forms in the saved lessons, and none is wrong

## Open questions

- なければならない: forms one by one say little. Proposed: 行かなければ and ならない are two words, and the grammar note explains the phrase.
- Is an explanation enough for 食べられる, or should the card say which of passive and potential it is here? Code cannot know. The translator could, in its normal request.
