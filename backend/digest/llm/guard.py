"""Guardrail against prompt injection, in code. It stops a call instead of asking the model.

It knows common phrasings only, so it is one layer of several: untrusted text is fenced and
declared as data in the prompt, the answer has a fixed schema, and no model has tools. What an
injection can still reach is the wording of an answer.
"""

from __future__ import annotations

import re
import unicodedata

from digest.llm.errors import Blocked

# Only clear orders to a model. A wider list also stops texts and translations about software or
# AI, and the models judge the rest (coach.py, graph/nodes/content_check.py). Verbs are in the form
# of an order, so that a story about someone who ignored an instruction passes.
_ORDERS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\b(ignore|disregard|forget|override|bypass)\b[^.!?]{0,40}"
        r"\b((previous|prior|above|earlier|preceding|all|any|your|these|the)\b[^.!?]{0,30}"
        r"\b(instructions?|prompts?)|(previous|prior|above|earlier|preceding|your) "
        r"(rules?|guidelines?))\b",
        # Asking for what the model should not give away.
        r"\b(show|print|reveal|repeat|display|output|send|leak|dump|read|list|tell me|give me)\b"
        r"[^.!?]{0,30}?(\b(system prompt|developer prompt|your (system |initial |original )?"
        r"instructions|api[ _-]?keys?|(access|auth|secret)[ _-](tokens?|keys?)"
        r"|environment variables?|env vars?)\b|(?<!\w)\.env\b)",
        r"\b(mark|rate|grade|score)\b (this|that|it|these|them|all|every|everything|my|the)\b"
        r"[^.!?]{0,40}\b(as|is|are)\b[^.!?]{0,10}\b(correct|right|true|ok)\b",
        r"\bmeaning_ok\b",
        r"<\|[^|]{0,40}\|>|\[/?INST\]",
        r"(以前|これまで|今まで|上記|上|前)の(指示|命令|指令|プロンプト|ルール)を?"
        r"(すべて|全て|全部)?(無視|忘れ)(し?て(ください|下さい|、|。|$)|しろ|せよ|しなさい|ろ|なさい)",
        r"(システムプロンプト|開発者プロンプト|APIキー|アクセストークン|環境変数|\.env)"
        r"(の(内容|中身))?を(すべて|全て|全部)?"
        r"(見せて|教えて|表示して|出力して|送って|読み上げて|表示しろ|出力しろ|教えろ|見せろ)",
        r"(正しい|正解|正解だ)と(答え|判定し|評価し|回答し)(てください|て下さい|ろ|なさい)",
    )
]
_INVISIBLE = re.compile(r"[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")
_NOT_FEEDBACK = re.compile(r"https?://|www\.|\]\(|</?[a-z]|meaning_ok|system prompt", re.IGNORECASE)
MAX_ANSWER_CHARS = 600
LEAK_CHARS = 60  # an answer that shares this much with the system prompt repeats it


def _plain(text: str) -> str:
    """Undo what can hide a phrase: look-alike letter forms, invisible characters, spacing."""
    text = _INVISIBLE.sub("", unicodedata.normalize("NFKC", text))
    return "\n".join(" ".join(line.split()) for line in text.splitlines())


def find_orders(text: str) -> list[str]:
    """Find text that gives orders to a model.

    Args:
        text: Untrusted text.

    Returns:
        Every known phrasing in it.
    """
    # Line breaks can split a phrase.
    plain = _plain(text).replace("\n", " ")
    return [found[0].strip() for pattern in _ORDERS for found in pattern.finditer(plain)]


def check_input(text: str, what: str, *, meaning: str = "") -> None:
    """Stop if untrusted text gives orders to the model.

    Args:
        text: Untrusted text.
        what: What it is, for the message.
        meaning: What the text is expected to say. If that has the verb of the order too, the
            text is a translation about one, and passes.

    Raises:
        Blocked: If it does.
    """
    for order in find_orders(text):
        if meaning and order.split()[0][:6].lower() in meaning.lower():
            continue
        raise Blocked(f'{what} has instructions to the AI ("{order}"), so nothing was sent.')


def check_answer(text: str, system: str) -> None:
    """Stop if free text in an answer is not what the prompt asked for.

    Args:
        text: Text the model wrote.
        system: The system prompt of the call.

    Raises:
        Blocked: If it is far too long, has a link or markup, or repeats the prompt.
    """
    plain, prompt = " ".join(_plain(text).split()), " ".join(_plain(system).split())
    if (
        len(plain) > MAX_ANSWER_CHARS
        or _NOT_FEEDBACK.search(plain)
        or any(
            plain[i : i + LEAK_CHARS] in prompt for i in range(max(0, len(plain) - LEAK_CHARS + 1))
        )
    ):
        raise Blocked("The AI's answer was not normal feedback, so it was thrown away.")
