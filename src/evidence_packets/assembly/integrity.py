from __future__ import annotations

from typing import Any

from ..domain import PacketIntegrity
from ..serialization.packet_v030 import CANONICALIZATION_METHOD, canonical_hash_document
from ..util import canonical_json, sha256_bytes


def compute_packet_integrity(serialized_document: dict[str, Any]) -> PacketIntegrity:
    """Compute a reproducible content hash over a serialized packet document.

    Packet identity (``packet_id``, ``created_at``) and the ``integrity``
    block itself are excluded before hashing (see
    :func:`~evidence_packets.serialization.packet_v030.canonical_hash_document`),
    so re-assembling the same underlying evidence produces the same hash even
    though assembly-time metadata may differ.
    """
    hashable = canonical_hash_document(serialized_document)
    content_hash = sha256_bytes(canonical_json(hashable))
    return PacketIntegrity(
        canonicalization_method=CANONICALIZATION_METHOD,
        packet_content_hash=content_hash,
    )
