"""Serviço de busca por número de acervo (índice TSV offline + API pública Pergamum)
e arquitetura preparada para futura leitura de código de exemplar (REST autenticada).
"""

from __future__ import annotations

import bisect
import json
import os
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .comparator import compare_call_numbers
from .guides import get_shelf_guide
from .models import ParsedCallNumber
from .parser import parse_call_number


@dataclass(frozen=True)
class CatalogEntry:
    """Registro resumido do índice offline TSV gerado a partir do ISO 2709."""

    acervo: str
    chamada: str
    titulo: str
    autor: str
    sort_key: str
    avisos: str

    def to_parsed(self) -> ParsedCallNumber:
        return parse_call_number(
            self.chamada,
            acervo=self.acervo,
            title=self.titulo,
            author_name=self.autor,
        )

    def to_dict(self) -> dict:
        return {
            "acervo": self.acervo,
            "chamada": self.chamada,
            "titulo": self.titulo,
            "autor": self.autor,
            "sort_key": self.sort_key,
            "avisos": self.avisos,
        }


class TsvCatalogIndex:
    """Índice em memória carregado do TSV ordenado (busca O(1) por acervo e O(log N) por CDU)."""

    def __init__(self, tsv_path: Optional[str] = None) -> None:
        self.tsv_path = tsv_path
        self.entries: List[CatalogEntry] = []
        self.sort_keys: List[str] = []
        self.by_acervo: Dict[str, CatalogEntry] = {}
        self.loaded = False
        if tsv_path and os.path.exists(tsv_path):
            self.load(tsv_path)

    def load(self, tsv_path: str) -> int:
        entries: List[CatalogEntry] = []
        sort_keys: List[str] = []
        by_acervo: Dict[str, CatalogEntry] = {}

        with open(tsv_path, "r", encoding="utf-8") as f:
            header = f.readline()
            has_header = header.startswith("acervo\t")
            if not has_header and header.strip():
                self._consume_line(header, entries, sort_keys, by_acervo)
            for line in f:
                if line.strip():
                    self._consume_line(line, entries, sort_keys, by_acervo)

        # Garante ordenação por sort_key caso o arquivo não tenha sido pré-ordenado
        if len(sort_keys) > 1 and any(sort_keys[i] > sort_keys[i + 1] for i in range(len(sort_keys) - 1)):
            entries.sort(key=lambda e: (e.sort_key, e.acervo))
            sort_keys = [e.sort_key for e in entries]

        self.tsv_path = tsv_path
        self.entries = entries
        self.sort_keys = sort_keys
        self.by_acervo = by_acervo
        self.loaded = True
        return len(entries)

    @staticmethod
    def _consume_line(
        line: str,
        entries: List[CatalogEntry],
        sort_keys: List[str],
        by_acervo: Dict[str, CatalogEntry],
    ) -> None:
        parts = line.rstrip("\r\n").split("\t")
        if len(parts) < 2:
            return
        acervo = parts[0].strip()
        chamada = parts[1].strip()
        titulo = parts[2].strip() if len(parts) > 2 else ""
        autor = parts[3].strip() if len(parts) > 3 else ""
        if len(parts) > 4 and parts[4].strip():
            sk = parts[4].strip()
        else:
            sk = parse_call_number(chamada).sort_key
        avisos = parts[5].strip() if len(parts) > 5 else ""

        entry = CatalogEntry(
            acervo=acervo,
            chamada=chamada,
            titulo=titulo,
            autor=autor,
            sort_key=sk,
            avisos=avisos,
        )
        entries.append(entry)
        sort_keys.append(sk)
        if acervo:
            by_acervo[acervo] = entry

    def __len__(self) -> int:
        return len(self.entries)

    def get_by_acervo(self, acervo: str) -> Optional[CatalogEntry]:
        key = str(acervo).strip().lstrip("0") or str(acervo).strip()
        return self.by_acervo.get(str(acervo).strip()) or self.by_acervo.get(key)

    def find_insertion_context(
        self,
        call_number_input: str | ParsedCallNumber,
        *,
        radius: int = 3,
    ) -> dict:
        """Encontra a posição exata ('Onde este livro entra?') entre os livros reais da BU/UFSC."""
        target = (
            parse_call_number(call_number_input)
            if isinstance(call_number_input, str)
            else call_number_input
        )
        guide = get_shelf_guide(target.cdu_raw)

        if not self.entries:
            return {
                "target": target.to_dict(),
                "guide": guide,
                "catalog_size": 0,
                "position_index": 0,
                "left_books": [],
                "same_position_books": [],
                "right_books": [],
                "reason_from_left": None,
                "reason_to_right": None,
            }

        lo = bisect.bisect_left(self.sort_keys, target.sort_key)
        hi = bisect.bisect_right(self.sort_keys, target.sort_key)

        left_entries = self.entries[max(0, lo - radius) : lo]
        same_entries = self.entries[lo : min(hi, lo + 6)]
        right_entries = self.entries[hi : min(len(self.entries), hi + radius)]

        left_parsed = [e.to_parsed() for e in left_entries]
        same_parsed = [e.to_parsed() for e in same_entries]
        right_parsed = [e.to_parsed() for e in right_entries]

        reason_left = (
            compare_call_numbers(left_parsed[-1], target).to_dict()
            if left_parsed
            else None
        )
        reason_right = (
            compare_call_numbers(target, right_parsed[0]).to_dict()
            if right_parsed
            else None
        )

        return {
            "target": target.to_dict(),
            "guide": guide,
            "catalog_size": len(self.entries),
            "position_index": lo,
            "total_ties_in_catalog": hi - lo,
            "left_books": [p.to_dict() for p in left_parsed],
            "same_position_books": [p.to_dict() for p in same_parsed],
            "right_books": [p.to_dict() for p in right_parsed],
            "reason_from_left": reason_left,
            "reason_to_right": reason_right,
        }


