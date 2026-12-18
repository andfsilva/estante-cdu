/**
 * Controlador principal da Estante CDU (BU/UFSC) — JS puro sem frameworks.
 */
(function () {
  const { esc } = window.ShelfUI;

  // -------------------- Estado global simples --------------------
  const state = {
    ladder: [],
    lessons: [],
    activeLessonId: null,
    acervoSubmode: "cart",
    cartShelvedMap: loadJSON("estante_cdu_shelved", {}),
    stats: loadJSON("estante_cdu_stats", {}),
    exerciseMode: "which_first",
    exerciseLevel: 1,
    currentExercise: null,
    exerciseAnswered: false,
    selectedShelfIndices: new Set(),
    cartExerciseOrder: [],
  };

  function loadJSON(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function saveJSON(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // ignora quota/modo privado
    }
  }

  // -------------------- Presets pedagógicos --------------------
  const SORT_PRESETS = {
    escada37: [
      "37.015.3", "37(81)", "37", "378", "37-053.2", "37::007",
      "37(091)", "37(=82)", "37:321", "37MARX", "37(816.4)", "37.01",
    ],
    lit869: [
      "869.1", "869.0(81)-34", "869.0.09", "869.0", "869.0-31",
      "869.0(81)-1", "869.0(81).09", "869.0(81)-31", "869.0(81)",
    ],
    decimal: ["62", "004", "621.3", "16", "7", "159.9", "1", "616.89"],
    autor: ["82-93 A48", "82-93 B12", "82-93 A474f", "82-93 A5a", "82-93 A474"],
    vidas_secas: [
      "869.0(81)-31 R175v 130.ed.",
      "869.0(81)-31 R175v 84.ed.",
      "869.0(81)-31 R175v 106.ed.",
      "869.0(81)-31 R175v",
      "869.0(81)-31 R175v 89.ed.",
      "869.0(81)-31 R175v 110.ed.",
    ],
    escada622: [
      "622.3", "622+669", "622'1", "622(430)", "622", "=112.2",
      "622-78", "622:669", "(430)", "622.03", "622*F", "622GOE",
      "622/669", "622-057.2", "622=112.2", "(0.035.2)", '"18"',
    ],
    formatos: [
      "025.3 B582b /R",
      "869.0(81)-31$bR175v$c84.ed.",
      "869.0(81) 2 G633h",
      "869.0((81)-821 B238i",
      '981"1889/ B446h',
      "025.3 B582b",
      "34 S586d 2.ed. v.2 ex.2",
      "34 S586d 2.ed. v.1",
    ],
  };

  const ACERVO_PRESETS = {
    carrinho_misto: ["187694", "325467", "109179", "267587", "255390", "181294", "100262", "81837"],
    vidas_secas_real: ["342558", "181294", "387973", "268923", "282836", "15188", "286996"],
    // Prateleira com 2 livros deslocados propositalmente (267587 e 7 fora de ordem)
    estante_baguncada: ["267587", "1", "325467", "51260", "81837", "7", "181294"],
  };

  // -------------------- Inicialização --------------------
  async function init() {
    window.ShelfUI.renderFacetLegend(document.getElementById("facet-legend"));
    bindTabs();
    bindSortMode();
    bindWhereMode();
    bindAcervoMode();
    bindCompareMode();
    bindEnsinoMode();

    await Promise.allSettled([loadHealth(), loadLadder(), loadLessons(), loadReferences()]);

    // Carrega comparação inicial e exemplo de ordenação para o usuário já ver a estante viva
    document.getElementById("sort-input").value = SORT_PRESETS.escada37.join("\n");
    runSortMode();
    runCompare();

    // Suporte ao link vindo do userscript Tampermonkey (?chamada=...)
    const params = new URLSearchParams(window.location.search);
    const paramChamada = params.get("chamada");
    if (paramChamada) {
      document.getElementById("where-input").value = paramChamada;
      runWhere(paramChamada);
    }
  }

  async function loadHealth() {
    const el = document.getElementById("catalog-status");
    try {
      const h = await window.EstanteAPI.health();
      if (h.catalog_loaded) {
        el.classList.add("ready");
        el.querySelector(".status-text").textContent =
          `Catálogo BU/UFSC: ${Number(h.catalog_size).toLocaleString("pt-BR")} livros`;
      } else {
        el.querySelector(".status-text").textContent = "Modo regras (índice TSV não gerado)";
      }
    } catch {
      el.querySelector(".status-text").textContent = "Erro de conexão com o backend";
    }
  }

  async function loadLadder() {
    try {
      const data = await window.EstanteAPI.ladder();
      state.ladder = data.ladder || [];
      renderLadder([]);
    } catch {
      // ignora
    }
  }

  // -------------------- Navegação por abas (com suporte a teclado) --------------------
  function bindTabs() {
    const tabs = Array.from(document.querySelectorAll(".nav-tab"));
    function activate(tabName) {
      tabs.forEach((btn) => {
        const isActive = btn.dataset.tab === tabName;
        btn.classList.toggle("active", isActive);
        btn.setAttribute("aria-selected", isActive ? "true" : "false");
        const panel = document.getElementById(`panel-${btn.dataset.tab}`);
        if (panel) {
          panel.hidden = !isActive;
          panel.classList.toggle("active", isActive);
        }
      });
      if (tabName === "ensino" && !state.currentExercise) {
        loadExercise();
      }
      if (tabName === "ensino") {
        renderStats();
      }
    }

    tabs.forEach((btn, idx) => {
      btn.addEventListener("click", () => activate(btn.dataset.tab));
      btn.addEventListener("keydown", (e) => {
        if (e.key === "ArrowRight") {
          const nxt = tabs[(idx + 1) % tabs.length];
          nxt.focus();
          activate(nxt.dataset.tab);
        } else if (e.key === "ArrowLeft") {
          const prev = tabs[(idx - 1 + tabs.length) % tabs.length];
          prev.focus();
          activate(prev.dataset.tab);
        }
      });
    });
  }

  // ==================== ABA 1: SÓ CLASSIFICAÇÃO ====================
  function bindSortMode() {
    document.getElementById("btn-sort-run").addEventListener("click", runSortMode);
    document.getElementById("btn-sort-audit").addEventListener("click", runSortAsAudit);
    document.getElementById("btn-sort-clear").addEventListener("click", () => {
      document.getElementById("sort-input").value = "";
      document.getElementById("sort-output").innerHTML = "";
    });

    document.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.preset;
        if (SORT_PRESETS[key]) {
          document.getElementById("sort-input").value = SORT_PRESETS[key].join("\n");
          runSortMode();
        }
      });
    });
  }

  async function runSortMode() {
    const raw = document.getElementById("sort-input").value;
    const lines = raw.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    const out = document.getElementById("sort-output");
    if (!lines.length) {
      out.innerHTML = `<div class="card"><p class="muted">Digite pelo menos um número de chamada para ordenar.</p></div>`;
      return;
    }

    out.innerHTML = `<div class="card"><p class="muted">Aplicando regras de arquivamento CDU…</p></div>`;
    try {
      const data = await window.EstanteAPI.sort(lines);
      renderSortOutput(data);
    } catch (err) {
      out.innerHTML = `<div class="danger-banner">Erro ao ordenar: ${esc(err.message)}</div>`;
    }
  }

  function renderSortOutput(data) {
    const out = document.getElementById("sort-output");
    const items = data.items || [];
    const comps = data.comparisons || [];
    const warnings = items.filter((it) => it.has_warnings);

    let html = "";
    if (warnings.length) {
      html += `<div class="warn-banner"><strong>⚠ ${warnings.length} notação(ões) com aviso de sintaxe (preservadas na ordem):</strong><ul>`;
      warnings.forEach((w) => {
        html += `<li><code>${esc(w.raw)}</code>: ${esc((w.warnings || []).join(" · "))}</li>`;
      });
      html += `</ul></div>`;
    }

    html += `
      <div class="card">
        <div class="card-head">
          <div>
            <h3>Estante ordenada (${items.length} ${items.length === 1 ? "livro" : "livros"})</h3>
            <p class="muted">Da esquerda para a direita. Passe o mouse sobre cada pedaço colorido da etiqueta para ver a faceta, ou clique em <strong>≤</strong> entre dois vizinhos para ir direto à explicação.</p>
          </div>
        </div>
        ${window.ShelfUI.renderBookshelf(items, { showGuides: true, comparisons: comps, onConnectorIdPrefix: "sort-pair-" })}
      </div>
    `;

    if (comps.length) {
      html += `
        <div class="card">
          <div class="card-head">
            <div>
              <h3>Por que cada livro vem antes do próximo? (${comps.length} comparações entre vizinhos)</h3>
              <p class="muted">O trecho em <mark class="diff-mark">amarelo</mark> marca o ponto exato onde as duas etiquetas se separam.</p>
            </div>
          </div>
          <div class="pair-list">
            ${comps
              .map((cmp, i) =>
                window.ShelfUI.renderPairExplanationCard(items[i], items[i + 1], cmp, `#${i + 1} → #${i + 2}`, `sort-pair-${i}`)
              )
              .join("")}
          </div>
        </div>
      `;
    }

    out.innerHTML = html;
    out.querySelectorAll("[data-jump]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = document.getElementById(btn.dataset.jump);
        if (target) {
          target.scrollIntoView({ behavior: "smooth", block: "center" });
          target.style.background = "var(--bu-yellow-soft)";
          setTimeout(() => { target.style.background = ""; }, 1300);
        }
      });
    });
  }

  async function runSortAsAudit() {
    const raw = document.getElementById("sort-input").value;
    const lines = raw.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    const out = document.getElementById("sort-output");
    if (!lines.length) return;
    try {
      const data = await window.EstanteAPI.audit(lines, { input_type: "call_number" });
      out.innerHTML = renderAuditHTML(data);
    } catch (err) {
      out.innerHTML = `<div class="danger-banner">Erro na conferência: ${esc(err.message)}</div>`;
    }
  }

  // ==================== ONDE ESTE LIVRO ENTRA? ====================
  function bindWhereMode() {
    document.getElementById("where-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const val = document.getElementById("where-input").value.trim();
      if (val) runWhere(val);
    });

    document.querySelectorAll("[data-where]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.dataset.where;
        document.getElementById("where-input").value = val;
        runWhere(val);
      });
    });
  }

  async function runWhere(callNumber) {
    const out = document.getElementById("where-result");
    out.innerHTML = `<p class="muted">Buscando posição entre os livros reais da BU/UFSC…</p>`;
    try {
      const ctx = await window.EstanteAPI.where(callNumber, 2);
      const target = ctx.target;
      target.guide = ctx.guide;
      const leftBooks = (ctx.left_books || []).map((b) => ({ ...b, guide: ctx.guide }));
      const rightBooks = (ctx.right_books || []).map((b) => ({ ...b, guide: ctx.guide }));
      const ties = ctx.same_position_books || [];

      const shelfItems = [...leftBooks, target, ...rightBooks];
      const targetIdx = leftBooks.length;

      let html = `
        <div style="margin-top:12px;">
          <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px;">
            <span class="rule-badge">${esc(ctx.guide?.label || "CDU")}</span>
            <span class="muted">Posição #${(ctx.position_index + 1).toLocaleString("pt-BR")} de ${Number(ctx.catalog_size).toLocaleString("pt-BR")} livros reais</span>
          </div>
          ${window.ShelfUI.renderBookshelf(shelfItems, { showGuides: false, targetIndex: targetIdx })}
      `;

      if (ties.length) {
        html += `<div class="info-callout"><strong>Empate exato no catálogo (${ctx.total_ties_in_catalog} obra(s)):</strong> `;
        html += ties.map((t) => `<code>${esc(t.display)}</code> (${esc(t.title || "Acervo " + t.acervo)})`).join(" · ");
        html += `</div>`;
      }

      html += `<div class="pair-list" style="margin-top:10px;">`;
      if (ctx.reason_from_left && leftBooks.length) {
        html += window.ShelfUI.renderPairExplanationCard(
          leftBooks[leftBooks.length - 1],
          target,
          ctx.reason_from_left,
          "Vizinho à esquerda → Seu livro"
        );
      }
      if (ctx.reason_to_right && rightBooks.length) {
        html += window.ShelfUI.renderPairExplanationCard(
          target,
          rightBooks[0],
          ctx.reason_to_right,
          "Seu livro → Vizinho à direita"
        );
      }
      html += `</div></div>`;
      out.innerHTML = html;
    } catch (err) {
      out.innerHTML = `<div class="danger-banner">${esc(err.message)}</div>`;
    }
  }

  // ==================== ABA 2: NÚMERO DE ACERVO ====================
  function bindAcervoMode() {
    const btnCart = document.getElementById("submode-cart");
    const btnAudit = document.getElementById("submode-audit");
    const btnRun = document.getElementById("btn-acervo-run");

    function setSubmode(mode) {
      state.acervoSubmode = mode;
      btnCart.classList.toggle("active", mode === "cart");
      btnAudit.classList.toggle("active", mode === "audit");
      btnRun.textContent = mode === "cart" ? "Organizar carrinho" : "Conferir prateleira (LNDS)";
    }

    btnCart.addEventListener("click", () => setSubmode("cart"));
    btnAudit.addEventListener("click", () => setSubmode("audit"));

    // Leitor de código de barras USB/Bluetooth envia Enter após o número
    document.getElementById("acervo-scan-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const input = document.getElementById("acervo-scan-input");
      const val = input.value.trim();
      if (!val) return;
      const area = document.getElementById("acervo-batch-input");
      area.value = area.value.trim() ? `${area.value.trim()}\n${val}` : val;
      input.value = "";
      input.focus();
    });

    document.querySelectorAll("[data-acervo-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.acervoPreset;
        if (ACERVO_PRESETS[key]) {
          document.getElementById("acervo-batch-input").value = ACERVO_PRESETS[key].join("\n");
          if (key === "estante_baguncada") {
            setSubmode("audit");
          } else {
            setSubmode("cart");
          }
          runAcervoMode();
        }
      });
    });

    btnRun.addEventListener("click", runAcervoMode);
    document.getElementById("btn-acervo-clear").addEventListener("click", () => {
      document.getElementById("acervo-batch-input").value = "";
      document.getElementById("acervo-output").innerHTML = "";
      document.getElementById("acervo-scan-input").focus();
    });
  }

  async function runAcervoMode() {
    const raw = document.getElementById("acervo-batch-input").value;
    const entries = raw.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    const out = document.getElementById("acervo-output");
    if (!entries.length) {
      out.innerHTML = `<div class="card"><p class="muted">Adicione pelo menos um número de acervo (ou número de chamada).</p></div>`;
      return;
    }

    const opts = {
      cod_library: Number(document.getElementById("acervo-library").value || 1),
      prefer_live: document.getElementById("acervo-prefer-live").checked,
      allow_live_fallback: true,
    };

    out.innerHTML = `<div class="card"><p class="muted">Buscando etiquetas e organizando…</p></div>`;
    try {
      if (state.acervoSubmode === "cart") {
        const data = await window.EstanteAPI.cart(entries, opts);
        renderCartOutput(data);
      } else {
        const data = await window.EstanteAPI.audit(entries, opts);
        out.innerHTML = renderAuditHTML(data);
      }
    } catch (err) {
      out.innerHTML = `<div class="danger-banner">Erro: ${esc(err.message)}</div>`;
    }
  }

  function renderCartOutput(data) {
    const out = document.getElementById("acervo-output");
    const sections = data.sections || [];
    const notFound = data.not_found || [];
    let html = "";

    if (notFound.length) {
      html += `<div class="warn-banner"><strong>Não encontrados (${notFound.length}):</strong> `;
      html += notFound.map((nf) => `<code>${esc(nf.acervo)}</code>`).join(", ");
      html += `</div>`;
    }

    if (!sections.length) {
      out.innerHTML = html + `<div class="card"><p class="muted">Nenhum livro encontrado para montar o carrinho.</p></div>`;
      return;
    }

    sections.forEach((sec, secIdx) => {
      const items = sec.items || [];
      const comps = sec.comparisons || [];
      const doneCount = items.filter((it) => state.cartShelvedMap[`${it.acervo}|${it.raw}`]).length;
      const pct = items.length ? Math.round((doneCount / items.length) * 100) : 0;

      const shelvedSet = new Set();
      items.forEach((it, i) => {
        if (state.cartShelvedMap[`${it.acervo}|${it.raw}`]) shelvedSet.add(i);
      });

      html += `
        <div class="section-block" data-sec-idx="${secIdx}">
          <div class="section-header">
            <div class="section-title">
              <span>${esc(sec.section_label)}</span>
              <span class="rule-badge">${items.length} ${items.length === 1 ? "livro" : "livros"}</span>
            </div>
            <div style="display:flex;align-items:center;gap:10px;">
              <span class="muted" style="font-size:0.84rem;" id="sec-prog-txt-${secIdx}">${doneCount}/${items.length} guardados (${pct}%)</span>
              <div class="progress-bar-wrap"><div class="progress-bar-fill" id="sec-prog-bar-${secIdx}" style="width:${pct}%"></div></div>
            </div>
          </div>

          ${window.ShelfUI.renderBookshelf(items, { showGuides: true, comparisons: comps, shelvedSet })}

          <div class="cart-list">
            ${items
              .map((it, idx) => {
                const key = `${it.acervo}|${it.raw}`;
                const checked = Boolean(state.cartShelvedMap[key]);
                const copiesHtml =
                  it.copies && it.copies.length
                    ? `<div class="copies-pills">${it.copies
                        .slice(0, 6)
                        .map(
                          (c) =>
                            `<span class="copy-pill">${esc(c.desc_situacao || "Exemplar")}${c.volume ? " · " + esc(c.volume) : ""}${c.desc_local_exemplar ? " · " + esc(c.desc_local_exemplar) : ""}</span>`
                        )
                        .join("")}</div>`
                    : "";
                const prevReason =
                  idx > 0 && comps[idx - 1]
                    ? `<div class="cart-reason-mini">↳ Depois de <code>${esc(items[idx - 1].display)}</code>: <strong>${esc(comps[idx - 1].short_reason)}</strong></div>`
                    : "";
                return `
                  <div class="cart-row ${checked ? "checked" : ""}">
                    <input type="checkbox" class="cart-check" data-shelve-key="${esc(key)}" ${checked ? "checked" : ""} aria-label="Marcar ${esc(it.display)} como guardado">
                    <div class="cart-info">
                      <div class="cart-main-call">#${idx + 1} · ${window.ShelfUI.renderColoredCall(it)}</div>
                      <div class="cart-meta">
                        ${it.title ? `<strong>${esc(it.title)}</strong>` : ""}
                        ${it.author_name ? ` — ${esc(it.author_name)}` : ""}
                        ${it.acervo ? ` · Acervo <code>${esc(it.acervo)}</code>` : ""}
                        ${it.source ? ` · <em>${esc(it.source)}</em>` : ""}
                      </div>
                      ${it.has_warnings ? `<div class="spine-warn-tag" style="display:inline-block;margin-top:4px;">⚠ ${esc(it.warnings.join(" | "))}</div>` : ""}
                      ${copiesHtml}
                      ${prevReason}
                    </div>
                  </div>
                `;
              })
              .join("")}
          </div>
        </div>
      `;
    });

    out.innerHTML = html;

    out.querySelectorAll(".cart-check").forEach((cb) => {
      cb.addEventListener("change", () => {
        const key = cb.dataset.shelveKey;
        if (cb.checked) state.cartShelvedMap[key] = true;
        else delete state.cartShelvedMap[key];
        saveJSON("estante_cdu_shelved", state.cartShelvedMap);
        renderCartOutput(data);
      });
    });
  }

  function renderAuditHTML(data) {
    const items = data.items || [];
    const moves = data.moves || [];
    const keptSet = new Set(data.kept_indices || []);
    const movedSet = new Set(data.moved_indices || []);
    const notFound = data.not_found || [];

    let html = "";
    if (notFound.length) {
      html += `<div class="warn-banner"><strong>Não encontrados:</strong> ${notFound.map((n) => `<code>${esc(n.acervo)}</code>`).join(", ")}</div>`;
    }

    if (data.is_ordered) {
      html += `<div class="ok-banner">✓ Prateleira 100% em ordem! Nenhum livro precisa ser movido entre os ${data.total} conferidos.</div>`;
    } else {
      html += `
        <div class="danger-banner">
          <strong>Foram encontrados ${moves.length} ${moves.length === 1 ? "livro" : "livros"} fora do lugar</strong> (menor conjunto possível via maior subsequência não decrescente: ${data.kept_count} permanecem fixos na prateleira).
        </div>
      `;
    }

    html += `
      <div class="card">
        <h3>Leitura atual da prateleira (esquerda → direita)</h3>
        <p class="muted" style="margin-bottom:10px;">Livros com faixa verde ficam no lugar; livros destacados em vermelho com <strong>MOVER</strong> formam o menor conjunto a reposicionar.</p>
        ${window.ShelfUI.renderBookshelf(items, { showGuides: false, keptSet, movedSet })}
      </div>
    `;

    if (moves.length) {
      html += `<div class="card"><h3>Instruções mínimas de movimentação (${moves.length})</h3>`;
      moves.forEach((mv, idx) => {
        const leftTxt = mv.left_neighbor ? mv.left_neighbor.display : "← início da prateleira";
        const rightTxt = mv.right_neighbor ? mv.right_neighbor.display : "final da prateleira →";
        html += `
          <div class="move-card">
            <div class="move-header">
              <span class="rule-badge">Movimento ${idx + 1}</span>
              <strong>Retirar da posição #${mv.original_index + 1}:</strong>
              <span class="mono">${window.ShelfUI.renderColoredCall(mv.item)}</span>
              ${mv.item.title ? `<span class="muted">(${esc(mv.item.title)})</span>` : ""}
            </div>
            <div class="move-slot">
              <span>${esc(leftTxt)}</span>
              <span>→</span>
              <span class="slot-target">${esc(mv.item.display)}</span>
              <span>→</span>
              <span>${esc(rightTxt)}</span>
            </div>
            <div class="pair-list" style="margin-top:8px;">
              ${mv.reason_after_left && mv.left_neighbor ? window.ShelfUI.renderPairExplanationCard(mv.left_neighbor, mv.item, mv.reason_after_left, "Por que vem depois da esquerda") : ""}
              ${mv.reason_before_right && mv.right_neighbor ? window.ShelfUI.renderPairExplanationCard(mv.item, mv.right_neighbor, mv.reason_before_right, "Por que vem antes da direita") : ""}
            </div>
          </div>
        `;
      });
      html += `</div>`;
    }

    return html;
  }

  // ==================== ABA 3: COMPARADOR ====================
  function bindCompareMode() {
    document.getElementById("compare-form").addEventListener("submit", (e) => {
      e.preventDefault();
      runCompare();
    });

    document.getElementById("btn-cmp-swap").addEventListener("click", () => {
      const a = document.getElementById("cmp-a");
      const b = document.getElementById("cmp-b");
      [a.value, b.value] = [b.value, a.value];
      runCompare();
    });

    document.querySelectorAll("[data-cmp-a]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.getElementById("cmp-a").value = btn.dataset.cmpA;
        document.getElementById("cmp-b").value = btn.dataset.cmpB;
        runCompare();
      });
    });
  }

  async function runCompare() {
    const a = document.getElementById("cmp-a").value.trim();
    const b = document.getElementById("cmp-b").value.trim();
    const out = document.getElementById("compare-output");
    if (!a || !b) return;

    try {
      const data = await window.EstanteAPI.compare(a, b);
      const cmp = data.comparison;
      const verdict =
        cmp.order < 0
          ? `A vem ANTES de B na estante (${data.a.display} < ${data.b.display})`
          : cmp.order > 0
          ? `B vem ANTES de A na estante (${data.b.display} < ${data.a.display})`
          : `Empate — mesma posição na estante (${data.a.display} = ${data.b.display})`;

      out.innerHTML = `
        <div class="verdict-box">
          <p class="verdict-title">${esc(verdict)}</p>
          <p class="verdict-sub"><strong>${esc(cmp.rule_label)}:</strong> ${esc(cmp.short_reason)} — ${esc(cmp.explanation)}</p>
        </div>

        <div class="compare-cards">
          <div class="compare-side ${cmp.order < 0 ? "winner" : ""}">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <strong>Etiqueta A ${cmp.order < 0 ? "· Vem 1º (esquerda)" : ""}</strong>
              <span class="rule-badge">${esc(data.a.guide?.label || "")}</span>
            </div>
            <div class="compare-big-label">${window.ShelfUI.renderHighlightedCall(data.a.raw, cmp.highlight_a)}</div>
            <div class="muted">Facetas: ${window.ShelfUI.renderColoredCall(data.a)}</div>
          </div>

          <div class="compare-side ${cmp.order > 0 ? "winner" : ""}">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <strong>Etiqueta B ${cmp.order > 0 ? "· Vem 1º (esquerda)" : ""}</strong>
              <span class="rule-badge">${esc(data.b.guide?.label || "")}</span>
            </div>
            <div class="compare-big-label">${window.ShelfUI.renderHighlightedCall(data.b.raw, cmp.highlight_b)}</div>
            <div class="muted">Facetas: ${window.ShelfUI.renderColoredCall(data.b)}</div>
          </div>
        </div>
      `;

      renderLadder(cmp.ladder_ranks || []);
    } catch (err) {
      out.innerHTML = `<div class="danger-banner">${esc(err.message)}</div>`;
    }
  }

  function renderLadder(activeRanks) {
    const container = document.getElementById("ladder-visual");
    if (!container || !state.ladder.length) return;
    const activeSet = new Set(activeRanks);
    container.innerHTML = state.ladder
      .map(
        (step) => `
        <div class="ladder-step ${activeSet.has(step.rank) ? "is-active" : ""}">
          <div><span class="ladder-rank">${step.rank}</span><strong>${esc(step.short)}</strong></div>
          <span class="ladder-example">${esc(step.example)}</span>
        </div>
      `
      )
      .join("");
  }

  // ==================== ABA 4: APRENDER & PRATICAR ====================
  function bindEnsinoMode() {
    document.querySelectorAll("[data-ensino]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.ensino;
        document.querySelectorAll("[data-ensino]").forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll(".ensino-section").forEach((sec) => {
          sec.hidden = sec.id !== `ensino-${target}`;
        });
        if (target === "exercicios" && !state.currentExercise) loadExercise();
        if (target === "estatisticas") renderStats();
      });
    });

    document.querySelectorAll("[data-ex-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.exerciseMode = btn.dataset.exMode;
        document.querySelectorAll("[data-ex-mode]").forEach((b) => b.classList.toggle("active", b === btn));
        loadExercise();
      });
    });

    document.querySelectorAll("[data-ex-level]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.exerciseLevel = Number(btn.dataset.exLevel);
        document.querySelectorAll("[data-ex-level]").forEach((b) => b.classList.toggle("active", b === btn));
        loadExercise();
      });
    });

    document.getElementById("btn-new-exercise").addEventListener("click", loadExercise);
    document.getElementById("btn-reset-stats").addEventListener("click", () => {
      state.stats = {};
      saveJSON("estante_cdu_stats", state.stats);
      renderStats();
    });
  }

  async function loadLessons() {
    try {
      const data = await window.EstanteAPI.lessons();
      state.lessons = data.lessons || [];
      renderLessonsSidebar();
      if (state.lessons.length) selectLesson(state.lessons[0].id);
    } catch {
      // ignora
    }
  }

  function renderLessonsSidebar() {
    const nav = document.getElementById("lessons-nav");
    nav.innerHTML = state.lessons
      .map(
        (l) => `
        <button type="button" class="lesson-nav-btn ${l.id === state.activeLessonId ? "active" : ""}" data-lesson-id="${esc(l.id)}">
          <span>${esc(l.title)}</span>
          <span class="lesson-duration">${esc(l.duration)}</span>
        </button>
      `
      )
      .join("");
    nav.querySelectorAll("[data-lesson-id]").forEach((btn) => {
      btn.addEventListener("click", () => selectLesson(btn.dataset.lessonId));
    });
  }

  function selectLesson(id) {
    state.activeLessonId = id;
    renderLessonsSidebar();
    const lesson = state.lessons.find((l) => l.id === id);
    if (!lesson) return;
    const box = document.getElementById("lesson-content");

    let html = `
      <span class="rule-badge">Lição ${lesson.order} de ${state.lessons.length} · ${esc(lesson.duration)}</span>
      <h2 style="margin-top:8px;">${esc(lesson.title)}</h2>
      <p class="muted" style="margin-bottom:14px;">${esc(lesson.summary)}</p>
    `;

    if (lesson.hero_example) {
      const h = lesson.hero_example;
      html += `
        <div class="hero-dissect">
          <div class="hero-call">${esc(h.call_number)}</div>
          <div class="muted" style="margin-bottom:10px;"><strong>${esc(h.title)}</strong> · Acervo real BU/UFSC <code>${esc(h.acervo)}</code></div>
          <div class="dissect-list">
            ${h.parts
              .map(
                (p) => `
                <div class="dissect-item">
                  <span class="ft ft-${esc(p.facet)} mono" style="font-size:0.95rem;">${esc(p.text)}</span>
                  <div style="margin-top:4px;color:var(--ink-secondary);">${esc(p.meaning)}</div>
                </div>
              `
              )
              .join("")}
          </div>
        </div>
      `;
    }

    (lesson.paragraphs || []).forEach((p) => {
      html += `<p>${esc(p)}</p>`;
    });

    if (lesson.visual_flow) {
      html += `<div class="flow-box">${lesson.visual_flow.map(esc).join("<br>")}</div>`;
    }

    if (lesson.examples_parsed && lesson.examples_parsed.length) {
      html += `<h3 style="margin-top:16px;">Veja na estante (em ordem correta)</h3>`;
      html += window.ShelfUI.renderBookshelf(lesson.examples_parsed, {
        showGuides: false,
        comparisons: lesson.examples_comparisons || null,
      });
    }

    if (lesson.machado_parsed && lesson.machado_parsed.length) {
      html += `<h3 style="margin-top:16px;">Romances reais de Machado de Assis na BU/UFSC</h3>`;
      html += window.ShelfUI.renderBookshelf(lesson.machado_parsed, { showGuides: false });
    }

    if (lesson.tip) {
      html += `<div class="info-callout"><strong>Dica prática:</strong> ${esc(lesson.tip)}</div>`;
    }

    // Navegação próxima/anterior
    const idx = state.lessons.findIndex((l) => l.id === id);
    html += `<div class="action-row" style="justify-content:space-between;margin-top:20px;">`;
    html += idx > 0 ? `<button type="button" class="btn btn-secondary" id="btn-prev-lesson">← Lição anterior</button>` : `<span></span>`;
    html +=
      idx < state.lessons.length - 1
        ? `<button type="button" class="btn btn-primary" id="btn-next-lesson">Próxima lição →</button>`
        : `<button type="button" class="btn btn-yellow" id="btn-go-practice">Praticar nos exercícios →</button>`;
    html += `</div>`;

    box.innerHTML = html;

    const prevBtn = document.getElementById("btn-prev-lesson");
    if (prevBtn) prevBtn.addEventListener("click", () => selectLesson(state.lessons[idx - 1].id));
    const nextBtn = document.getElementById("btn-next-lesson");
    if (nextBtn) nextBtn.addEventListener("click", () => selectLesson(state.lessons[idx + 1].id));
    const pracBtn = document.getElementById("btn-go-practice");
    if (pracBtn) {
      pracBtn.addEventListener("click", () => {
        document.querySelector('[data-ensino="exercicios"]').click();
      });
    }
  }

  // -------------------- Exercícios interativos --------------------
  function recordRuleStat(rule, isCorrect) {
    if (!rule) return;
    if (!state.stats[rule]) {
      state.stats[rule] = { correct: 0, total: 0 };
    }
    state.stats[rule].total += 1;
    if (isCorrect) state.stats[rule].correct += 1;
    saveJSON("estante_cdu_stats", state.stats);
  }

  async function loadExercise() {
    const stage = document.getElementById("exercise-stage");
    stage.innerHTML = `<p class="muted">Gerando exercício…</p>`;
    state.exerciseAnswered = false;
    state.selectedShelfIndices = new Set();

    try {
      const ex = await window.EstanteAPI.generateExercise(state.exerciseMode, state.exerciseLevel);
      state.currentExercise = ex;
      if (ex.mode === "which_first") renderWhichFirstExercise(ex);
      else if (ex.mode === "sort_cart") {
        state.cartExerciseOrder = ex.items.slice();
        renderSortCartExercise(ex);
      } else if (ex.mode === "find_misplaced") renderFindMisplacedExercise(ex);
    } catch (err) {
      stage.innerHTML = `<div class="danger-banner">${esc(err.message)}</div>`;
    }
  }

  function renderWhichFirstExercise(ex) {
    const stage = document.getElementById("exercise-stage");
    stage.innerHTML = `
      <div class="card-head">
        <div>
          <span class="rule-badge">Qual vem antes? · Nível ${ex.level}</span>
          <h3 style="margin-top:6px;">${esc(ex.prompt)}</h3>
        </div>
      </div>

      <div class="quiz-choices">
        <button type="button" class="quiz-card" data-answer="a">
          <div class="muted">Opção A</div>
          <div class="quiz-call">${window.ShelfUI.renderColoredCall(ex.a)}</div>
          <div class="muted" style="font-size:0.82rem;">Clique ou pressione 1</div>
        </button>

        <button type="button" class="quiz-card" data-answer="b">
          <div class="muted">Opção B</div>
          <div class="quiz-call">${window.ShelfUI.renderColoredCall(ex.b)}</div>
          <div class="muted" style="font-size:0.82rem;">Clique ou pressione 2</div>
        </button>
      </div>

      <div class="action-row">
        <button type="button" class="btn btn-secondary" data-answer="tie">Empate (mesma posição na estante)</button>
      </div>

      <div id="ex-feedback" style="margin-top:16px;"></div>
    `;

    stage.querySelectorAll("[data-answer]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.exerciseAnswered) return;
        state.exerciseAnswered = true;
        const chosen = btn.dataset.answer;
        const ok = chosen === ex.expected;
        recordRuleStat(ex.rule, ok);

        stage.querySelectorAll("[data-answer]").forEach((b) => {
          b.disabled = true;
          if (b.dataset.answer === ex.expected) b.classList.add("correct");
          else if (b.dataset.answer === chosen && !ok) b.classList.add("wrong");
        });

        const fb = document.getElementById("ex-feedback");
        fb.innerHTML = `
          <div class="${ok ? "ok-banner" : "danger-banner"}">
            ${ok ? "✓ Correto!" : "✗ Ainda não — observe o ponto exato de desempate:"}
            <strong>${esc(ex.comparison.short_reason)}</strong>
          </div>
          ${window.ShelfUI.renderPairExplanationCard(ex.a, ex.b, ex.comparison, "Explicação da regra")}
          <div class="action-row">
            <button type="button" class="btn btn-primary" id="btn-next-ex">Próximo desafio →</button>
          </div>
        `;
        document.getElementById("btn-next-ex").addEventListener("click", loadExercise);
      });
    });
  }

  function renderSortCartExercise(ex) {
    const stage = document.getElementById("exercise-stage");
    const items = state.cartExerciseOrder;

    stage.innerHTML = `
      <div class="card-head">
        <div>
          <span class="rule-badge">Guardar um carrinho · Nível ${ex.level}</span>
          <h3 style="margin-top:6px;">${esc(ex.prompt)}</h3>
          <p class="muted">Use os botões ↑ e ↓ para colocar os livros do menor para o maior (100% acessível pelo teclado).</p>
        </div>
      </div>

      <div class="sortable-cart">
        ${items
          .map(
            (it, idx) => `
          <div class="sortable-item">
            <div>
              <strong>#${idx + 1}</strong>
              <span class="mono" style="margin-left:8px;font-size:1rem;">${window.ShelfUI.renderColoredCall(it)}</span>
            </div>
            <div class="sortable-controls">
              <button type="button" class="btn btn-secondary btn-sm" data-move-up="${idx}" ${idx === 0 || state.exerciseAnswered ? "disabled" : ""} aria-label="Subir ${esc(it.display)}">↑</button>
              <button type="button" class="btn btn-secondary btn-sm" data-move-down="${idx}" ${idx === items.length - 1 || state.exerciseAnswered ? "disabled" : ""} aria-label="Descer ${esc(it.display)}">↓</button>
            </div>
          </div>
        `
          )
          .join("")}
      </div>

      <div class="action-row">
        <button type="button" class="btn btn-primary" id="btn-check-cart" ${state.exerciseAnswered ? "disabled" : ""}>Conferir ordem do carrinho</button>
      </div>
      <div id="ex-feedback" style="margin-top:16px;"></div>
    `;

    stage.querySelectorAll("[data-move-up]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const i = Number(btn.dataset.moveUp);
        if (i > 0) {
          [state.cartExerciseOrder[i - 1], state.cartExerciseOrder[i]] = [
            state.cartExerciseOrder[i],
            state.cartExerciseOrder[i - 1],
          ];
          renderSortCartExercise(ex);
        }
      });
    });

    stage.querySelectorAll("[data-move-down]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const i = Number(btn.dataset.moveDown);
        if (i < state.cartExerciseOrder.length - 1) {
          [state.cartExerciseOrder[i + 1], state.cartExerciseOrder[i]] = [
            state.cartExerciseOrder[i],
            state.cartExerciseOrder[i + 1],
          ];
          renderSortCartExercise(ex);
        }
      });
    });

    const checkBtn = document.getElementById("btn-check-cart");
    if (checkBtn) {
      checkBtn.addEventListener("click", async () => {
        if (state.exerciseAnswered) return;
        state.exerciseAnswered = true;
        const raws = state.cartExerciseOrder.map((it) => it.raw);
        const res = await window.EstanteAPI.checkCartExercise(raws);

        if (res.correct) {
          (res.rules_tested || ["decimal"]).forEach((r) => recordRuleStat(r, true));
        } else {
          (res.inversions || []).forEach((inv) => recordRuleStat(inv.comparison.rule, false));
        }

        const fb = document.getElementById("ex-feedback");
        let html = res.correct
          ? `<div class="ok-banner">✓ Carrinho 100% em ordem! Pronto para guardar na estante.</div>`
          : `<div class="danger-banner">✗ Encontramos ${res.inversions.length} inversão(ões) na sua sequência:</div>`;

        if (!res.correct && res.inversions.length) {
          html += `<div class="pair-list">`;
          res.inversions.forEach((inv) => {
            html += window.ShelfUI.renderPairExplanationCard(
              inv.a,
              inv.b,
              inv.comparison,
              `Posição #${inv.index + 1} e #${inv.index + 2} invertidas`
            );
          });
          html += `</div>`;
        }

        html += `<h3 style="margin-top:14px;">Ordem correta na estante:</h3>`;
        html += window.ShelfUI.renderBookshelf(res.expected, {
          showGuides: false,
          comparisons: res.expected_comparisons,
        });
        html += `<div class="action-row"><button type="button" class="btn btn-primary" id="btn-next-ex">Próximo carrinho →</button></div>`;
        fb.innerHTML = html;
        document.getElementById("btn-next-ex").addEventListener("click", loadExercise);
      });
    }
  }

  function renderFindMisplacedExercise(ex) {
    const stage = document.getElementById("exercise-stage");
    const shelf = ex.shelf;

    function draw() {
      const movedSet = state.exerciseAnswered ? new Set(shelf.moved_indices) : null;
      const keptSet = state.exerciseAnswered ? new Set(shelf.kept_indices) : null;

      stage.innerHTML = `
        <div class="card-head">
          <div>
            <span class="rule-badge">Achar o livro fora do lugar · Nível ${ex.level}</span>
            <h3 style="margin-top:6px;">${esc(ex.prompt)}</h3>
            <p class="muted">Clique nas lombadas fora do lugar para selecioná-las (ou use Tab + Enter).</p>
          </div>
        </div>

        ${window.ShelfUI.renderBookshelf(shelf.items, {
          showGuides: false,
          selectable: !state.exerciseAnswered,
          selectedSet: state.selectedShelfIndices,
          movedSet,
          keptSet,
        })}

        <div class="action-row">
          <button type="button" class="btn btn-primary" id="btn-check-misplaced" ${state.exerciseAnswered ? "disabled" : ""}>
            Conferir seleção (${state.selectedShelfIndices.size} selecionado(s))
          </button>
        </div>
        <div id="ex-feedback" style="margin-top:16px;"></div>
      `;

      if (!state.exerciseAnswered) {
        stage.querySelectorAll("[data-shelf-idx]").forEach((el) => {
          const toggle = () => {
            const idx = Number(el.dataset.shelfIdx);
            if (state.selectedShelfIndices.has(idx)) state.selectedShelfIndices.delete(idx);
            else state.selectedShelfIndices.add(idx);
            draw();
          };
          el.addEventListener("click", toggle);
          el.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              toggle();
            }
          });
        });

        document.getElementById("btn-check-misplaced").addEventListener("click", () => {
          state.exerciseAnswered = true;
          // Avalia se os livros restantes (não selecionados) formam uma subsequência não decrescente de tamanho máximo!
          const expectedCount = shelf.moved_indices.length;
          const remaining = shelf.items.filter((_, idx) => !state.selectedShelfIndices.has(idx));
          let remainingOrdered = true;
          for (let i = 0; i < remaining.length - 1; i++) {
            if (remaining[i].sort_key > remaining[i + 1].sort_key) {
              remainingOrdered = false;
              break;
            }
          }
          const ok = remainingOrdered && state.selectedShelfIndices.size === expectedCount;
          const rules = shelf.moves
            .flatMap((m) => [m.reason_after_left?.rule, m.reason_before_right?.rule])
            .filter(Boolean);
          (rules.length ? [...new Set(rules)] : ["sinais"]).forEach((r) => recordRuleStat(r, ok));

          draw();
          const fb = document.getElementById("ex-feedback");
          let html = ok
            ? `<div class="ok-banner">✓ Perfeito! Você identificou o menor conjunto exato de livros a mover (${expectedCount}).</div>`
            : `<div class="danger-banner">✗ Não era o menor conjunto mínimo (${expectedCount} livro(s)). Veja a solução exata abaixo:</div>`;

          shelf.moves.forEach((mv) => {
            html += `<div class="move-card"><strong>${esc(mv.item.display)}</strong> (posição #${mv.original_index + 1}) → ${esc(mv.summary)}</div>`;
          });
          html += `<div class="action-row"><button type="button" class="btn btn-primary" id="btn-next-ex">Próxima prateleira →</button></div>`;
          fb.innerHTML = html;
          document.getElementById("btn-next-ex").addEventListener("click", loadExercise);
        });
      }
    }

    draw();
  }

  // -------------------- Estatísticas por tipo de regra --------------------
  const RULE_NAMES = {
    decimal: "Ordem decimal da CDU",
    sinais: "Escada de sinais da CDU",
    auxiliar_conteudo: "Conteúdo do mesmo auxiliar",
    autor: "Notação de autor decimal (Cutter/PHA)",
    obra: "Marca da obra",
    edicao: "Edição numérica",
    tomo: "Tomo",
    volume: "Volume",
    exemplar: "Exemplar",
    colecao: "Coleção / estante separada",
    empate: "Empate (mesma classificação)",
  };

  function renderStats() {
    const box = document.getElementById("stats-content");
    if (!box) return;
    const entries = Object.entries(state.stats);
    const totalTries = entries.reduce((acc, [, v]) => acc + v.total, 0);
    const totalOk = entries.reduce((acc, [, v]) => acc + v.correct, 0);
    const overallPct = totalTries ? Math.round((totalOk / totalTries) * 100) : 0;

    if (!totalTries) {
      box.innerHTML = `<p class="muted">Você ainda não respondeu a nenhum exercício. Acesse <strong>Exercícios práticos</strong> para começar a registrar seus acertos por tipo de regra!</p>`;
      return;
    }

    entries.sort((a, b) => a[1].correct / a[1].total - b[1].correct / b[1].total);

    box.innerHTML = `
      <div class="stats-summary-grid">
        <div class="stat-kpi"><div class="stat-kpi-val">${totalTries}</div><div class="stat-kpi-lbl">Questões respondidas</div></div>
        <div class="stat-kpi"><div class="stat-kpi-val">${totalOk}</div><div class="stat-kpi-lbl">Acertos</div></div>
        <div class="stat-kpi"><div class="stat-kpi-val">${overallPct}%</div><div class="stat-kpi-lbl">Aproveitamento geral</div></div>
      </div>

      <table class="stats-table">
        <thead>
          <tr>
            <th>Tipo de regra</th>
            <th>Acertos</th>
            <th>Tentativas</th>
            <th>Taxa de acerto</th>
          </tr>
        </thead>
        <tbody>
          ${entries
            .map(([rule, s]) => {
              const pct = Math.round((s.correct / s.total) * 100);
              return `
                <tr>
                  <td><strong>${esc(RULE_NAMES[rule] || rule)}</strong></td>
                  <td>${s.correct}</td>
                  <td>${s.total}</td>
                  <td>
                    <div style="display:flex;align-items:center;gap:10px;">
                      <div class="progress-bar-wrap" style="width:120px;">
                        <div class="progress-bar-fill" style="width:${pct}%;background:${pct >= 80 ? "var(--ok)" : pct >= 50 ? "var(--bu-blue)" : "var(--danger)"}"></div>
                      </div>
                      <strong>${pct}%</strong>
                    </div>
                  </td>
                </tr>
              `;
            })
            .join("")}
        </tbody>
      </table>
    `;
  }

  // ==================== ABA 5: REFERÊNCIAS (ABNT) ====================
  async function loadReferences() {
    const box = document.getElementById("references-content");
    try {
      const refs = await window.EstanteAPI.references();
      let html = `
        <div class="card card-accent">
          <div class="card-head">
            <div>
              <h2>Referências normativas, bibliográficas e técnicas (ABNT)</h2>
              <p class="muted">Cada regra aplicada pela Estante CDU está vinculada abaixo à fonte que a sustenta.</p>
            </div>
          </div>
          ${(refs.normas_e_fontes || [])
            .map(
              (r) => `
              <div class="ref-item">
                <p class="ref-citation">${esc(r.citation)}</p>
                <p class="ref-sustains"><strong>O que sustenta:</strong> ${esc(r.sustains)}</p>
              </div>
            `
            )
            .join("")}
        </div>

        <div class="card conv-card">
          <div class="card-head">
            <div>
              <h2>Convenções próprias da ferramenta (sem fonte normativa publicada)</h2>
              <p class="muted">Transparência metodológica: estas decisões operacionais são adotadas explicitamente pela Estante CDU porque não há norma publicada única ou porque variam entre bibliotecas.</p>
            </div>
          </div>
          ${(refs.convencoes_sem_fonte || [])
            .map(
              (c) => `
              <div class="conv-item">
                <strong style="color:var(--bu-blue-deep);">${esc(c.convention)}</strong>
                <p class="muted" style="margin-top:4px;">${esc(c.detail)}</p>
              </div>
            `
            )
            .join("")}
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h2>Para aprofundar</h2>
              <p class="muted">Leituras recomendadas para quem deseja estudar classificação e organização de acervos em maior profundidade.</p>
            </div>
          </div>
          ${(refs.para_aprofundar || [])
            .map(
              (r) => `
              <div class="ref-item">
                <p class="ref-citation">${esc(r.citation)}</p>
                <p class="ref-sustains">${esc(r.sustains)}</p>
              </div>
            `
            )
            .join("")}
        </div>
      `;
      box.innerHTML = html;
    } catch (err) {
      box.innerHTML = `<div class="danger-banner">${esc(err.message)}</div>`;
    }
  }

  // Atalhos de teclado 1/2 no exercício "Qual vem antes?"
  document.addEventListener("keydown", (e) => {
    const activePanel = document.getElementById("panel-ensino");
    const exSec = document.getElementById("ensino-exercicios");
    if (!activePanel || activePanel.hidden || !exSec || exSec.hidden) return;
    if (state.currentExercise?.mode === "which_first" && !state.exerciseAnswered) {
      if (e.key === "1") document.querySelector('#exercise-stage [data-answer="a"]')?.click();
      if (e.key === "2") document.querySelector('#exercise-stage [data-answer="b"]')?.click();
    }
  });

  document.addEventListener("DOMContentLoaded", init);
})();
