# Sources

Code: `digest/sources/`. Every source gives `Article` and `CatalogItem` objects (`digest/models.py`).

Rules for all sources:
- Identify the app in the User-Agent. One request at a time, at least 2 seconds apart. Cache every response.
- Check robots.txt and site terms first. Do this for each new site, and record the result here. If automated access is not allowed, use a manually curated URL list or an official dump.
- Store the raw text once and never refetch unchanged pages.
- Skip any item whose licence or author cannot be determined.
- The learner can leave topics out of lessons: `content.exclude` in `config.yaml`, changed in Settings. Default: sexual content, graphic self-harm. A model reads the whole text before it becomes a lesson. This applies to every source except Tadoku, whose books no model reads, and a new source gets it without code of its own (D38).

## Wikinews (ja)
- About 3,700 articles. The project has been read-only since May 2026, so import the archive once.
- Use the official `jawikinews` `pages-articles` dump from dumps.wikimedia.org, pinned to one dump date and checksum (D3).
- Import only published articles (公開中, アーカイブ済, 自動アーカイブ済) that have a `{{日付}}` publication date.
- Licence: CC BY 4.0. Skip articles published before 25 September 2005 (D4).
- Clean out templates, infoboxes, source lists, categories and navigation.
- Skip stubs under 300 characters.
- **Always show the original publication date.** The adapted text must not imply that the event is recent.

