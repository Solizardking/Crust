"""Domain-separated deterministic sorted binary Merkle tree and proof verifier.

Roots produced here are Crust index commitments — NOT Solana bank hashes or
consensus finality proofs.
"""
from __future__ import annotations

import bisect
import hashlib
import struct
from typing import Any

LEAF_DOMAIN = b"crust-das:v1:leaf:"
NODE_DOMAIN = b"crust-das:v1:node:"
EMPTY_DOMAIN = b"crust-das:v1:empty"
CHECKPOINT_DOMAIN = b"crust-das:v1:checkpoint:"


def hash_empty() -> bytes:
    return hashlib.sha256(EMPTY_DOMAIN).digest()


def hash_leaf(key: bytes, value: bytes) -> bytes:
    return hashlib.sha256(
        LEAF_DOMAIN
        + struct.pack("<I", len(key))
        + key
        + struct.pack("<I", len(value))
        + value
    ).digest()


def hash_node(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(NODE_DOMAIN + left + right).digest()


def compute_checkpoint_root(
    genesis_hash: str,
    schema_version: str,
    slot: int,
    primary_root: str,
    owner_index_root: str,
    mint_index_root: str,
    prev_checkpoint_root: str,
) -> str:
    h = hashlib.sha256()
    h.update(CHECKPOINT_DOMAIN)
    g = genesis_hash.encode("utf-8")
    sv = schema_version.encode("utf-8")
    h.update(struct.pack("<I", len(g)) + g)
    h.update(struct.pack("<I", len(sv)) + sv)
    h.update(struct.pack("<Q", slot))
    h.update(bytes.fromhex(primary_root))
    h.update(bytes.fromhex(owner_index_root))
    h.update(bytes.fromhex(mint_index_root))
    h.update(bytes.fromhex(prev_checkpoint_root))
    return h.hexdigest()


class SortedMerkleTree:
    """Deterministic binary Merkle tree over strictly increasing byte keys."""

    def __init__(self, items: list[tuple[bytes, bytes]]) -> None:
        sorted_items = sorted(items, key=lambda kv: kv[0])
        for i in range(1, len(sorted_items)):
            if sorted_items[i][0] == sorted_items[i - 1][0]:
                raise ValueError(f"duplicate key in SortedMerkleTree: {sorted_items[i][0]!r}")
        self.items: list[tuple[bytes, bytes]] = sorted_items
        self.keys: list[bytes] = [k for k, _ in sorted_items]
        self.levels: list[list[bytes]] = []
        if not sorted_items:
            self.root_bytes = hash_empty()
            return
        level = [hash_leaf(k, v) for k, v in sorted_items]
        self.levels.append(level)
        while len(level) > 1:
            nxt: list[bytes] = []
            for i in range(0, len(level), 2):
                left = level[i]
                right = level[i + 1] if i + 1 < len(level) else left
                nxt.append(hash_node(left, right))
            self.levels.append(nxt)
            level = nxt
        self.root_bytes = level[0]

    @property
    def root_hex(self) -> str:
        return self.root_bytes.hex()

    @property
    def size(self) -> int:
        return len(self.items)

    def inclusion_proof_at(self, index: int) -> dict[str, Any]:
        if index < 0 or index >= len(self.items):
            raise IndexError(f"leaf index out of range: {index}")
        key, val = self.items[index]
        path: list[dict[str, str]] = []
        idx = index
        for level in self.levels[:-1]:
            if idx % 2 == 0:
                sib = level[idx + 1] if idx + 1 < len(level) else level[idx]
                path.append({"side": "right", "hash": sib.hex()})
            else:
                sib = level[idx - 1]
                path.append({"side": "left", "hash": sib.hex()})
            idx //= 2
        return {
            "index": index,
            "tree_size": len(self.items),
            "key_hex": key.hex(),
            "value_hex": val.hex(),
            "leaf_hash": hash_leaf(key, val).hex(),
            "siblings": path,
        }

    def prove_membership(self, key: bytes) -> dict[str, Any]:
        idx = bisect.bisect_left(self.keys, key)
        if idx >= len(self.keys) or self.keys[idx] != key:
            raise KeyError(f"key not in tree: {key!r}")
        return {
            "kind": "membership",
            "root": self.root_hex,
            "tree_size": self.size,
            "inclusion": self.inclusion_proof_at(idx),
        }

    def prove_nonmembership(self, key: bytes) -> dict[str, Any]:
        idx = bisect.bisect_left(self.keys, key)
        if idx < len(self.keys) and self.keys[idx] == key:
            raise KeyError("cannot prove nonmembership for a present key")
        left_proof = self.inclusion_proof_at(idx - 1) if idx > 0 else None
        right_proof = self.inclusion_proof_at(idx) if idx < len(self.keys) else None
        return {
            "kind": "nonmembership",
            "root": self.root_hex,
            "tree_size": self.size,
            "target_key_hex": key.hex(),
            "left_neighbor": left_proof,
            "right_neighbor": right_proof,
        }

    def prove_prefix_range(
        self,
        prefix: bytes,
        start_index: int,
        count: int,
    ) -> dict[str, Any]:
        """Prove a contiguous page of keys matching prefix with left/right boundary neighbors."""
        lo = bisect.bisect_left(self.keys, prefix)
        hi = lo
        while hi < len(self.keys) and self.keys[hi].startswith(prefix):
            hi += 1
        total_matching = hi - lo
        page_lo = min(lo + start_index, hi)
        page_hi = min(page_lo + count, hi)

        inclusions = [self.inclusion_proof_at(i) for i in range(page_lo, page_hi)]
        prefix_left_boundary = self.inclusion_proof_at(lo - 1) if lo > 0 else None
        prefix_right_boundary = self.inclusion_proof_at(hi) if hi < len(self.keys) else None
        # When the range reaches the end of the tree, the last leaf shows that nothing comes after it.
        last_leaf = self.inclusion_proof_at(len(self.keys) - 1) if self.keys and hi == len(self.keys) else None

        return {
            "kind": "prefix_range",
            "root": self.root_hex,
            "tree_size": self.size,
            "prefix_hex": prefix.hex(),
            "prefix_lo_index": lo,
            "prefix_hi_index": hi,
            "total_matching": total_matching,
            "page_start_offset": start_index,
            "page_lo_index": page_lo,
            "page_hi_index": page_hi,
            "inclusions": inclusions,
            "prefix_left_boundary": prefix_left_boundary,
            "prefix_right_boundary": prefix_right_boundary,
            "last_leaf": last_leaf,
        }


def _is_index(value: Any) -> bool:
    return type(value) is int and 0 <= value < 2**63


def verify_inclusion(proof: dict[str, Any], expected_root_hex: str) -> tuple[bool, str]:
    """Check one leaf, its index and, for the last leaf, the size of the tree.

    The root does not commit to the size. It follows from the paths: a node is hashed with itself exactly
    when it is the last of a level with an odd count, and two different nodes never have the same hash,
    because keys are unique. So the path of leaf `tree_size - 1` fits no other size.
    """
    try:
        index = proof["index"]
        tree_size = proof["tree_size"]
        if not _is_index(index) or not _is_index(tree_size):
            return False, "index and tree_size must be non-negative integers"
        if index < 0 or tree_size <= 0 or index >= tree_size:
            return False, "invalid index or tree_size"
        key = bytes.fromhex(proof["key_hex"])
        val = bytes.fromhex(proof["value_hex"])
        cur = hash_leaf(key, val)
        if cur.hex() != proof["leaf_hash"]:
            return False, "leaf_hash mismatch"
        siblings = proof["siblings"]
        expected_height = 0
        s = tree_size
        while s > 1:
            expected_height += 1
            s = (s + 1) // 2
        if len(siblings) != expected_height:
            return False, f"unexpected sibling path length {len(siblings)} != {expected_height}"
        idx = index
        level_size = tree_size
        for step in siblings:
            sib = bytes.fromhex(step["hash"])
            if len(sib) != 32:
                return False, "sibling hash not 32 bytes"
            side = step["side"]
            alone = idx % 2 == 0 and idx + 1 == level_size
            if (sib == cur) != alone:
                return False, "path does not fit the claimed tree_size"
            level_size = (level_size + 1) // 2
            if idx % 2 == 0:
                if side != "right":
                    return False, "sibling side mismatch for even index"
                cur = hash_node(cur, sib)
            else:
                if side != "left":
                    return False, "sibling side mismatch for odd index"
                cur = hash_node(sib, cur)
            idx //= 2
        if cur.hex() != expected_root_hex:
            return False, f"computed root {cur.hex()} != expected {expected_root_hex}"
        return True, "ok"
    except Exception as exc:
        return False, f"malformed inclusion proof: {exc}"


def verify_membership(proof: dict[str, Any], expected_root_hex: str, expected_key: bytes) -> tuple[bool, str]:
    if proof.get("kind") != "membership":
        return False, "proof kind is not membership"
    if proof.get("root") != expected_root_hex:
        return False, "proof root does not match expected root"
    inc = proof.get("inclusion")
    if not isinstance(inc, dict):
        return False, "missing inclusion object"
    if inc.get("key_hex") != expected_key.hex():
        return False, "membership proof key does not match expected key"
    return verify_inclusion(inc, expected_root_hex)


def verify_nonmembership(proof: dict[str, Any], expected_root_hex: str, expected_key: bytes) -> tuple[bool, str]:
    if proof.get("kind") != "nonmembership":
        return False, "proof kind is not nonmembership"
    if proof.get("root") != expected_root_hex:
        return False, "proof root does not match expected root"
    if proof.get("target_key_hex") != expected_key.hex():
        return False, "nonmembership target key mismatch"
    tree_size = proof.get("tree_size")
    left = proof.get("left_neighbor")
    right = proof.get("right_neighbor")
    if _is_index(tree_size) and tree_size == 0:
        if left is not None or right is not None:
            return False, "empty tree must not have neighbors"
        if expected_root_hex != hash_empty().hex():
            return False, "empty tree root mismatch"
        return True, "ok"
    if not _is_index(tree_size):
        return False, "invalid tree_size"
    if left is None and right is None:
        return False, "non-empty tree nonmembership requires at least one boundary neighbor"
    if left is not None:
        ok, msg = verify_inclusion(left, expected_root_hex)
        if not ok:
            return False, f"left_neighbor invalid: {msg}"
        if left["tree_size"] != tree_size:
            return False, "left_neighbor tree_size mismatch"
        if bytes.fromhex(left["key_hex"]) >= expected_key:
            return False, "left_neighbor key >= target key"
    if right is not None:
        ok, msg = verify_inclusion(right, expected_root_hex)
        if not ok:
            return False, f"right_neighbor invalid: {msg}"
        if right["tree_size"] != tree_size:
            return False, "right_neighbor tree_size mismatch"
        if bytes.fromhex(right["key_hex"]) <= expected_key:
            return False, "right_neighbor key <= target key"
    if left is not None and right is not None:
        if left["index"] + 1 != right["index"]:
            return False, "left and right neighbors are not adjacent"
    elif left is not None:
        if left["index"] != tree_size - 1:
            return False, "left_neighbor is not the last leaf in the tree"
    elif right is not None:
        if right["index"] != 0:
            return False, "right_neighbor is not the first leaf in the tree"
    return True, "ok"


def verify_prefix_range(
    proof: dict[str, Any],
    expected_root_hex: str,
    expected_prefix: bytes,
    expected_start_offset: int,
    expected_limit: int,
) -> tuple[bool, str]:
    if proof.get("kind") != "prefix_range":
        return False, "proof kind is not prefix_range"
    if proof.get("root") != expected_root_hex:
        return False, "proof root mismatch"
    if proof.get("prefix_hex") != expected_prefix.hex():
        return False, "prefix mismatch"
    tree_size = proof.get("tree_size")
    lo = proof.get("prefix_lo_index")
    hi = proof.get("prefix_hi_index")
    page_lo = proof.get("page_lo_index")
    page_hi = proof.get("page_hi_index")
    total_matching = proof.get("total_matching")
    inclusions = proof.get("inclusions")
    if not all(_is_index(x) for x in (tree_size, lo, hi, page_lo, page_hi, total_matching, expected_start_offset, expected_limit)):
        return False, "range indices must be non-negative integers"
    if not isinstance(inclusions, list):
        return False, "inclusions must be list"
    if tree_size == 0:
        if expected_root_hex != hash_empty().hex():
            return False, "empty tree root mismatch"
        if lo != 0 or hi != 0 or total_matching != 0 or len(inclusions) != 0:
            return False, "invalid empty tree range metadata"
        return True, "ok"
    if not (0 <= lo <= hi <= tree_size) or total_matching != (hi - lo):
        return False, "invalid prefix [lo, hi] bounds"
    expected_page_lo = min(lo + expected_start_offset, hi)
    expected_page_hi = min(expected_page_lo + expected_limit, hi)
    if page_lo != expected_page_lo or page_hi != expected_page_hi:
        return False, f"page bounds mismatch: got [{page_lo},{page_hi}] expected [{expected_page_lo},{expected_page_hi}]"
    if len(inclusions) != (page_hi - page_lo):
        return False, "inclusion count does not match page bounds"

    prev_key: bytes | None = None
    for offset, inc in enumerate(inclusions):
        ok, msg = verify_inclusion(inc, expected_root_hex)
        if not ok:
            return False, f"page inclusion[{offset}] invalid: {msg}"
        if inc["tree_size"] != tree_size or inc["index"] != page_lo + offset:
            return False, f"page inclusion[{offset}] index/size mismatch"
        k = bytes.fromhex(inc["key_hex"])
        if not k.startswith(expected_prefix):
            return False, f"page inclusion[{offset}] key does not match prefix"
        if prev_key is not None and k <= prev_key:
            return False, "page inclusions not strictly ascending"
        prev_key = k

    left_b = proof.get("prefix_left_boundary")
    if lo == 0:
        if left_b is not None:
            return False, "unexpected prefix_left_boundary when lo == 0"
    else:
        if left_b is None:
            return False, "missing prefix_left_boundary when lo > 0"
        ok, msg = verify_inclusion(left_b, expected_root_hex)
        if not ok:
            return False, f"prefix_left_boundary invalid: {msg}"
        if left_b["index"] != lo - 1 or left_b["tree_size"] != tree_size:
            return False, "prefix_left_boundary index mismatch"
        lk = bytes.fromhex(left_b["key_hex"])
        if lk.startswith(expected_prefix) or lk >= expected_prefix:
            return False, "prefix_left_boundary key is not strictly before prefix"

    right_b = proof.get("prefix_right_boundary")
    if hi == tree_size:
        if right_b is not None:
            return False, "unexpected prefix_right_boundary when hi == tree_size"
        last = proof.get("last_leaf")
        if not isinstance(last, dict):
            return False, "missing last_leaf when hi == tree_size"
        ok, msg = verify_inclusion(last, expected_root_hex)
        if not ok:
            return False, f"last_leaf invalid: {msg}"
        if last["index"] != tree_size - 1 or last["tree_size"] != tree_size:
            return False, "last_leaf is not the last leaf of the tree"
        if lo < hi and not bytes.fromhex(last["key_hex"]).startswith(expected_prefix):
            return False, "last_leaf does not match the prefix"
    else:
        if right_b is None:
            return False, "missing prefix_right_boundary when hi < tree_size"
        ok, msg = verify_inclusion(right_b, expected_root_hex)
        if not ok:
            return False, f"prefix_right_boundary invalid: {msg}"
        if right_b["index"] != hi or right_b["tree_size"] != tree_size:
            return False, "prefix_right_boundary index mismatch"
        rk = bytes.fromhex(right_b["key_hex"])
        if rk.startswith(expected_prefix) or rk <= expected_prefix:
            return False, "prefix_right_boundary key is not strictly after prefix"

    return True, "ok"