class PergamumPublicClient:
    """Cliente da API pública (sem token) do Pergamum UFSC (executado no backend para contornar CORS)."""

    BASE_URL = "https://pergamum.ufsc.br/api/acervo/{acervo}/exemplary-data"

    def __init__(self, timeout: float = 8.0) -> None:
        self.timeout = timeout

    def fetch_acervo(self, acervo: str, cod_library: int = 1) -> Optional[dict]:
        """Consulta dados de exemplares e etiqueta pronta na API pública do Pergamum."""
        clean_id = str(acervo).strip()
        if not clean_id.isdigit():
            return None

        url = self.BASE_URL.format(acervo=clean_id)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "EstanteCDU-BU-UFSC/1.0",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            payload = json.loads(raw)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            return None

        data = payload.get("data") or {}
        libraries_raw = data.get("libraries") or []
        copy_groups = data.get("copies") or []
        if not libraries_raw and not copy_groups:
            return None

        # Seleciona a biblioteca pedida (padrão: Biblioteca Central = codLibrary 1), ou a primeira disponível
        chosen_group = None
        for grp in copy_groups:
            if int(grp.get("codLibrary") or 0) == int(cod_library):
                chosen_group = grp
                break
        if chosen_group is None and copy_groups:
            chosen_group = copy_groups[0]

        chosen_lib = None
        for lib in libraries_raw:
            if int(lib.get("codLibrary") or 0) == int(cod_library):
                chosen_lib = lib
                break
        if chosen_lib is None and libraries_raw:
            chosen_lib = libraries_raw[0]

        call_str = ""
        desc_library = ""
        resolved_cod_library = cod_library
        if chosen_group:
            call_str = (chosen_group.get("class") or "").strip()
            desc_library = (chosen_group.get("descLibrary") or "").strip()
            resolved_cod_library = int(chosen_group.get("codLibrary") or cod_library)
        elif chosen_lib:
            call_str = (chosen_lib.get("class") or "").strip()
            desc_library = (chosen_lib.get("descLibrary") or "").strip()
            resolved_cod_library = int(chosen_lib.get("codLibrary") or cod_library)

        copies_clean: List[dict] = []
        if chosen_group and isinstance(chosen_group.get("copies"), list):
            for cp in chosen_group["copies"]:
                copies_clean.append(
                    {
                        "cod_barras": str(cp.get("cod_barras") or "").strip(),
                        "cod_exemplar": str(cp.get("cod_exemplar") or "").strip(),
                        "volume": str(cp.get("volume") or "").strip(),
                        "tomo_exemplar": str(cp.get("tomo_exemplar") or "").strip(),
                        "num_exemplar": str(cp.get("num_exemplar") or "").strip(),
                        "desc_situacao": str(cp.get("desc_situacao") or "").strip(),
                        "desc_local_exemplar": str(cp.get("desc_local_exemplar") or "").strip(),
                        "classificacao": str(cp.get("classificacao") or call_str).strip(),
                    }
                )
            if not call_str and copies_clean:
                call_str = copies_clean[0]["classificacao"]

        libraries_summary = [
            {
                "codLibrary": int(lib.get("codLibrary") or 0),
                "descLibrary": str(lib.get("descLibrary") or "").strip(),
                "class": str(lib.get("class") or "").strip(),
            }
            for lib in (libraries_raw or copy_groups)
        ]

        return {
            "acervo": clean_id,
            "call_number": call_str,
            "cod_library": resolved_cod_library,
            "desc_library": desc_library,
            "libraries": libraries_summary,
            "copies": copies_clean,
            "source": "pergamum_api",
        }


# ---------------------------------------------------------------------------
# Arquitetura preparada para o futuro: código de barras do exemplar (adiado)
# ---------------------------------------------------------------------------


class ExemplaryBarcodeProvider(ABC):
    """Interface extensível para resolução futura de código de barras de exemplar (codExemplar).

    Não habilitada por padrão porque a API REST autenticada do Pergamum
    (``/pergamumweb_api/v1/acervo/consultaExemplar``) exige token institucional.
    """

    @abstractmethod
    def is_configured(self) -> bool:
        """Indica se as credenciais/tokens para consulta de exemplar estão configurados."""

    @abstractmethod
    def resolve_barcode(self, cod_exemplar: str, cod_biblioteca: int = 1) -> Optional[dict]:
        """Resolve um código de exemplar para (cod_acervo, classificacao, metadados)."""


