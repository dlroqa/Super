# ADR-0005: Evidence contract kept exact

Kind: implementation detail. Status: accepted (2026-12-05).

The packet fields are exactly those listed in MASTER_SPECIFICATION "Evidence contract". To retain
syndication lineage without adding fields, duplicate/syndicated copies are disclosed in `limitations`
(for example "Duplicates/syndication: <url> copies s1"). The `objective` echo is shortened to 512
characters (with a disclosure) because echoing the host's own 8 KB objective would consume its context
for no information gain. `content_hash` is `null` for snippet-only sources, since no document text was
retrieved (no invented metadata). Diagnostics such as query decisions stay in server logs, outside the
model context.
