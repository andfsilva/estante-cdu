"""Controladores HTTP independentes de framework (100% stdlib Python).

Usados tanto pelo backend Flask (`app.py`) quanto pelo servidor HTTP embutido
sem dependências externas (`stdlib_server.py`), garantindo comportamento idêntico
no Windows, Linux e macOS.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

from ..core.comparator import compare_call_numbers
from ..core.guides import get_shelf_guide
from ..core.lookup import CatalogLookupService, PergamumPublicClient, TsvCatalogIndex
from ..core.models import ParsedCallNumber, TOKEN_KIND_LABELS, TOKEN_KIND_SHORT, TokenKind
from ..core.parser import parse_call_number
from ..core.pedagogy import LESSONS, REFERENCES_ABNT, generate_exercise
from ..core.shelf import audit_shelf, group_cart_by_section, sort_with_neighbor_reasons


_LADDER_EXAMPLES = {
    TokenKind.PLUS: "002+02",
    TokenKind.SLASH: "002/005",
    TokenKind.END: "002",
    TokenKind.COLON: "37:321",
    TokenKind.DOUBLE_COLON: "37::007",
    TokenKind.BRACKET: "622[669]",
    TokenKind.LANG: "002=690",
    TokenKind.FORM: "37(091)",
    TokenKind.PLACE: "37(81)",
    TokenKind.RACE: "37(=82)",
    TokenKind.TIME: '002"19"',
    TokenKind.ASTERISK: "622*F",
    TokenKind.ALPHA: "37MARX",
    TokenKind.HYPHEN: "37-053.2",
    TokenKind.POINT_ZERO: "37.01",
    TokenKind.APOSTROPHE: "622'1",
    TokenKind.DIGIT: "378",
}


def resolve_static_dir() -> str:
    """Resolve o diretório de arquivos estáticos (execução normal ou PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        meipass_static = os.path.join(sys._MEIPASS, "estante_cdu", "web", "static")
        if os.path.isdir(meipass_static):
            return meipass_static
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def resolve_default_tsv_path() -> str:
    """Encontra data/acervo_index.tsv ao lado do executável/script ou na raiz do projeto."""
    candidates: List[str] = []
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates.append(os.path.join(exe_dir, "data", "acervo_index.tsv"))
        candidates.append(os.path.join(exe_dir, "acervo_index.tsv"))
        if hasattr(sys, "_MEIPASS"):
            candidates.append(os.path.join(sys._MEIPASS, "data", "acervo_index.tsv"))
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    candidates.append(os.path.join(project_root, "data", "acervo_index.tsv"))
    candidates.append(os.path.join(os.getcwd(), "data", "acervo_index.tsv"))
    for cand in candidates:
        if os.path.exists(cand):
            return cand
    return candidates[0]


def clean_lines(raw_items: Any) -> List[str]:
    if isinstance(raw_items, str):
        lines = raw_items.splitlines()
    elif isinstance(raw_items, list):
        lines = [str(x) for x in raw_items]
    else:
        return []
    return [ln.strip() for ln in lines if ln and ln.strip()]


def enrich_item_dict(parsed: ParsedCallNumber, extra: Optional[dict] = None) -> dict:
    d = parsed.to_dict()
    d["guide"] = get_shelf_guide(parsed.cdu_raw)
    if extra:
        d.update(extra)
    return d


class EstanteHandlers:
    """Implementação pura dos endpoints JSON da Estante CDU (retorna (dict, status_code))."""

    def __init__(
        self,
        *,
        tsv_path: Optional[str] = None,
        pergamum_client: Optional[PergamumPublicClient] = None,
        load_index: bool = True,
    ) -> None:
        effective_tsv = resolve_default_tsv_path() if tsv_path is None else tsv_path
        self.index = TsvCatalogIndex(
            effective_tsv if (load_index and effective_tsv and os.path.exists(effective_tsv)) else None
        )
        self.lookup = CatalogLookupService(index=self.index, pergamum_client=pergamum_client)

    def health(self) -> Tuple[dict, int]:
        return {
            "status": "ok",
            "catalog_loaded": self.index.loaded,
            "catalog_size": len(self.index),
            "barcode_exemplar_configured": self.lookup.barcode_provider.is_configured(),
        }, 200

    def ladder(self) -> Tuple[dict, int]:
        return {
            "ladder": [
                {
                    "rank": int(k),
                    "kind": k.name,
                    "short": TOKEN_KIND_SHORT[k],
                    "label": TOKEN_KIND_LABELS[k],
                    "example": _LADDER_EXAMPLES[k],
                }
                for k in TokenKind
            ]
        }, 200

    def sort(self, body: dict) -> Tuple[dict, int]:
        lines = clean_lines(body.get("items") or body.get("text") or [])
        if not lines:
            return {"items": [], "comparisons": [], "sections": []}, 200

        ordered, reasons = sort_with_neighbor_reasons(lines)
        sections = group_cart_by_section(ordered)
        for sec in sections:
            for item in sec["items"]:
                item["guide"] = get_shelf_guide(item["cdu_raw"])

        return {
            "count": len(ordered),
            "items": [enrich_item_dict(p) for p in ordered],
            "comparisons": [r.to_dict() for r in reasons],
            "sections": sections,
            "warnings_count": sum(1 for p in ordered if p.has_warnings),
        }, 200

    def compare(self, body: dict) -> Tuple[dict, int]:
        a_str = str(body.get("a") or "").strip()
        b_str = str(body.get("b") or "").strip()
        if not a_str or not b_str:
            return {"error": "Informe os dois números de chamada (a e b)."}, 400

        pa = parse_call_number(a_str)
        pb = parse_call_number(b_str)
        cmp_res = compare_call_numbers(pa, pb)
        return {
            "a": enrich_item_dict(pa),
            "b": enrich_item_dict(pb),
            "comparison": cmp_res.to_dict(),
        }, 200

    def where(self, body: dict) -> Tuple[dict, int]:
        call_str = str(body.get("call_number") or "").strip()
        if not call_str:
            return {"error": "Informe um número de chamada."}, 400
        radius = max(1, min(8, int(body.get("radius") or 3)))
        return self.index.find_insertion_context(call_str, radius=radius), 200

    def acervo_lookup(self, body: dict) -> Tuple[dict, int]:
        raw_entries = clean_lines(body.get("acervos") or body.get("text") or [])
        cod_library = int(body.get("cod_library") or 1)
        prefer_live = bool(body.get("prefer_live", False))
        allow_live = bool(body.get("allow_live_fallback", True))

        results = []
        for token in raw_entries:
            for piece in re.split(r"[\s,;]+", token):
                piece = piece.strip()
                if not piece:
                    continue
                results.append(
                    self.lookup.lookup_acervo(
                        piece,
                        cod_library=cod_library,
                        prefer_live=prefer_live,
                        allow_live_fallback=allow_live,
                    )
                )
        return {"results": results}, 200

    def _resolve_mixed_entries(
        self,
        raw_lines: List[str],
        *,
        input_type: str = "auto",
        cod_library: int = 1,
        prefer_live: bool = False,
        allow_live: bool = True,
    ):
        resolved_parsed: List[ParsedCallNumber] = []
        meta_by_idx: Dict[int, dict] = {}
        not_found: List[dict] = []

        expanded: List[str] = []
        for line in raw_lines:
            if input_type == "acervo" or (input_type == "auto" and re.fullmatch(r"[\d\s,;]+", line)):
                for piece in re.split(r"[\s,;]+", line):
                    if piece.strip():
                        expanded.append(piece.strip())
            else:
                expanded.append(line.strip())

        for entry in expanded:
            is_acervo = input_type == "acervo" or (input_type == "auto" and entry.isdigit())
            if is_acervo:
                res = self.lookup.lookup_acervo(
                    entry,
                    cod_library=cod_library,
                    prefer_live=prefer_live,
                    allow_live_fallback=allow_live,
                )
                if not res["found"]:
                    not_found.append(res)
                    continue
                pd = res["parsed"]
                cn = parse_call_number(
                    pd["raw"],
                    acervo=res["acervo"],
                    title=pd.get("title", ""),
                    author_name=pd.get("author_name", ""),
                )
                meta_by_idx[len(resolved_parsed)] = {
                    "source": res["source"],
                    "desc_library": res.get("desc_library", ""),
                    "copies": res.get("copies", []),
                    "libraries": res.get("libraries", []),
                }
                resolved_parsed.append(cn)
            else:
                cn = parse_call_number(entry)
                meta_by_idx[len(resolved_parsed)] = {"source": "manual"}
                resolved_parsed.append(cn)

        return resolved_parsed, meta_by_idx, not_found

    def cart(self, body: dict) -> Tuple[dict, int]:
        lines = clean_lines(body.get("entries") or body.get("text") or [])
        input_type = str(body.get("input_type") or "auto")
        cod_library = int(body.get("cod_library") or 1)
        prefer_live = bool(body.get("prefer_live", False))
        allow_live = bool(body.get("allow_live_fallback", True))

        resolved, meta_by_idx, not_found = self._resolve_mixed_entries(
            lines,
            input_type=input_type,
            cod_library=cod_library,
            prefer_live=prefer_live,
            allow_live=allow_live,
        )
        tagged = [(cn, meta_by_idx.get(i, {}), i) for i, cn in enumerate(resolved)]
        tagged.sort(key=lambda t: (t[0].sort_key, t[2]))

        sections_map: Dict[str, list] = {}
        sec_order: List[str] = []
        for cn, meta, orig_i in tagged:
            col = cn.collection.upper()
            if col not in sections_map:
                sections_map[col] = []
                sec_order.append(col)
            sections_map[col].append((cn, meta, orig_i))

        sections = []
        for col in sec_order:
            group = sections_map[col]
            items_out = [enrich_item_dict(cn, {**meta, "input_index": orig_i}) for cn, meta, orig_i in group]
            comps = [
                compare_call_numbers(group[i][0], group[i + 1][0]).to_dict()
                for i in range(len(group) - 1)
            ]
            sections.append({
                "collection": col,
                "section_label": group[0][0].section_label,
                "count": len(group),
                "items": items_out,
                "comparisons": comps,
            })

        return {
            "total": len(resolved),
            "sections": sections,
            "not_found": not_found,
        }, 200

    def audit(self, body: dict) -> Tuple[dict, int]:
        lines = clean_lines(body.get("entries") or body.get("text") or [])
        input_type = str(body.get("input_type") or "auto")
        cod_library = int(body.get("cod_library") or 1)
        prefer_live = bool(body.get("prefer_live", False))
        allow_live = bool(body.get("allow_live_fallback", True))

        resolved, meta_by_idx, not_found = self._resolve_mixed_entries(
            lines,
            input_type=input_type,
            cod_library=cod_library,
            prefer_live=prefer_live,
            allow_live=allow_live,
        )
        audit_res = audit_shelf(resolved)
        audit_dict = audit_res.to_dict()
        for idx, item_d in enumerate(audit_dict["items"]):
            item_d["guide"] = get_shelf_guide(item_d["cdu_raw"])
            item_d.update(meta_by_idx.get(idx, {}))
        for item_d in audit_dict["sorted_items"]:
            item_d["guide"] = get_shelf_guide(item_d["cdu_raw"])
        audit_dict["not_found"] = not_found
        return audit_dict, 200

    def lessons(self) -> Tuple[dict, int]:
        enriched = []
        for lesson in LESSONS:
            copy = dict(lesson)
            if "examples" in lesson:
                parsed_ex = [parse_call_number(x) for x in lesson["examples"]]
                copy["examples_parsed"] = [enrich_item_dict(p) for p in parsed_ex]
                copy["examples_comparisons"] = [
                    compare_call_numbers(parsed_ex[i], parsed_ex[i + 1]).to_dict()
                    for i in range(len(parsed_ex) - 1)
                ]
            if "machado_real" in lesson:
                copy["machado_parsed"] = [
                    enrich_item_dict(parse_call_number(m["call"], title=m["title"]))
                    for m in lesson["machado_real"]
                ]
            enriched.append(copy)
        return {"lessons": enriched}, 200

    def references(self) -> Tuple[dict, int]:
        return REFERENCES_ABNT, 200

    def exercises_generate(
        self,
        mode: str = "which_first",
        level: int = 1,
        seed: Optional[int] = None,
    ) -> Tuple[dict, int]:
        try:
            ex = generate_exercise(mode=mode, level=level, seed=seed)
        except ValueError as exc:
            return {"error": str(exc)}, 400
        return ex, 200

    def exercises_check_cart(self, body: dict) -> Tuple[dict, int]:
        user_order = clean_lines(body.get("user_order") or [])
        parsed = [parse_call_number(x) for x in user_order]
        expected, exp_reasons = sort_with_neighbor_reasons(parsed)
        inversions = []
        rules_hit = []
        for i in range(len(parsed) - 1):
            c = compare_call_numbers(parsed[i], parsed[i + 1])
            rules_hit.append(c.rule)
            if c.order > 0:
                inversions.append({
                    "index": i,
                    "a": parsed[i].to_dict(),
                    "b": parsed[i + 1].to_dict(),
                    "comparison": c.to_dict(),
                })
        return {
            "correct": len(inversions) == 0,
            "inversions": inversions,
            "expected": [enrich_item_dict(p) for p in expected],
            "expected_comparisons": [r.to_dict() for r in exp_reasons],
            "rules_tested": list(dict.fromkeys(rules_hit)),
        }, 200
