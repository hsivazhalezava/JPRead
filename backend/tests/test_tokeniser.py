from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from digest.grading.tokeniser import tokenize


def test_threads_can_tokenize_at_the_same_time() -> None:
    # The server looks up words while a lesson is made. Sudachi refuses to share a tokenizer.
    texts = ["日本の会社が新しい電車を作りました。" * 5, "容疑者は駅で話した。" * 5] * 200
    expected = {text: tokenize(text) for text in texts}
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(tokenize, texts)) == [expected[text] for text in texts]
