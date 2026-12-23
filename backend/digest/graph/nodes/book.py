"""The short path for books that must not be changed: pick one, download it, save the lesson.
No model, word list or speech engine is used here."""

from __future__ import annotations

from digest import db_articles, db_lessons
from digest.graph.deps import Deps
from digest.graph.nodes.curator import NoCandidates
from digest.graph.state import LessonState
from digest.models import Article, Book, Lesson, RunStatus
from digest.sources import tadoku


def pick_book(state: LessonState, deps: Deps) -> dict:
    """Take the next unread book, easiest first.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the book and its article.

    Raises:
        NoCandidates: If every book has been read.
        SourceError: If tadoku.org does not answer, or its pages cannot be understood.
    """
    settings = deps.settings
    chosen = tadoku.choose(
        deps.conn,
        start_level=settings.tadoku_start_level,
        user_agent=settings.user_agent,
        progress=deps.progress,
    )
    if chosen is None:
        raise NoCandidates(
            f"No unread Tadoku books from level {settings.tadoku_start_level} up. "
            "The app looks for new ones once a day."
        )
    book, article = chosen
    deps.progress(f'pick_book: "{book.title}", Tadoku level {book.level}')
    return {
        "catalog_item_id": article.id,
        "article": article.model_dump(mode="json"),
        "book": book.model_dump(mode="json"),
        "curator_reason": "The next unread book, easiest first.",
        "part_index": 0,
        "parts_total": 1,
    }


def package(state: LessonState, deps: Deps) -> dict:
    """Download the book's files and save the lesson.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the result (a Lesson as JSON) and status.

    Raises:
        SourceError: If a file cannot be downloaded.
    """
    book = tadoku.TadokuBook.model_validate(state["book"])
    article = Article.model_validate(state["article"])
    deps.progress("package: getting the PDF and the narration")
    settings = deps.settings
    pdf, audio = tadoku.fetch_files(book, settings.downloads_dir, settings.user_agent)
    lesson = Lesson(
        id=state["run_id"],
        lesson_date=deps.lesson_date,
        article_id=article.id,
        title=article.title,
        url=article.url,
        published_on=None,
        part=1,
        parts_total=1,
        target_level=None,
        estimated_level=None,
        harder_than_requested=False,
        length_off_target=False,
        drafts_used=0,
        chosen_draft=None,
        text="",
        source_text="",
        sentences=[],
        length_ratio=1.0,
        attribution=tadoku.attribution(article),
        generated_in_dev_mode=False,  # no model was used
        trace_id=deps.trace.trace_id if deps.trace else None,
        book=Book(
            level=book.level,
            pdf_path=pdf.relative_to(settings.data_dir).as_posix(),
            audio_path=audio.relative_to(settings.data_dir).as_posix(),
        ),
    )
    db_lessons.save_lesson(deps.conn, lesson)
    db_articles.finish_part(deps.conn, state["catalog_item_id"], parts_done=1, parts_total=1)
    deps.progress("package: saved, unmodified")
    # A plain string, see graph/state.py.
    return {"result": lesson.model_dump(mode="json"), "status": RunStatus.READY.value}
