import pytest

from dre.compression.extractive import OMISSION, compress_passage, estimate_tokens, verify_integrity
from dre.evidence.coverage import assess, fact_resolved_by
from dre.evidence.dedup import hamming, near_duplicate, simhash
from dre.evidence.extraction import extract_document, segment

HTML = """<html><head><title>T</title><script>alert('x')</script></head><body>
<nav>Home | About | Login</nav><div id="cookie-banner">Accept all cookies</div>
<article><h1>Widget 3.2</h1>
<p>Widget 3.2 was released on 1 June 2025 and reduces memory use by 18% compared with 3.1.</p>
<h2>Limits</h2><p>It does not support Python 3.8. The maximum file size is 2 GB per file.</p>
<table><tr><th>Plan</th><th>Price</th></tr><tr><td>Team</td><td>$49</td></tr></table></article>
<footer>Copyright Example</footer></body></html>"""


@pytest.mark.anyio
async def test_extraction_keeps_content_drops_chrome() -> None:
    doc = await extract_document(
        HTML,
        url="https://w.example/",
        content_type="text/html",
        max_parse_chars=100000,
        min_passage_chars=20,
        max_passage_chars=1200,
    )
    assert doc is not None
    assert "18%" in doc.text and "does not support Python 3.8" in doc.text and "$49" in doc.text
    assert "alert" not in doc.text and "Login" not in doc.text
    tables = [p.text for p in doc.passages if "| Plan |" in p.text]
    assert tables and "$49" in tables[0]  # header row kept with data
    assert any(p.text.startswith("Limits\n") for p in doc.passages)  # heading attached


def test_segment_splits_long_paragraphs_verbatim() -> None:
    para = " ".join(f"Sentence number {i} has some words." for i in range(60))
    parts = segment(para, min_chars=10, max_chars=200)
    assert len(parts) > 1 and all(len(p.text) <= 200 and p.text in para for p in parts)


def test_simhash_near_duplicates() -> None:
    a = "Quillon 4.2 was released on 3 June 2025 and reduces memory use by 18 percent overall " * 3
    b = a + " Syndicated."
    c = "A lemon cake needs flour sugar eggs and lemons baked for forty minutes at 180 degrees " * 3
    assert near_duplicate(simhash(a), simhash(b))
    assert hamming(simhash(a), simhash(c)) > 3


def test_coverage_slots_stemming_and_protection() -> None:
    p = "Quillon 4.2 was released on 3 June 2025. This release reduces peak memory use by 18%."
    assert fact_resolved_by("Quillon 4.2 release date", p)
    assert fact_resolved_by("memory reduction", p)
    assert not fact_resolved_by("Quillon 4.1 release date", p)  # protected version
    assert not fact_resolved_by("Brindle price", p)
    assert assess(["memory reduction", "Brindle price"], [p]) == (["memory reduction"], ["Brindle price"])


def test_compression_is_verbatim_and_preserves_numbers() -> None:
    src = (
        "Intro text about something else entirely. Quillon 4.2 cut memory by 18% on 3 June 2025. "
        "Weather was nice that day. It does not support Python 3.9."
    )
    out = compress_passage(src, ["quillon", "memory", "support", "python"], max_chars=500)
    assert out is not None and OMISSION in out
    assert "18%" in out and "3 June 2025" in out and "does not support Python 3.9" in out
    assert "Weather" not in out
    assert verify_integrity(out, src)


def test_integrity_rejects_altered_or_invented_content() -> None:
    src = "Price is $49 per month for 25 users."
    assert verify_integrity(src, src)
    assert not verify_integrity("Price is $59 per month for 25 users.", src)
    assert verify_integrity("Price is $49 per month", src)  # verbatim substring is fine
    assert not verify_integrity("Price is $49 per month for 250 users.", src)


def test_token_estimate_is_conservative() -> None:
    text = "The quick brown fox jumps over the lazy dog. " * 20
    assert estimate_tokens(text) >= len(text) / 4  # >= typical BPE count
