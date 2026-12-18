/**
 * Componentes visuais da estante: lombadas, etiquetas coloridas por faceta,
 * guias de classe CDU e destaque exato de ponto de separação.
 */
window.ShelfUI = (function () {
  const FACET_LEGEND = [
    { facet: "main", text: "CDU principal" },
    { facet: "plus", text: "+ /" },
    { facet: "colon", text: ": :: [ ]" },
    { facet: "lang", text: "= língua" },
    { facet: "form", text: "(0…) forma" },
    { facet: "place", text: "(1/9) lugar" },
    { facet: "race", text: "(=…) povo" },
    { facet: "time", text: '"…" tempo' },
    { facet: "alpha", text: "A/Z · *" },
    { facet: "hyphen", text: "- hífen" },
    { facet: "point_zero", text: ".0 ponto-zero" },
    { facet: "apostrophe", text: "' apóstrofo" },
    { facet: "author", text: "Autor + obra" },
    { facet: "edition", text: "Ed. / Vol." },
    { facet: "collection", text: "Coleção (/R)" },
  ];

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderFacetLegend(container) {
    if (!container) return;
    const pills = FACET_LEGEND.map(
      (f) => `<span class="facet-pill ft-${f.facet}">${esc(f.text)}</span>`
    ).join("");
    container.innerHTML = `<strong style="color:var(--bu-blue-deep);margin-right:4px;">Cores das facetas:</strong>${pills}`;
  }

  /**
   * Renderiza a etiqueta completa com cores por faceta preservando exatamente `item.raw`.
   */
  function renderColoredCall(item) {
    const text = item.raw || item.display || "";
    const facets = item.facets || [];
    if (!facets.length) return esc(text);

    let html = "";
    let cursor = 0;
    for (const f of facets) {
      if (f.start > cursor) {
        html += esc(text.slice(cursor, f.start));
      }
      const frag = text.slice(Math.max(cursor, f.start), f.end);
      if (frag) {
        html += `<span class="ft ft-${esc(f.facet)}" title="${esc(f.label)}">${esc(frag)}</span>`;
      }
      cursor = Math.max(cursor, f.end);
    }
    if (cursor < text.length) {
      html += esc(text.slice(cursor));
    }
    return html;
  }

  /**
   * Renderiza uma etiqueta destacando o trecho exato [start, end] onde ela se separa da vizinha.
   */
  function renderHighlightedCall(raw, span) {
    const text = String(raw || "");
    if (!span || span.length !== 2) return esc(text);
    const s = Math.max(0, Math.min(text.length, span[0]));
    const e = Math.max(s, Math.min(text.length, span[1]));

    const before = esc(text.slice(0, s));
    const after = esc(text.slice(e));
    if (s === e) {
      return `${before}<span class="diff-end-marker" title="Ponto onde esta notação termina ou omite o elemento">fim</span>${after}`;
    }
    const mid = esc(text.slice(s, e));
    return `${before}<mark class="diff-mark">${mid}</mark>${after}`;
  }

  /**
   * Renderiza uma prateleira visual com guias de classe CDU e lombadas coloridas.
   */
  function renderBookshelf(items, options = {}) {
    const {
      showGuides = true,
      comparisons = null,
      targetIndex = -1,
      keptSet = null,
      movedSet = null,
      selectable = false,
      selectedSet = null,
      shelvedSet = null,
      onConnectorIdPrefix = "",
    } = options;

    if (!items || !items.length) {
      return `<p class="muted">Nenhum livro para exibir na estante.</p>`;
    }

    let html = `<div class="shelf-wrapper"><div class="shelf-track">`;
    let lastGuide = null;

    items.forEach((item, idx) => {
      const guide = item.guide || { code: "", label: "" };
      const guideKey = `${item.collection || ""}|${guide.label || guide.main_class || ""}`;

      if (showGuides && guideKey !== lastGuide && (guide.label || item.section_label)) {
        const guideTitle = item.collection
          ? `${item.section_label} · ${guide.label || guide.main_class || ""}`
          : guide.label || guide.main_class || "";
        html += `
          <div class="shelf-guide" aria-label="Guia de estante: ${esc(guideTitle)}">
            <div class="shelf-guide-tab">${esc(guideTitle)}</div>
            <div class="shelf-guide-stem"></div>
          </div>
        `;
        lastGuide = guideKey;
      }

      const colorIdx = idx % 6;
      const classes = [`book-spine`, `spine-c${colorIdx}`];
      if (idx === targetIndex) classes.push("is-target");
      if (keptSet && keptSet.has(idx)) classes.push("is-kept");
      if (movedSet && movedSet.has(idx)) classes.push("is-misplaced");
      if (selectable) classes.push("is-selectable");
      if (selectedSet && selectedSet.has(idx)) classes.push("is-selected");
      if (shelvedSet && shelvedSet.has(idx)) classes.push("is-shelved");

      const badge =
        idx === targetIndex
          ? `<span class="spine-badge">SEU LIVRO</span>`
          : movedSet && movedSet.has(idx)
          ? `<span class="spine-badge">MOVER</span>`
          : item.collection
          ? `<span class="spine-badge">/${esc(item.collection)}</span>`
          : "";

      const titleText = item.title
        ? esc(item.title)
        : item.acervo
        ? `Acervo ${esc(item.acervo)}`
        : esc(guide.label || "");

      const warnHtml = item.has_warnings
        ? `<div class="spine-warn-tag" title="${esc((item.warnings || []).join(" | "))}">⚠ Aviso</div>`
        : "";

      const dataAttrs = selectable
        ? `data-shelf-idx="${idx}" tabindex="0" role="button" aria-pressed="${selectedSet && selectedSet.has(idx) ? "true" : "false"}"`
        : "";

      html += `
        <div class="${classes.join(" ")}" ${dataAttrs} title="${esc(item.display)}${item.title ? " — " + esc(item.title) : ""}">
          <div class="spine-pos"><span>#${idx + 1}</span>${badge}</div>
          <div class="spine-title">${titleText}</div>
          <div class="spine-label">${renderColoredCall(item)}${warnHtml}</div>
        </div>
      `;

      if (comparisons && idx < items.length - 1 && comparisons[idx]) {
        const cmp = comparisons[idx];
        const op = cmp.order === 0 ? "=" : "≤";
        const anchorAttr = onConnectorIdPrefix ? `data-jump="${onConnectorIdPrefix}${idx}"` : "";
        html += `
          <div class="neighbor-connector">
            <button type="button" class="connector-arrow" ${anchorAttr} title="${esc(cmp.short_reason)}" aria-label="Explicação entre livro ${idx + 1} e ${idx + 2}: ${esc(cmp.short_reason)}">
              ${op}
            </button>
          </div>
        `;
      }
    });

    html += `</div><div class="shelf-ledge"></div></div>`;
    return html;
  }

  /**
   * Renderiza um cartão de explicação entre dois vizinhos A e B com destaque exato.
   */
  function renderPairExplanationCard(a, b, cmp, indexLabel = "", idAttr = "") {
    const op = cmp.order === 0 ? "=" : cmp.order < 0 ? "<" : ">";
    return `
      <div class="pair-card" ${idAttr ? `id="${esc(idAttr)}"` : ""}>
        <div class="pair-top">
          ${indexLabel ? `<strong>${esc(indexLabel)}</strong>` : ""}
          <span class="pair-label-box">${renderHighlightedCall(a.raw || a.display, cmp.highlight_a)}</span>
          <span class="pair-op" aria-hidden="true">${op}</span>
          <span class="pair-label-box">${renderHighlightedCall(b.raw || b.display, cmp.highlight_b)}</span>
          <span class="rule-badge">${esc(cmp.rule_label || cmp.rule)}</span>
        </div>
        <div class="pair-short">${esc(cmp.short_reason)}</div>
        <p class="pair-explanation">${esc(cmp.explanation)}</p>
      </div>
    `;
  }

  return {
    esc,
    renderFacetLegend,
    renderColoredCall,
    renderHighlightedCall,
    renderBookshelf,
    renderPairExplanationCard,
  };
})();
