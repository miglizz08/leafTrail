(() => {
  const root = document.querySelector("[data-dashboard]");
  const chartElement = document.querySelector("#dashboard-chart");
  if (!root || !chartElement || !window.ApexCharts) return;

  const formatter = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
  const dateFormatter = new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
  const labels = { daily: ["RESUMO DIÁRIO", "Gastos de Hoje"], weekly: ["RESUMO SEMANAL", "Gastos da Semana"], monthly: ["EVOLUÇÃO", "Evolução Mensal"] };
  const BRAND_PURPLE = themeValue("--accent-primary");
  const CATEGORY_COLORS = Object.freeze({
    alimentacao: "--category-food",
    contas_assinaturas: "--category-bills",
    transporte: "--category-transport",
    lazer: "--category-leisure",
    saude: "--category-health",
    compras: "--category-shopping",
    outros: "--category-other",
  });
  const currentDay = new Date(new Date().toLocaleString("en-US", { timeZone: "America/Sao_Paulo" })).getDate();
  const initialWeek = Math.min(Math.ceil(currentDay / 7), 4);
  const state = {
    period: "daily",
    week: initialWeek,
    committedPeriod: "daily",
    committedWeek: initialWeek,
    rangeLabel: "",
    chart: null,
    request: 0,
  };
  const tableBody = document.querySelector(".tabela-gastos tbody");
  const tableTitle = document.querySelector("[data-summary-title]");
  const rangeLabel = document.querySelector("[data-range-label]");
  let activeDashboardData = null;

  function themeValue(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  function setText(selector, value) {
    const element = document.querySelector(selector);
    if (element) element.textContent = value;
  }

  function formatExpenseCount(count) {
    return `${count} ${count === 1 ? "lançamento" : "lançamentos"}`;
  }

  function categoryColor(category) {
    return themeValue(CATEGORY_COLORS[category] || CATEGORY_COLORS.outros);
  }

  function setCategoryBadgeColor(badge, category) {
    badge.dataset.category = category;
    badge.style.setProperty("--category-color", categoryColor(category));
  }

  function applyCategoryBadgeColors() {
    document.querySelectorAll(".badge-simples[data-category]").forEach((badge) => {
      setCategoryBadgeColor(badge, badge.dataset.category);
    });
  }

  function setActivePeriod(period) {
    root.querySelectorAll("[data-period]").forEach((button) => {
      const active = button.dataset.period === period;
      button.setAttribute("aria-pressed", String(active));
    });
  }

  function updateTable(data) {
    if (!tableBody) return;
    tableBody.replaceChildren();
    tableTitle.textContent = data.table_mode === "categories" ? `Categorias — ${data.range_label}` : labels[state.period][1];
    const head = document.querySelector("[data-table-head-row]");

    if (data.table_mode === "categories") {
      head.innerHTML = '<th>Categoria</th><th>Impacto %</th><th class="column-value">Total</th>';
      data.categories.forEach((category) => {
        const row = document.createElement("tr");
        const share = data.total ? (category.total / data.total) * 100 : 0;
        row.innerHTML = '<td></td><td class="impact-cell"><span></span><div class="impact-track"><span></span></div></td><td class="valor"></td>';
        const badge = document.createElement("span");
        badge.className = "badge-simples";
        badge.textContent = category.label;
        setCategoryBadgeColor(badge, category.key);
        row.cells[0].append(badge);
        row.cells[1].firstElementChild.textContent = `${share.toFixed(1)}%`;
        const track = row.cells[1].querySelector(".impact-track");
        track.style.setProperty("--category-color", categoryColor(category.key));
        track.firstElementChild.style.width = `${share.toFixed(2)}%`;
        row.cells[2].textContent = formatter.format(category.total);
        tableBody.append(row);
      });
      if (!data.categories.length) tableBody.innerHTML = '<tr><td colspan="3">Sem gastos nesta semana.</td></tr>';
      if (window.refreshExpenseTableFilter) window.refreshExpenseTableFilter();
      return;
    }

    head.innerHTML = '<th class="column-date"><button type="button" class="table-sort" data-sort="date">Data <span aria-hidden="true"></span></button></th><th class="column-description">Descrição</th><th class="column-category">Categoria</th><th class="column-value"><button type="button" class="table-sort" data-sort="amount">Valor <span aria-hidden="true"></span></button></th><th class="column-actions">Ações</th>';
    data.expenses.forEach((expense) => {
      const row = document.createElement("tr");
      row.dataset.expenseRow = "";
      row.dataset.description = expense.description === "Sem descrição" ? "" : expense.description;
      row.dataset.category = expense.category;
      row.dataset.amount = expense.amount;
      row.dataset.date = expense.date;
      const expenseDate = expense.date.split("-").reverse().join("/");
      row.innerHTML = '<td class="column-date"></td><td class="description-cell"></td><td class="column-category"></td><td class="valor"></td><td class="acoes"></td>';
      row.cells[0].textContent = expenseDate;
      const description = document.createElement("span");
      description.className = "expense-description";
      description.textContent = expense.description;
      const mobileMeta = document.createElement("span");
      mobileMeta.className = "mobile-expense-meta";
      const mobileDate = document.createElement("time");
      mobileDate.textContent = expenseDate;
      const mobileCategory = document.createElement("span");
      mobileCategory.className = "badge-simples";
      mobileCategory.dataset.category = expense.category;
      mobileCategory.textContent = expense.category_label;
      setCategoryBadgeColor(mobileCategory, expense.category);
      mobileMeta.append(mobileDate, mobileCategory);
      row.cells[1].append(description, mobileMeta);
      const categoryBadge = document.createElement("span");
      categoryBadge.className = "badge-simples";
      categoryBadge.dataset.category = expense.category;
      categoryBadge.textContent = expense.category_label;
      setCategoryBadgeColor(categoryBadge, expense.category);
      row.cells[2].append(categoryBadge);
      row.cells[3].textContent = formatter.format(expense.amount);
      const edit = document.createElement("button");
      edit.className = "action-btn btn-edit";
      edit.type = "button";
      edit.setAttribute("aria-label", "Editar gasto");
      edit.dataset.editTrigger = "";
      edit.dataset.expenseId = expense.id;
      edit.dataset.expenseDescription = expense.description === "Sem descrição" ? "" : expense.description;
      edit.dataset.expenseAmount = expense.amount;
      edit.dataset.expenseCategory = expense.category;
      edit.dataset.expenseDate = expense.date;
      edit.innerHTML = '<i class="fa-solid fa-pen" aria-hidden="true"></i>';
      const remove = document.createElement("button");
      remove.className = "action-btn btn-delete";
      remove.type = "button";
      remove.setAttribute("aria-label", "Excluir gasto");
      remove.dataset.deleteTrigger = "";
      remove.dataset.expenseId = expense.id;
      remove.dataset.expenseName = expense.description;
      remove.innerHTML = '<i class="fa-solid fa-trash" aria-hidden="true"></i>';
      row.cells[4].append(edit, remove);
      tableBody.append(row);
    });
    if (!data.expenses.length) tableBody.innerHTML = '<tr><td colspan="5">Nenhum gasto neste período.</td></tr>';
    if (window.refreshExpenseTableFilter) window.refreshExpenseTableFilter();
  }

  function drawChart(data) {
    activeDashboardData = data;
    const chartText = themeValue("--text-secondary");
    const tooltipTheme = document.documentElement.dataset.theme === "light" ? "light" : "dark";
    const hasChartData = data.chart.some((item) => Number(item.value) > 0);
    const chartData = hasChartData ? data.chart : [];
    const monthLabels = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
    const chartLabels = state.period === "monthly"
      ? chartData.map((item) => {
        const month = Number(String(item.label).match(/(?:^|-)(\d{1,2})$/)?.[1]);
        return month >= 1 && month <= 12 ? monthLabels[month - 1] : item.label;
      })
      : chartData.map((item) => item.label);
    const weeklyLabels = chartData.map((item, index) => {
      const match = String(item.label).match(/^Sem\s*(\d+)/i);
      return { display: match ? `Sem ${match[1]}` : `Sem ${index + 1}`, original: item.label };
    });
    document.querySelector(".dashboard-chart-wrap").classList.toggle("is-empty", !hasChartData);
    const shared = {
      chart: { type: state.period === "daily" ? "donut" : state.period === "weekly" ? "bar" : "area", height: hasChartData ? Math.max(260, Math.min(340, chartElement.clientWidth || 290)) : 164, width: "100%", background: "transparent", foreColor: chartText, toolbar: { show: false }, animations: { enabled: true, speed: 350 }, events: {
        dataPointSelection: (_event, _context, config) => { if (state.period === "weekly" && config.dataPointIndex >= 0) { state.week = config.dataPointIndex + 1; loadPeriod("weekly", state.week); } },
      } },
      dataLabels: { enabled: false },
      grid: { borderColor: "transparent", xaxis: { lines: { show: false } }, yaxis: { lines: { show: false } } },
      tooltip: { theme: tooltipTheme, y: { formatter: (value) => formatter.format(value) } },
      noData: { text: "Sem gastos neste período", align: "center", verticalAlign: "middle", style: { color: chartText, fontSize: "14px", fontFamily: "inherit" } },
    };

    let options;
    if (state.period === "daily") {
      const dailyChart = Number(data.total) > 0 ? chartData : [];
      const colorsByLabel = new Map(data.categories.map((category) => [category.label, categoryColor(category.key)]));
      options = { ...shared, colors: dailyChart.map((item) => colorsByLabel.get(item.label) || categoryColor("outros")), series: dailyChart.map((item) => item.value), labels: dailyChart.map((item) => item.label), legend: { position: "bottom", fontSize: "13px", fontWeight: 500, formatter: (name, opts) => `${name} · ${formatter.format(opts.w.globals.series[opts.seriesIndex])}${opts.w.globals.series.length === 1 ? " · 100%" : ""}`, labels: { colors: chartText }, markers: { radius: 8 } }, stroke: { width: 3, colors: [themeValue("--bg-surface")] }, plotOptions: { pie: { donut: { size: "75%", labels: { show: false } } } } };
    } else if (state.period === "weekly") {
      options = { ...shared, colors: chartData.map((_item, index) => index === state.week - 1 ? BRAND_PURPLE : themeValue("--accent-chart-muted")), series: [{ name: "Gastos", data: chartData.map((item) => item.value) }], xaxis: { categories: weeklyLabels.map((item) => item.display), axisBorder: { show: false }, axisTicks: { show: false } }, tooltip: { ...shared.tooltip, x: { formatter: (_value, opts) => weeklyLabels[opts.dataPointIndex]?.original || _value } }, yaxis: { show: false }, plotOptions: { bar: { borderRadius: 10, columnWidth: "42%", distributed: true } }, states: { active: { filter: { type: "none" } }, hover: { filter: { type: "lighten", value: 0.08 } } }, legend: { show: false } };
    } else {
      options = { ...shared, colors: [BRAND_PURPLE], series: [{ name: "Gastos", data: chartData.map((item) => item.value) }], xaxis: { categories: chartLabels, crosshairs: { show: true, stroke: { color: themeValue("--accent-chart-crosshair"), width: 1, dashArray: 4 } }, axisBorder: { show: false }, axisTicks: { show: false } }, yaxis: { show: false }, stroke: { curve: "smooth", width: 3, colors: [BRAND_PURPLE] }, markers: { size: 0, colors: [BRAND_PURPLE], strokeColors: themeValue("--bg-surface"), strokeWidth: 3, hover: { size: 8, sizeOffset: 3 } }, tooltip: { ...shared.tooltip, marker: { show: true, fillColors: [BRAND_PURPLE] } }, fill: { type: "solid", opacity: 0.18, colors: [BRAND_PURPLE] }, legend: { show: false } };
    }

    if (state.chart) state.chart.destroy();
    state.chart = new ApexCharts(chartElement, options);
    state.chart.render();
    const donutCenter = document.querySelector("[data-donut-center]");
    if (state.period === "daily") updateDonutCenter(data);
    else if (donutCenter) donutCenter.hidden = true;
  }

  function updateDonutCenter(data) {
    const center = document.querySelector("[data-donut-center]");
    if (!center) return;
    const hasExpenses = Number(data.total) > 0 && data.chart.some((item) => Number(item.value) > 0);
    center.hidden = !hasExpenses;
    if (!hasExpenses) return;
    setText("[data-donut-label]", "Total hoje");
    setText("[data-donut-value]", formatter.format(data.total));
  }

  async function loadPeriod(period, week = state.week) {
    const requestId = ++state.request;
    const chartCard = document.querySelector(".dashboard-chart-card");
    chartCard?.classList.add("is-loading");
    state.period = period;
    state.week = week;
    setText("[data-chart-eyebrow]", labels[period][0]);
    setText("[data-chart-title]", labels[period][1]);
    setText("[data-range-label]", "Carregando…");
    rangeLabel.hidden = period === "daily";
    const hint = document.querySelector("[data-chart-hint]");
    hint.hidden = period !== "weekly";
    try {
      const response = await fetch(`/api/dashboard?period=${period}&week=${week}`, { headers: { Accept: "application/json" } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Falha ao carregar o dashboard.");
      if (requestId !== state.request) return;
      setText("[data-range-label]", data.range_label);
      const changeBadge = document.querySelector("[data-period-change]");
      changeBadge.hidden = period !== "monthly" || data.month_change_pct === null;
      if (!changeBadge.hidden) {
        const change = data.month_change_pct;
        changeBadge.textContent = `${change > 0 ? "+" : ""}${change.toFixed(1)}% vs. mês anterior`;
        changeBadge.classList.toggle("is-negative", change < 0);
      }
      setText("[data-table-count]", formatExpenseCount(data.expense_count));
      setActivePeriod(period);
      document.querySelector(`[data-kpi-total="${period}"]`).textContent = formatter.format(data.total);
      if (period === "monthly") setText("[data-monthly-header-total]", `Total do mês: ${formatter.format(data.total)}`);
      document.querySelector(`[data-kpi-count="${period}"]`).textContent = formatExpenseCount(data.expense_count);
      updateTable(data);
      drawChart(data);
      chartCard?.classList.remove("is-loading");
      state.rangeLabel = data.range_label;
      state.committedPeriod = period;
      state.committedWeek = week;
    } catch (error) {
      if (requestId === state.request) {
        chartCard?.classList.remove("is-loading");
        state.period = state.committedPeriod;
        state.week = state.committedWeek;
        setActivePeriod(state.committedPeriod);
        setText("[data-chart-eyebrow]", labels[state.committedPeriod][0]);
        setText("[data-chart-title]", labels[state.committedPeriod][1]);
        setText("[data-range-label]", state.rangeLabel);
        rangeLabel.hidden = state.committedPeriod === "daily";
        hint.hidden = state.committedPeriod !== "weekly";
        const row = document.createElement("tr");
        const cell = document.createElement("td");
        cell.colSpan = 5;
        cell.textContent = error.message;
        row.append(cell);
        tableBody.replaceChildren(row);
      }
    }
  }

  root.addEventListener("click", (event) => {
    const tab = event.target.closest("[data-period]");
    if (tab) {
      setActivePeriod(tab.dataset.period);
      loadPeriod(tab.dataset.period, tab.dataset.period === "weekly" ? initialWeek : 1);
    }
  });
  window.addEventListener("leaftrail:themechange", () => {
    applyCategoryBadgeColors();
    if (activeDashboardData) drawChart(activeDashboardData);
  });
  applyCategoryBadgeColors();
  Promise.all(["daily", "weekly", "monthly"].map(async (period) => {
    try {
      const response = await fetch(`/api/dashboard?period=${period}&week=${period === "weekly" ? initialWeek : 1}`);
      if (!response.ok) return;
      const data = await response.json();
      document.querySelector(`[data-kpi-total="${period}"]`).textContent = formatter.format(data.total);
      if (period === "monthly") setText("[data-monthly-header-total]", `Total do mês: ${formatter.format(data.total)}`);
      document.querySelector(`[data-kpi-count="${period}"]`).textContent = formatExpenseCount(data.expense_count);
    } catch (_error) {
      // A primeira carga do período ativo exibe o erro no painel.
    }
  }));
  loadPeriod("daily", initialWeek);
})();
