"""Testes do leitor ISO 2709, índice TSV offline, busca 'Onde este livro entra?' e cliente Pergamum."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from unittest.mock import patch

from estante_cdu.core.lookup import (
    CatalogLookupService,
    PergamumAuthenticatedBarcodeProvider,
    PergamumPublicClient,
    TsvCatalogIndex,
)
from estante_cdu.core.marc import iter_marc_books


def _make_iso2709_record(c001: str, fields_spec: list[tuple[str, list[tuple[str, str]]]]) -> bytes:
    """Constrói um registro ISO 2709 binário válido em UTF-8 para testes unitários."""
    dir_entries = []
    data_chunks = []
    offset = 0

    f001_bytes = c001.encode("utf-8") + b"\x1e"
    dir_entries.append(f"001{len(f001_bytes):04d}{offset:05d}".encode("ascii"))
    data_chunks.append(f001_bytes)
    offset += len(f001_bytes)

    for tag, subfields in fields_spec:
        body = b"  " + b"".join(b"\x1f" + code.encode("ascii") + val.encode("utf-8") for code, val in subfields) + b"\x1e"
        dir_entries.append(f"{tag}{len(body):04d}{offset:05d}".encode("ascii"))
        data_chunks.append(body)
        offset += len(body)

    directory = b"".join(dir_entries) + b"\x1e"
    base_addr = 24 + len(directory)
    payload = b"".join(data_chunks) + b"\x1d"
    total_len = base_addr + len(payload)
    leader = f"{total_len:05d}nam a22{base_addr:05d}   4500".encode("ascii")
    return leader + directory + payload


class TestMarcAndLookup(unittest.TestCase):
    def test_streaming_iso2709_filters_and_malformed(self) -> None:
        stream = io.BytesIO(
            _make_iso2709_record("325467", [("090", [("a", "070.19"), ("b", "M435j")]), ("245", [("a", "Jornalismo, fonte e opinião /")])])
            + _make_iso2709_record("999001", [("090", [("a", "CETD UFSC 123")]), ("245", [("a", "Tese excluída")])])
            + _make_iso2709_record("999002", [("090", [("a", "050"), ("b", "Periódico")]), ("245", [("a", "Revista excluída")])])
            + _make_iso2709_record("11456", [("090", [("a", "869.0((81)-821"), ("b", "B238i")]), ("245", [("a", "Obra malformada preservada")])])
        )
        stats: dict[str, int] = {}
        recs = list(iter_marc_books(stream, stats=stats))
        self.assertEqual(len(recs), 2)
        self.assertEqual(recs[0].acervo, "325467")
        self.assertEqual(recs[0].call_number.display, "070.19 M435j")
        self.assertEqual(recs[1].acervo, "11456")
        self.assertTrue(recs[1].call_number.has_warnings)
        self.assertEqual(stats["excluded_prefixo_nao_cdu"], 1)
        self.assertEqual(stats["excluded_periodico"], 1)

    def test_tsv_index_and_where_insertion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tsv_path = os.path.join(tmp, "sample.tsv")
            with open(tsv_path, "w", encoding="utf-8") as f:
                f.write("acervo\tchamada\ttitulo\tautor\tsort_key\tavisos\n")
                f.write("10\t37(091) M753h\tHistória da educação\tMonroe\t\t\n")
                f.write("20\t37(81) T266e\tEducação no Brasil\tTeixeira\t\t\n")
                f.write("30\t37-053.2 N411s\tSociologia da infância\tNogueira\t\t\n")

            idx = TsvCatalogIndex(tsv_path)
            self.assertEqual(len(idx), 3)
            self.assertEqual(idx.get_by_acervo("20").chamada, "37(81) T266e")

            ctx = idx.find_insertion_context("37(816.4) S725s")
            self.assertEqual(ctx["left_books"][-1]["display"], "37(81) T266e")
            self.assertEqual(ctx["right_books"][0]["display"], "37-053.2 N411s")
            self.assertEqual(ctx["reason_from_left"]["order"], -1)
            self.assertEqual(ctx["reason_to_right"]["order"], -1)

    def test_lookup_service_offline_and_live_fallback_and_deferred_barcode(self) -> None:
        idx = TsvCatalogIndex()
        client = PergamumPublicClient()
        service = CatalogLookupService(idx, client)

        fake_live = {
            "acervo": "267587",
            "call_number": "517.1 S849c 6.ed.",
            "cod_library": 1,
            "desc_library": "Biblioteca Central",
            "libraries": [{"codLibrary": 1, "descLibrary": "Biblioteca Central", "class": "517.1 S849c 6.ed."}],
            "copies": [{"cod_barras": "973707601", "volume": "V. 1", "desc_situacao": "Normal"}],
            "source": "pergamum_api",
        }
        with patch.object(client, "fetch_acervo", return_value=fake_live):
            res = service.lookup_acervo("267587", prefer_live=True)
            self.assertTrue(res["found"])
            self.assertEqual(res["parsed"]["display"], "517.1 S849c 6.ed.")
            self.assertEqual(res["parsed"]["edition"], 6)

        # Código de exemplar adiado deve levantar NotImplementedError explícito sem token
        bp = PergamumAuthenticatedBarcodeProvider(token=None)
        self.assertFalse(bp.is_configured())
        with self.assertRaises(NotImplementedError):
            bp.resolve_barcode("973707601")

    def test_real_generated_tsv_index_if_present(self) -> None:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        tsv_path = os.path.join(root, "data", "acervo_index.tsv")
        if not os.path.exists(tsv_path):
            self.skipTest("Índice TSV completo não presente")
        idx = TsvCatalogIndex(tsv_path)
        self.assertGreater(len(idx), 200000)
        e1 = idx.get_by_acervo("325467")
        self.assertIsNotNone(e1)
        self.assertEqual(e1.chamada, "070.19 M435j")
        e2 = idx.get_by_acervo("267587")
        self.assertIsNotNone(e2)
        self.assertEqual(e2.chamada, "517.1 S849c 6.ed.")

        # Testar "Onde este livro entra?" para uma notação inédita que nunca existiu no acervo!
        ctx = idx.find_insertion_context('37.015.3(816.4)"2026" Z999z')
        self.assertGreater(len(ctx["left_books"]), 0)
        self.assertGreater(len(ctx["right_books"]), 0)
        self.assertEqual(ctx["reason_from_left"]["order"], -1)
        self.assertEqual(ctx["reason_to_right"]["order"], -1)


if __name__ == "__main__":
    unittest.main()