## SCP Foundation Japan
- Import from the [TeamDelta/scp-wiki-jp](https://huggingface.co/datasets/TeamDelta/scp-wiki-jp) dataset, pinned to one revision. Never fetch from Wikidot: its terms prohibit automated reading (D30).
- Use original Japanese works only: Tales and SCP articles. Skip translated works, because most do not name the original author.
- Pick from the shortest unread ones (`curator_story_pool`), sampled anew for each run.
- Keep redactions (█) as they are. They are part of the SCP style.
- Licence: the works are CC BY-SA 3.0, or 4.0 where the credit box of the page says so. The dataset is CC BY-SA 4.0. Credit the wiki, the author, the title, the URL and the licence. Adapted lessons are CC BY-SA 4.0, which 3.0 allows. Skip pages with another licence.
- Text only. Do not download images: their licences vary and some are not CC BY-SA.
- Remove ratings, navigation, collapsible controls and licence boxes from the text, but keep the attribution data. Remove hidden links. Show ruby readings in brackets after the word. They are stored marked (`\（灯|ひ\）`) to tell them from the author's brackets. The audio says a kana reading in place of the word, and otherwise the word.
- Skip artwork, manga and jokes.
- Keep a small editable glossary of recurring terms in `data/scp_terms.yaml` (for example 財団, 収容, Dクラス職員), with the wiki's English for each. These do not count as level failures.
- Horror is welcome. The curator reads each candidate in full and rejects the topics the learner leaves out, so there is no second check. It also rejects unreadable texts, such as ciphers or song lyrics. A rejected work is not read again, unless its category is allowed later.

## Tadoku
- Graded books from tadoku.org, as PDF. Some have an MP3 narration.
- Licence: CC BY-NC-ND 4.0. Credit NPO多言語多読 and the authors named on the book's page. **Show them unmodified.**
- No simplification, no text extraction and no generated audio, so furigana, word lookup and sentence highlighting are not available.
- Take the books from the site's [list of free books](https://tadoku.org/japanese/free-books/), one page, stored in the database. Read it again only when it is over 30 days old or every book has been read. Of a book's own page, only that of the book being opened is read, for its credits and files. Do not crawl the site (D29).
- Lessons take the next unread book with narration, easiest first, from `sources.tadoku.start_level` (default 2, which is N4). **This is an exception:** every other source follows the level in Settings, Tadoku does not. Its books are already written for a level and cannot be adapted, and reading many easy books first is the Tadoku method. A book without the CC BY-NC-ND notice or credits is skipped.
- Download a book's files once, when its lesson is made, into `data/downloads/tadoku/`. If they are deleted, opening the lesson downloads them again (D29).
- UI: our own page reader (pdf.js, D39), and the same player controls as the other lessons, moving by 10 seconds instead of by sentence. Show Tadoku's own level, with the JLPT level that [Tadoku gives for it](https://tadoku.org/japanese/levels/): 1 is N5, 2 is N4, 3 is N3, 4 is N3-N2, 5 is N2-N1.
- Show the pages as they are, also in the dark theme: do not change their colours.
- Never commit or export Tadoku files.

## Pasted text
A private "paste text" option for the learner's own study. It is marked `licence = private`, can be adapted locally, and can never be exported.

- The form is on the Library screen, and on Today when the source is Pasted text: a title and up to 20,000 characters. Long texts become several lessons.
- A run with the source `paste` takes the text pasted last, then one that is in progress. No curator call.
- It has its own simplifier prompt, `simplifier_paste.md`, because the text can be a diary or a letter: 今日 and 昨日 stay as they are (D36).

## Decisions

### D3, D4. Wikinews: one pinned dump

- The wiki has been closed and read-only since May 2026, so one `pages-articles` dump, pinned by date and SHA-1, is the whole archive.
- There is no API fallback: robots.txt disallows `/w/`. Article pages are linked for credit and never fetched.
- The dump has only the latest revision of each page. The publication date therefore comes from the article's `{{日付}}` template, and the credit goes to "Wikinews contributors" with a link to the page history. The full-history dump is being retired and is not available.
- Licence: the site footer declares CC BY 4.0 for text posted from 25 September 2005 on. Text from before the 2024-25 licence update was contributed under 2.5, which allows the same things.
- Articles from before 25 September 2005 are skipped, because no source states their licence.

### D30. SCP: a dataset, not Wikidot

- The [Wikidot terms](https://www.wikidot.com/legal:terms-of-service) prohibit automated reading, although robots.txt allows it. A hand-picked URL list would not help, since the app would still fetch the pages. Texts come from [TeamDelta/scp-wiki-jp](https://huggingface.co/datasets/TeamDelta/scp-wiki-jp), pinned to one revision.
- The wiki is CC BY-SA 3.0 (some pages 4.0) and the dataset 4.0. Adapted lessons are 4.0, which 3.0 allows for adaptations.
- Original Japanese works only. Most translations do not name the original author.
- The importer reads the wikitext, because the dataset's `text` column keeps credit boxes, scripts and template variables. A page whose markup cannot be turned into text is skipped, not patched.
- Also skipped: artwork and manga (the pictures carry the story) and jokes (broken or playful Japanese).
- Redactions (█) stay. They are part of the style.

The curator reads stories in full, because tags and keywords miss excluded content. To keep that cheap, they are a sample of the shortest unread ones. News is sampled for each run too, from all articles.

- It also rejects unreadable texts such as ciphers and lyrics. Otherwise they would stay among the shortest stories and take up places in the sample. That reason is narrow and needs a quote: with a broader one, Flash-Lite rejected nearly every story it did not pick.
- A rejection is stored as a content tag, not as a failure, so a story comes back when the learner allows its category.

Stories have their own curator and simplifier prompts. The fidelity prompt is shared, with extra rules added only for stories, so that what is sent for news stays the same. Relative dates such as 昨年 are left as they are, because in fiction they do not count from the publication date.

Dialogue: at N2 and N1 every quoted line stays quoted. At N4 and N3 it may be retold where that is easier to read. This is version 3 of `simplifier_scp.md`, accepted by the owner. It passes 4 of 8 cases, as version 1 does in the baseline. Fact failures (4 of 24 attempts, was 2) and drafts in the length range (17 of 24, was 23) are known and accepted.

### D29. Tadoku: books shown unmodified

- The licence is CC BY-NC-ND 4.0, and the [site's rules](https://tadoku.org/japanese/en/free-books-en/note-en/) also forbid adding translations, explanations or tests.
- Books have their own path in the graph, `pick_book` -> `package`. No step that reads or changes text can be reached from it, and a test walks the graph to prove it. It needs no LLM key, word list or VOICEVOX.
- There is no API, and a hand-kept catalogue would go out of date. The app reads the one page that lists the books, and then only the pages of the books it tries. It is not a crawl.
- The level in Settings is ignored. Books are already written for a level, so lessons go from the easiest up, starting at Tadoku level 2 (N4).
- Files are downloaded, not linked, so that lessons work offline and the site gets one request per file. A deleted file is downloaded again when the lesson is opened.

When something is wrong with the site:

| Case | What happens |
|---|---|
| Book without a licence notice or credits, or with a missing file | Skipped for good |
| Three unusable books in a row | Taken for a new page layout. The run fails and none of them is ruled out |
| List page cannot be read | The stored list is used |
| Any other download error | The run fails and can be tried again |

### D36. Pasted texts are a source of their own

- "Pasted text" is a source like the others, so runs, resuming and long texts need no second path. The text pasted last comes first, because the learner has just pasted it.
- It has its own simplifier prompt. The news prompt forbids 今日 and turns 昨年 into a year, which is wrong in a diary.
- There is no evaluation set for that prompt yet.
- The licence code is `private`, with `allow_share` off. Nothing exports lesson text yet, so there is no check for it in code; it comes with the samples ([release](../features/release.md)). The word list CSV holds single words only.
- Like every lesson it goes to Gemini's free tier, and to Langfuse if that is on. The form says so.

### D38. Topics left out apply to every source

- They used to apply to SCP only, whose curator reads stories in full. The news curator sees only titles and openings, and a pasted text has no curator.
- The check is a step of its own after the curator, not a rule in each curator prompt. It runs unless the curator has read the text in full, so a new source is covered by default. The existing prompts did not change.
- It costs one Lite request for each new text, none for later parts or when nothing is left out.
- A left-out text gets the topic as a content tag and stays unused, so it comes back when the topic is allowed. This is how SCP stories already worked.
- A pasted text is refused too, although the learner chose it. The message names the topic, and allowing it in Settings and trying again continues the run.
- A text that has been started is not checked again if the topics change.
- There is no evaluation set for the check yet.
