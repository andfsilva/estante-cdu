// ==UserScript==
// @name         Estante CDU — Integração Pergamum BU/UFSC
// @namespace    https://portal.bu.ufsc.br/
// @version      1.0.0
// @description  Consulta etiquetas diretamente na origem pergamum.ufsc.br (sem CORS) e envia números de acervo para o app local Estante CDU.
// @author       Estante CDU (BU/UFSC)
// @match        https://pergamum.ufsc.br/*
// @match        http://pergamum.ufsc.br/*
// @grant        GM_xmlhttpRequest
// @connect      127.0.0.1
// @connect      localhost
// ==/UserScript==

(function () {
  "use strict";

  const ESTANTE_LOCAL_URL = "http://127.0.0.1:5000";

  async function fetchExemplaryData(acervo) {
    const resp = await fetch(`/api/acervo/${encodeURIComponent(acervo)}/exemplary-data`, {
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return resp.json();
  }

  function createFloatingWidget() {
    if (document.getElementById("estante-cdu-widget")) return;
    const box = document.createElement("div");
    box.id = "estante-cdu-widget";
    box.style.cssText = [
      "position:fixed",
      "right:16px",
      "bottom:16px",
      "z-index:99999",
      "background:#ffffff",
      "border:2px solid #007ac3",
      "border-top:5px solid #ffd400",
      "border-radius:10px",
      "box-shadow:0 8px 24px rgba(0,56,147,0.18)",
      "padding:12px 14px",
      "font-family:Cabin,'Segoe UI',sans-serif",
      "font-size:13px",
      "color:#1e293b",
      "width:270px",
    ].join(";");

    box.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
        <strong style="color:#007ac3;">Estante CDU · BU/UFSC</strong>
        <button id="ecdu-close" style="border:none;background:none;cursor:pointer;font-size:15px;color:#64748b;" title="Ocultar">×</button>
      </div>
      <div style="display:flex;gap:6px;margin-bottom:8px;">
        <input id="ecdu-acervo" type="text" placeholder="Nº de acervo (ex.: 325467)"
          style="flex:1;padding:6px 8px;border:1px solid #cbd5e1;border-radius:6px;font-size:13px;">
        <button id="ecdu-btn"
          style="background:#007ac3;color:#fff;border:none;border-radius:6px;padding:6px 10px;font-weight:600;cursor:pointer;">
          Buscar
        </button>
      </div>
      <div id="ecdu-out" style="font-size:12px;color:#334155;line-height:1.4;"></div>
    `;

    document.body.appendChild(box);
    document.getElementById("ecdu-close").onclick = () => box.remove();

    async function runLookup() {
      const val = document.getElementById("ecdu-acervo").value.trim();
      const out = document.getElementById("ecdu-out");
      if (!val) return;
      out.textContent = "Consultando Pergamum…";
      try {
        const json = await fetchExemplaryData(val);
        const libs = (json.data && (json.data.copies || json.data.libraries)) || [];
        if (!libs.length) {
          out.textContent = "Nenhum exemplar encontrado.";
          return;
        }
        const bc = libs.find((l) => Number(l.codLibrary) === 1) || libs[0];
        const call = (bc.class || "").trim();
        out.innerHTML = `
          <div><strong>${bc.descLibrary || "Biblioteca"}</strong></div>
          <div style="font-family:monospace;font-size:13px;background:#f1f5f9;padding:4px 6px;border-radius:4px;margin:4px 0;">${call || "—"}</div>
          <a href="${ESTANTE_LOCAL_URL}/?chamada=${encodeURIComponent(call)}" target="_blank" rel="noopener"
             style="color:#007ac3;font-weight:600;text-decoration:none;">Abrir na Estante CDU →</a>
        `;
      } catch (err) {
        out.textContent = `Erro: ${err.message}`;
      }
    }

    document.getElementById("ecdu-btn").onclick = runLookup;
    document.getElementById("ecdu-acervo").addEventListener("keydown", (e) => {
      if (e.key === "Enter") runLookup();
    });
  }

  window.addEventListener("load", createFloatingWidget);
})();