class PergamumAuthenticatedBarcodeProvider(ExemplaryBarcodeProvider):
    """Stub arquitetural para a API REST v11.1.3 do Pergamum (consultaExemplar + buscaExemplares).

    Fluxo previsto quando houver token institucional:
    1. ``GET /v1/acervo/consultaExemplar?empresa={empresa}&codExemplar={cod}&codBiblioteca={bib}`` -> ``codAcervo``
    2. ``GET /v1/acervo/buscaExemplares?empresa={empresa}&codAcervo={codAcervo}`` -> lista com ``classificacao``
    """

    BASE_URL = "https://pergamum.ufsc.br/pergamumweb_api"

    def __init__(self, token: Optional[str] = None, empresa: int = 1) -> None:
        self.token = token or os.environ.get("PERGAMUM_API_TOKEN")
        self.empresa = empresa

    def is_configured(self) -> bool:
        return bool(self.token)

    def resolve_barcode(self, cod_exemplar: str, cod_biblioteca: int = 1) -> Optional[dict]:
        if not self.is_configured():
            raise NotImplementedError(
                "Consulta por código de barras do exemplar (codExemplar) adiada: "
                "configure PERGAMUM_API_TOKEN para usar a API REST autenticada do Pergamum."
            )
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": "EstanteCDU-BU-UFSC/1.0",
        }
        u1 = (
            f"{self.BASE_URL}/v1/acervo/consultaExemplar"
            f"?empresa={self.empresa}&codExemplar={cod_exemplar}&codBiblioteca={cod_biblioteca}"
        )
        req1 = urllib.request.Request(u1, headers=headers)
        with urllib.request.urlopen(req1, timeout=10) as r1:
            ex_data = json.loads(r1.read().decode("utf-8", errors="replace"))
        cod_acervo = str(ex_data.get("codAcervo") or "").strip()
        if not cod_acervo:
            return None

        u2 = f"{self.BASE_URL}/v1/acervo/buscaExemplares?empresa={self.empresa}&codAcervo={cod_acervo}"
        req2 = urllib.request.Request(u2, headers=headers)
        with urllib.request.urlopen(req2, timeout=10) as r2:
            copies_data = json.loads(r2.read().decode("utf-8", errors="replace"))
        return {
            "cod_exemplar": cod_exemplar,
            "cod_acervo": cod_acervo,
            "copies": copies_data,
        }


class CatalogLookupService:
    """Combina o índice offline TSV com consulta ao vivo na API pública do Pergamum."""

    def __init__(
        self,
        index: TsvCatalogIndex,
        pergamum_client: Optional[PergamumPublicClient] = None,
        barcode_provider: Optional[ExemplaryBarcodeProvider] = None,
    ) -> None:
        self.index = index
        self.pergamum = pergamum_client or PergamumPublicClient()
        self.barcode_provider = barcode_provider or PergamumAuthenticatedBarcodeProvider()

    def lookup_acervo(
        self,
        acervo: str,
        *,
        cod_library: int = 1,
        prefer_live: bool = False,
        allow_live_fallback: bool = True,
    ) -> dict:
        """Resolve um número de acervo para número de chamada parseado + metadados."""
        clean_id = str(acervo).strip()
        offline = self.index.get_by_acervo(clean_id)
        live_data = None

        if prefer_live or (offline is None and allow_live_fallback):
            live_data = self.pergamum.fetch_acervo(clean_id, cod_library=cod_library)

        if live_data and live_data.get("call_number"):
            call_str = live_data["call_number"]
            title = offline.titulo if offline else ""
            author_name = offline.autor if offline else ""
            parsed = parse_call_number(
                call_str,
                acervo=clean_id,
                title=title,
                author_name=author_name,
            )
            return {
                "found": True,
                "acervo": clean_id,
                "source": "pergamum_api" + ("+tsv" if offline else ""),
                "parsed": parsed.to_dict(),
                "guide": get_shelf_guide(parsed.cdu_raw),
                "desc_library": live_data.get("desc_library", ""),
                "cod_library": live_data.get("cod_library", cod_library),
                "libraries": live_data.get("libraries", []),
                "copies": live_data.get("copies", []),
            }

        if offline is not None:
            parsed = offline.to_parsed()
            return {
                "found": True,
                "acervo": offline.acervo,
                "source": "tsv_offline",
                "parsed": parsed.to_dict(),
                "guide": get_shelf_guide(parsed.cdu_raw),
                "desc_library": "Catálogo offline BU/UFSC",
                "cod_library": cod_library,
                "libraries": [],
                "copies": [],
            }

        return {
            "found": False,
            "acervo": clean_id,
            "source": "none",
            "error": (
                f"Acervo {clean_id} não encontrado no índice offline"
                + (" nem na API pública do Pergamum." if allow_live_fallback else ".")
            ),
        }
