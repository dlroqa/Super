# ADR-0004: Extractive-only compression and conservative token estimates

Kind: implementation detail. Status: accepted (2026-12-05).

- Compression keeps a subsequence of verbatim sentences that mention query terms, joined by an explicit
  `" [...] "` omission marker, and sets `compressed: true`. No paraphrase, so numbers, dates, names,
  versions, currency, units, negations, qualifiers and quotations inside kept sentences are preserved.
- `verify_integrity` checks every segment occurs verbatim in the source text and that no numeral
  appears that is absent from the source. Failing passages are omitted and the omission is disclosed.
- Token counts use `ceil(utf8_bytes / 3)` over the **entire** serialized packet, which over-estimates
  typical BPE tokenizers (about 4 characters per token for English). The packet states this. A final
  bounded loop drops the lowest-ranked evidence until the whole result fits the allowance.
