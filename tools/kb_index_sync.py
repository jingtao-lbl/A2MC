#!/usr/bin/env python
"""Bring a knowledge base's vector index in line with the chunks its inputs now produce, in proportion.

visibility: public
Author: Jing Tao with Claude on Perlmutter

WHY. An adapter knowledge base is patched in place as the model evolves, and each patch changes a few
wiki pages or seed entries. The index used to have two ways to follow: `add_documents`, which adds
only chunks with NEW IDs, so a chunk whose text changed is silently ignored and a chunk whose source
is gone stays forever; and a full re-embed, which rewrites every chunk for a change of a few. This
module is the third way, and the builders' default: compute every chunk from the inputs (no
embedding needed), compare with the index, and change only what differs.

  added         a chunk ID the index does not hold                    embedded
  text changed  the stored text differs                               re-embedded (upsert)
  meta changed  only the stored metadata differs                      updated, NOT re-embedded
  deleted       an ID the index holds that the inputs no longer make  removed
  unchanged     identical text and metadata                           untouched

The result holds the same IDs, texts and metadata as a full build of the same inputs, which
`tests/test_kb_index_sync.py` asserts. A wiki chunk's ID is its position on its page, so an edit that
inserts a paragraph re-embeds the later chunks of THAT page and no others.

ONE CHROMADB BEHAVIOUR THIS DEPENDS ON: `update` and `upsert` MERGE metadata (chromadb 1.4.1), so a
key a fresh build no longer writes would survive. Every key the stored metadata has and the new one
lacks is therefore sent as None, which deletes it.

The expected metadata is `rag.vector_store.chunk_metadata`, the function form of what
`FATESVectorStore.add_documents` writes.

Library only: the builders call `sync_index(collection, chunks)`.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from rag.vector_store import chunk_metadata  # noqa: E402


def _batches(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def sync_index(collection, chunks: list[dict], batch_size: int = 100) -> dict:
    """Make `collection` hold exactly `chunks`; return the counts of each kind of change."""
    want: dict = {}
    dup = 0
    for c in chunks:
        if c["chunk_id"] in want:
            dup += 1                         # add_documents keeps the first of a repeated ID
            continue
        want[c["chunk_id"]] = (c["content"], chunk_metadata(c))
    have = collection.get(include=["documents", "metadatas"])
    stored = {i: (d, m or {}) for i, d, m in zip(have["ids"], have["documents"], have["metadatas"])}

    added = [i for i in want if i not in stored]
    deleted = [i for i in stored if i not in want]
    text, meta = [], []
    for i in want:
        if i in stored:
            (doc, m), (old_doc, old_m) = want[i], stored[i]
            if doc != old_doc:
                text.append(i)
            elif m != old_m:
                meta.append(i)

    def payload(i):                          # the new metadata, with every stale key deleted
        m = dict(want[i][1])
        for k in stored.get(i, ("", {}))[1]:
            if k not in m:
                m[k] = None
        return m

    for b in _batches(added, batch_size):
        collection.add(ids=b, documents=[want[i][0] for i in b], metadatas=[want[i][1] for i in b])
    for b in _batches(text, batch_size):
        collection.upsert(ids=b, documents=[want[i][0] for i in b], metadatas=[payload(i) for i in b])
    for b in _batches(meta, batch_size):
        collection.update(ids=b, metadatas=[payload(i) for i in b])
    for b in _batches(deleted, batch_size):
        collection.delete(ids=b)

    counts = {"added": len(added), "text_changed": len(text), "metadata_changed": len(meta),
              "deleted": len(deleted), "unchanged": len(want) - len(added) - len(text) - len(meta),
              "duplicate_ids_skipped": dup}
    print("  index update: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in counts.items())
          + f"; the index now holds {collection.count()}")
    return counts
