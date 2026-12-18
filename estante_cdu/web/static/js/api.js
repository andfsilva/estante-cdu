/**
 * Cliente HTTP simples para a API Flask da Estante CDU (BU/UFSC).
 */
window.EstanteAPI = (function () {
  async function request(path, options = {}) {
    const resp = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.error || `Erro HTTP ${resp.status}`);
    }
    return data;
  }

  return {
    health: () => request("/api/health"),
    ladder: () => request("/api/ladder"),
    lessons: () => request("/api/lessons"),
    references: () => request("/api/references"),
    sort: (items) => request("/api/sort", { method: "POST", body: JSON.stringify({ items }) }),
    compare: (a, b) => request("/api/compare", { method: "POST", body: JSON.stringify({ a, b }) }),
    where: (callNumber, radius = 3) =>
      request("/api/where", { method: "POST", body: JSON.stringify({ call_number: callNumber, radius }) }),
    cart: (entries, opts = {}) =>
      request("/api/cart", { method: "POST", body: JSON.stringify({ entries, ...opts }) }),
    audit: (entries, opts = {}) =>
      request("/api/audit", { method: "POST", body: JSON.stringify({ entries, ...opts }) }),
    generateExercise: (mode, level) =>
      request(`/api/exercises/generate?mode=${encodeURIComponent(mode)}&level=${encodeURIComponent(level)}`),
    checkCartExercise: (userOrder) =>
      request("/api/exercises/check-cart", { method: "POST", body: JSON.stringify({ user_order: userOrder }) }),
  };
})();
