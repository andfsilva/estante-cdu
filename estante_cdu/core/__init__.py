"""Núcleo puro de ordenação, explicação e conferência de estantes CDU."""

from .comparator import (
    RULE_LABELS,
    compare_call_numbers,
    sort_call_numbers,
    sort_with_comparator,
)
from .guides import MAIN_CLASSES, get_shelf_guide
from .models import (
    AuthorMark,
    ComparisonResult,
    FacetSpan,
    ParsedCallNumber,
    TOKEN_KIND_LABELS,
    TOKEN_KIND_SHORT,
    Token,
    TokenKind,
)
from .parser import parse_call_number, parse_marc_090
from .shelf import (
    MoveInstruction,
    ShelfAuditResult,
    audit_shelf,
    compute_lnds_indices,
    group_cart_by_section,
    sort_with_neighbor_reasons,
)
from .sort_key import encode_tokens, make_sort_key
from .tokenizer import normalize_text, tokenize_cdu

__all__ = [
    "AuthorMark",
    "ComparisonResult",
    "FacetSpan",
    "MAIN_CLASSES",
    "MoveInstruction",
    "ParsedCallNumber",
    "RULE_LABELS",
    "ShelfAuditResult",
    "TOKEN_KIND_LABELS",
    "TOKEN_KIND_SHORT",
    "Token",
    "TokenKind",
    "audit_shelf",
    "compare_call_numbers",
    "compute_lnds_indices",
    "encode_tokens",
    "get_shelf_guide",
    "group_cart_by_section",
    "make_sort_key",
    "normalize_text",
    "parse_call_number",
    "parse_marc_090",
    "sort_call_numbers",
    "sort_with_comparator",
    "sort_with_neighbor_reasons",
    "tokenize_cdu",
]
