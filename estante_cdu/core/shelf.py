"""Algoritmos de estante: conferência (LNDS) e organização do carrinho por seção."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple, Union

from .comparator import compare_call_numbers
from .models import ComparisonResult, ParsedCallNumber
from .parser import parse_call_number


@dataclass(frozen=True)
class MoveInstruction:
    """Instrução exata de movimentação de um livro fora do lugar na estante."""

    original_index: int
    target_index: int
    item: ParsedCallNumber
    left_neighbor: Optional[ParsedCallNumber]
    right_neighbor: Optional[ParsedCallNumber]
    left_anchor: Optional[ParsedCallNumber]
    right_anchor: Optional[ParsedCallNumber]
    reason_after_left: Optional[ComparisonResult]
    reason_before_right: Optional[ComparisonResult]

    def summary_text(self) -> str:
        if self.left_neighbor is None and self.right_neighbor is None:
            return "Único livro na prateleira."
        if self.left_neighbor is None:
            return f"Vai para o início da estante, antes de {self.right_neighbor.display}"
        if self.right_neighbor is None:
            return f"Vai para o final da estante, depois de {self.left_neighbor.display}"
        return f"Entra entre {self.left_neighbor.display} e {self.right_neighbor.display}"

    def to_dict(self) -> dict:
        return {
            "original_index": self.original_index,
            "target_index": self.target_index,
            "item": self.item.to_dict(),
            "left_neighbor": self.left_neighbor.to_dict() if self.left_neighbor else None,
            "right_neighbor": self.right_neighbor.to_dict() if self.right_neighbor else None,
            "left_anchor": self.left_anchor.to_dict() if self.left_anchor else None,
            "right_anchor": self.right_anchor.to_dict() if self.right_anchor else None,
            "reason_after_left": self.reason_after_left.to_dict() if self.reason_after_left else None,
            "reason_before_right": self.reason_before_right.to_dict() if self.reason_before_right else None,
            "summary": self.summary_text(),
        }


@dataclass(frozen=True)
class ShelfAuditResult:
    """Resultado da conferência de uma prateleira lida da esquerda para a direita."""

    total: int
    is_ordered: bool
    kept_indices: Tuple[int, ...]
    moved_indices: Tuple[int, ...]
    items: Tuple[ParsedCallNumber, ...]
    sorted_items: Tuple[ParsedCallNumber, ...]
    moves: Tuple[MoveInstruction, ...]

    def to_dict(self) -> dict:
        return {
            "total": self.total,
            "is_ordered": self.is_ordered,
            "kept_count": len(self.kept_indices),
            "moved_count": len(self.moved_indices),
            "kept_indices": list(self.kept_indices),
            "moved_indices": list(self.moved_indices),
            "items": [it.to_dict() for it in self.items],
            "sorted_items": [it.to_dict() for it in self.sorted_items],
            "moves": [m.to_dict() for m in self.moves],
        }


def compute_lnds_indices(keys: Sequence[str]) -> List[int]:
    """Calcula os índices de uma Maior Subsequência Não Decrescente (LNDS) em O(n log n)."""
    n = len(keys)
    if n == 0:
        return []

    tails_keys: List[str] = []
    tails_idx: List[int] = []
    prev: List[int] = [-1] * n

    for i, key in enumerate(keys):
        # bisect_right permite igualdade (não decrescente: <=)
        pos = bisect_right(tails_keys, key)
        if pos == len(tails_keys):
            tails_keys.append(key)
            tails_idx.append(i)
        else:
            tails_keys[pos] = key
            tails_idx[pos] = i
        if pos > 0:
            prev[i] = tails_idx[pos - 1]

    # Reconstrói a subsequência do último elemento para trás
    result: List[int] = []
    curr = tails_idx[-1]
    while curr != -1:
        result.append(curr)
        curr = prev[curr]
    result.reverse()
    return result


def audit_shelf(items_input: Sequence[Union[str, ParsedCallNumber]]) -> ShelfAuditResult:
    """Confere uma prateleira da esquerda para a direita e encontra o menor conjunto de livros a mover.

    Usa o complemento da maior subsequência não decrescente (LNDS), minimizando
    o trabalho físico de reorganização na estante.
    """
    items = [parse_call_number(x) if isinstance(x, str) else x for x in items_input]
    n = len(items)
    if n == 0:
        return ShelfAuditResult(
            total=0,
            is_ordered=True,
            kept_indices=(),
            moved_indices=(),
            items=(),
            sorted_items=(),
            moves=(),
        )

    keys = [it.sort_key for it in items]
    kept = compute_lnds_indices(keys)
    kept_set = set(kept)
    moved = [i for i in range(n) if i not in kept_set]

    # Ordenação final estável (preservando ordem relativa em empates)
    indexed_sorted = sorted(enumerate(items), key=lambda pair: (pair[1].sort_key, pair[0]))
    sorted_items = [pair[1] for pair in indexed_sorted]
    orig_to_target = {orig_i: target_i for target_i, (orig_i, _) in enumerate(indexed_sorted)}

    # Âncoras que permanecem paradas na prateleira (já estão em ordem não decrescente)
    kept_items = [items[i] for i in kept]
    kept_keys = [it.sort_key for it in kept_items]

    moves: List[MoveInstruction] = []
    # Ordena instruções na ordem de inserção na estante final (ou pela ordem original)
    for orig_i in moved:
        item = items[orig_i]
        target_i = orig_to_target[orig_i]
        left_neighbor = sorted_items[target_i - 1] if target_i > 0 else None
        right_neighbor = sorted_items[target_i + 1] if target_i + 1 < n else None

        # Posição entre as âncoras que ficam fixas na estante
        anchor_pos = bisect_right(kept_keys, item.sort_key)
        left_anchor = kept_items[anchor_pos - 1] if anchor_pos > 0 else None
        right_anchor = kept_items[anchor_pos] if anchor_pos < len(kept_items) else None

        reason_left = (
            compare_call_numbers(left_neighbor, item) if left_neighbor is not None else None
        )
        reason_right = (
            compare_call_numbers(item, right_neighbor) if right_neighbor is not None else None
        )

        moves.append(
            MoveInstruction(
                original_index=orig_i,
                target_index=target_i,
                item=item,
                left_neighbor=left_neighbor,
                right_neighbor=right_neighbor,
                left_anchor=left_anchor,
                right_anchor=right_anchor,
                reason_after_left=reason_left,
                reason_before_right=reason_right,
            )
        )

    return ShelfAuditResult(
        total=n,
        is_ordered=(len(moved) == 0),
        kept_indices=tuple(kept),
        moved_indices=tuple(moved),
        items=tuple(items),
        sorted_items=tuple(sorted_items),
        moves=tuple(moves),
    )


def sort_with_neighbor_reasons(
    items_input: Sequence[Union[str, ParsedCallNumber]],
) -> Tuple[List[ParsedCallNumber], List[ComparisonResult]]:
    """Ordena itens e calcula a explicação didática entre cada par consecutivo (i, i+1)."""
    parsed = [parse_call_number(x) if isinstance(x, str) else x for x in items_input]
    ordered = sorted(parsed, key=lambda it: it.sort_key)
    reasons = [
        compare_call_numbers(ordered[i], ordered[i + 1])
        for i in range(len(ordered) - 1)
    ]
    return ordered, reasons


def group_cart_by_section(
    items_input: Sequence[Union[str, ParsedCallNumber]],
) -> List[Dict]:
    """Agrupa e ordena um carrinho por seção/coleção (Acervo Geral primeiro, depois /R, CE, etc.)."""
    parsed = [parse_call_number(x) if isinstance(x, str) else x for x in items_input]
    ordered = sorted(parsed, key=lambda it: it.sort_key)

    sections: List[Dict] = []
    by_col: Dict[str, List[ParsedCallNumber]] = {}
    col_order: List[str] = []

    for item in ordered:
        col = item.collection.upper()
        if col not in by_col:
            by_col[col] = []
            col_order.append(col)
        by_col[col].append(item)

    for col in col_order:
        sec_items = by_col[col]
        reasons = [
            compare_call_numbers(sec_items[i], sec_items[i + 1]).to_dict()
            for i in range(len(sec_items) - 1)
        ]
        sections.append(
            {
                "collection": col,
                "section_label": sec_items[0].section_label,
                "count": len(sec_items),
                "items": [it.to_dict() for it in sec_items],
                "comparisons": reasons,
            }
        )

    return sections
