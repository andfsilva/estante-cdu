"""Testes de integração de todos os endpoints REST da aplicação Flask."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
import urllib.request
from unittest.mock import patch

from estante_cdu.core.lookup import PergamumPublicClient
from estante_cdu.web.stdlib_server import create_stdlib_server

try:
    from estante_cdu.web.app import create_app
    HAS_FLASK = True
except ImportError:
    create_app = None  # type: ignore[assignment]
    HAS_FLASK = False


@unittest.skipUnless(HAS_FLASK, "Flask é opcional e não está instalado neste ambiente")
class TestWebAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        tsv = os.path.join(self.tmp.name, "mini.tsv")
        with open(tsv, "w", encoding="utf-8") as f:
            f.write("acervo\tchamada\ttitulo\tautor\tsort_key\tavisos\n")
            f.write("325467\t070.19 M435j\tJornalismo, fonte e opinião\tMattos, Sérgio\t\t\n")
            f.write("267587\t517.1 S849c 6.ed.\tCálculo\tStewart, James\t\t\n")
            f.write("181294\t869.0(81)-31 R175v 84.ed.\tVidas secas\tRamos, Graciliano\t\t\n")
            f.write("11456\t869.0((81)-821 B238i\tObra com aviso\tAutor\t\tParêntese duplicado\n")

        self.pergamum = PergamumPublicClient()
        self.app = create_app(tsv_path=tsv, pergamum_client=self.pergamum, load_index=True)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_index_and_health(self) -> None:
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Estante CDU", r.data)

        h = self.client.get("/api/health").get_json()
        self.assertEqual(h["status"], "ok")
        self.assertTrue(h["catalog_loaded"])
        self.assertEqual(h["catalog_size"], 4)

    def test_sort_and_compare_and_where(self) -> None:
        res = self.client.post(
            "/api/sort",
            json={"items": ["37-053.2", "37(81)", "37", "378"]},
        ).get_json()
        self.assertEqual([it["raw"] for it in res["items"]], ["37", "37(81)", "37-053.2", "378"])
        self.assertEqual(len(res["comparisons"]), 3)
        self.assertEqual(res["comparisons"][1]["rule"], "sinais")

        cmp_res = self.client.post("/api/compare", json={"a": "616.89", "b": "62"}).get_json()
        self.assertEqual(cmp_res["comparison"]["order"], -1)
        self.assertEqual(cmp_res["comparison"]["rule"], "decimal")

        where = self.client.post("/api/where", json={"call_number": "517.1 S849c 2.ed."}).get_json()
        self.assertEqual(where["left_books"][-1]["display"], "070.19 M435j")
        self.assertEqual(where["right_books"][0]["display"], "517.1 S849c 6.ed.")

    def test_cart_and_audit_with_acervos(self) -> None:
        cart = self.client.post(
            "/api/cart",
            json={"entries": ["181294", "325467", "267587"], "allow_live_fallback": False},
        ).get_json()
        self.assertEqual(cart["total"], 3)
        self.assertEqual(
            [it["acervo"] for it in cart["sections"][0]["items"]],
            ["325467", "267587", "181294"],
        )

        # Prateleira bagunçada: 181294 na frente de 325467 e 267587 -> mover apenas 1 (181294)!
        audit = self.client.post(
            "/api/audit",
            json={"entries": ["181294", "325467", "267587"], "allow_live_fallback": False},
        ).get_json()
        self.assertFalse(audit["is_ordered"])
        self.assertEqual(audit["moved_count"], 1)
        self.assertEqual(audit["moves"][0]["item"]["acervo"], "181294")

    def test_acervo_live_fallback(self) -> None:
        fake_live = {
            "acervo": "999999",
            "call_number": "025.3 B582b /R",
            "cod_library": 1,
            "desc_library": "Biblioteca Central",
            "libraries": [],
            "copies": [{"desc_situacao": "Normal", "volume": ""}],
            "source": "pergamum_api",
        }
        with patch.object(self.pergamum, "fetch_acervo", return_value=fake_live):
            res = self.client.post("/api/acervo/lookup", json={"acervos": ["999999"]}).get_json()
            self.assertTrue(res["results"][0]["found"])
            self.assertEqual(res["results"][0]["parsed"]["collection"], "R")

    def test_lessons_references_and_exercises(self) -> None:
        lessons = self.client.get("/api/lessons").get_json()
        self.assertEqual(len(lessons["lessons"]), 7)

        refs = self.client.get("/api/references").get_json()
        self.assertGreaterEqual(len(refs["normas_e_fontes"]), 10)
        self.assertEqual(len(refs["convencoes_sem_fonte"]), 4)
        self.assertGreaterEqual(len(refs["para_aprofundar"]), 2)

        for mode in ("which_first", "sort_cart", "find_misplaced"):
            for lvl in (1, 2, 3):
                ex = self.client.get(f"/api/exercises/generate?mode={mode}&level={lvl}&seed=7").get_json()
                self.assertEqual(ex["mode"], mode)
                self.assertEqual(ex["level"], lvl)

        chk = self.client.post(
            "/api/exercises/check-cart",
            json={"user_order": ["62", "616.89"]},
        ).get_json()
        self.assertFalse(chk["correct"])
        self.assertEqual(len(chk["inversions"]), 1)


class TestStdlibServerParity(unittest.TestCase):
    """Testa o servidor HTTP 100% stdlib (usado no Linux sem Flask)."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tsv = os.path.join(self.tmp.name, "mini.tsv")
        with open(self.tsv, "w", encoding="utf-8") as f:
            f.write("acervo\tchamada\ttitulo\tautor\tsort_key\tavisos\n")
            f.write("325467\t070.19 M435j\tJornalismo, fonte e opinião\tMattos, Sérgio\t\t\n")
            f.write("267587\t517.1 S849c 6.ed.\tCálculo\tStewart, James\t\t\n")
            f.write("187694\t001.8 C433n /R\tNormas de referências\tAutor\t\t\n")

        self.server = create_stdlib_server("127.0.0.1", 0, tsv_path=self.tsv, quiet=True)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def _get(self, path: str):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as r:
            return r.status, r.read()

    def _post_json(self, path: str, payload: dict):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))

    def test_static_and_all_json_routes(self) -> None:
        st, html = self._get("/")
        self.assertEqual(st, 200)
        self.assertIn(b"Estante CDU", html)

        st, svg = self._get("/static/img/bu-ufsc-symbol.svg")
        self.assertEqual(st, 200)
        self.assertIn(b"#007ac3", svg)

        _, health = self._get("/api/health")
        h = json.loads(health.decode("utf-8"))
        self.assertTrue(h["catalog_loaded"])
        self.assertEqual(h["catalog_size"], 3)

        _, sort_res = self._post_json("/api/sort", {"items": ["37-053.2", "37(81)", "37"]})
        self.assertEqual([i["raw"] for i in sort_res["items"]], ["37", "37(81)", "37-053.2"])

        _, cmp_res = self._post_json("/api/compare", {"a": "616.89", "b": "62"})
        self.assertEqual(cmp_res["comparison"]["order"], -1)

        _, where_res = self._post_json("/api/where", {"call_number": "517.1 S849c 2.ed."})
        self.assertEqual(where_res["right_books"][0]["display"], "517.1 S849c 6.ed.")

        _, cart_res = self._post_json(
            "/api/cart",
            {"entries": ["187694", "267587", "325467"], "allow_live_fallback": False},
        )
        self.assertEqual([s["collection"] for s in cart_res["sections"]], ["", "R"])

        _, audit_res = self._post_json(
            "/api/audit",
            {"entries": ["267587", "325467"], "allow_live_fallback": False},
        )
        self.assertEqual(audit_res["moved_count"], 1)

        _, ex_raw = self._get("/api/exercises/generate?mode=which_first&level=2&seed=42")
        self.assertEqual(json.loads(ex_raw.decode("utf-8"))["mode"], "which_first")

        _, refs_raw = self._get("/api/references")
        self.assertEqual(len(json.loads(refs_raw.decode("utf-8"))["convencoes_sem_fonte"]), 4)


if __name__ == "__main__":
    unittest.main()
