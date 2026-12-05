from dre.evidence.coverage import assess, fact_resolved_by
from dre.evidence.dedup import hamming, near_duplicate, passage_jaccard, simhash
from dre.evidence.extraction import ExtractedDocument, Passage, extract_document, passage_hash, segment

__all__ = [
    "ExtractedDocument",
    "Passage",
    "assess",
    "extract_document",
    "fact_resolved_by",
    "hamming",
    "near_duplicate",
    "passage_hash",
    "passage_jaccard",
    "segment",
    "simhash",
]
