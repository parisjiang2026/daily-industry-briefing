from daily_brief.text import (
    cut_at_sentence, direction_of, strip_markdown, title_main, tokenize,
    wrap_by_chars, wrap_by_width,
)


def test_tokenize_mixed_cjk_and_latin():
    # Numerals (incl. decimal point) stay as one token; CJK chars are atomic.
    assert tokenize("ABC-12 涨 3.5%") == ["ABC-12", "涨", "3.5", "%"]


def test_wrap_by_width_keeps_trailing_punctuation():
    lines = wrap_by_width("甲乙丙，丁", lambda s: len(s) * 10, 40)
    assert "".join(lines) == "甲乙丙，丁"
    assert lines[0].endswith("，")


def test_wrap_by_chars():
    # Wrapping is token-based, so a latin run is never split mid-word.
    assert wrap_by_chars("甲乙丙丁戊", 3) == ["甲乙丙", "丁戊"]
    assert wrap_by_chars("abc def", 3) == ["abc", "def"]


def test_cut_at_sentence_hard_never_exceeds():
    long = "这是一个很长的句子没有标点" * 10
    assert len(cut_at_sentence(long, 20, hard=True)) <= 21  # + ellipsis


def test_cut_at_sentence_prefers_sentence_end():
    assert cut_at_sentence("示例内容结束了。后面还有。", 8) == "示例内容结束了。…"


def test_strip_markdown_and_title():
    assert strip_markdown("**标题**") == "标题"
    assert title_main("示例：副标题") == "示例"


def test_direction_of_signs_and_numbers():
    assert direction_of("+1") == "up"
    assert direction_of("↑2") == "up"
    assert direction_of("-1") == "down"
    assert direction_of("↓2") == "down"
    assert direction_of("0.00%") == "flat"
    assert direction_of(3) == "up"
    assert direction_of(-3) == "down"
    assert direction_of(0) == "flat"
