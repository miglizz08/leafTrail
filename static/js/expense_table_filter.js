(() => {
  const table = document.querySelector(".tabela-gastos");
  const tools = document.querySelector("[data-expense-tools]");
  if (!table || !tools) return;
  const search = tools.querySelector("[data-expense-search]");
  const category = tools.querySelector("[data-expense-category-filter]");
  let sortKey = "";
  let sortDirection = 1;
  let applying = false;
  let emptyRow = null;
  const normalize = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const rows = () => [...table.tBodies[0].querySelectorAll("tr[data-expense-row]")];
  const countBadge = document.querySelector("[data-table-count]");
  const updateVisibleCount = (count, categorySummary = false) => {
    if (!countBadge) return;
    countBadge.textContent = categorySummary
      ? `${count} ${count === 1 ? "categoria" : "categorias"}`
      : `${count} ${count === 1 ? "lançamento" : "lançamentos"}`;
  };
  const apply = () => {
    if (applying) return;
    applying = true;
    const query = normalize(search.value.trim());
    const selected = category.value;
    const body = table.tBodies[0];
    const currentRows = rows();
    currentRows.forEach((row) => { row.hidden = !( (!query || normalize(row.dataset.description || "").includes(query)) && (!selected || row.dataset.category === selected) ); });
    if (sortKey) {
      currentRows.sort((a, b) => { const left = sortKey === "amount" ? Number(a.dataset.amount) : a.dataset.date; const right = sortKey === "amount" ? Number(b.dataset.amount) : b.dataset.date; return (left > right ? 1 : left < right ? -1 : 0) * sortDirection; }).forEach((row) => body.append(row));
    }
    const visible = currentRows.some((row) => !row.hidden);
    if (!visible && currentRows.length) {
      if (!emptyRow) { emptyRow = document.createElement("tr"); emptyRow.dataset.filterEmpty = ""; emptyRow.innerHTML = '<td colspan="5">Nenhum lançamento encontrado.</td>'; body.append(emptyRow); }
    } else if (emptyRow) { emptyRow.remove(); emptyRow = null; }
    const listed = currentRows.length
      ? currentRows.filter((row) => !row.hidden).length
      : [...body.querySelectorAll("tr")].filter((row) => !row.hidden && !row.dataset.filterEmpty && !row.querySelector(".empty-state")).length;
    updateVisibleCount(listed, !currentRows.length && listed > 0 && Boolean(body.querySelector(".badge-simples")));
    applying = false;
  };
  search.addEventListener("input", apply);
  category.addEventListener("change", apply);
  table.addEventListener("click", (event) => {
    const button = event.target.closest("[data-sort]");
    if (!button) return;
    sortDirection = sortKey === button.dataset.sort ? sortDirection * -1 : 1;
    sortKey = button.dataset.sort;
    table.querySelectorAll("[data-sort]").forEach((item) => {
      item.querySelector("span").textContent = item === button ? (sortDirection === 1 ? " ▲" : " ▼") : "";
      item.closest("th").setAttribute("aria-sort", item === button ? (sortDirection === 1 ? "ascending" : "descending") : "none");
    });
    apply();
  });
  window.refreshExpenseTableFilter = apply;
  apply();
})();
