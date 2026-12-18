(() => {
  const dialog = document.querySelector(".edit-dialog");
  const form = dialog?.querySelector("[data-edit-form]");
  if (!dialog || !form) return;
  const fields = {
    descricao: form.querySelector("#edit-description"),
    valor: form.querySelector("#edit-amount"),
    categoria: form.querySelector("#edit-category"),
    data: form.querySelector("#edit-date"),
  };
  const clearErrors = () => form.querySelectorAll("[data-edit-error]").forEach((node) => { node.textContent = ""; });
  const close = () => { clearErrors(); dialog.close(); };
  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-edit-trigger]");
    if (!trigger) return;
    fields.descricao.value = trigger.dataset.expenseDescription || "";
    fields.valor.value = trigger.dataset.expenseAmount || "";
    fields.categoria.value = trigger.dataset.expenseCategory || "";
    fields.data.value = trigger.dataset.expenseDate || "";
    form.action = `/gastos/${encodeURIComponent(trigger.dataset.expenseId)}/editar`;
    clearErrors();
    document.querySelectorAll("dialog[open]").forEach((openDialog) => {
      if (openDialog !== dialog) openDialog.close("cancel");
    });
    dialog.showModal();
    fields.descricao.focus();
  });
  dialog.addEventListener("click", (event) => { if (event.target === dialog) close(); });
  dialog.querySelectorAll("[data-edit-close]").forEach((button) => button.addEventListener("click", close));
  dialog.addEventListener("cancel", (event) => { event.preventDefault(); close(); });
  form.addEventListener("submit", (event) => {
    clearErrors();
    const errors = {};
    if (!fields.descricao.value.trim()) errors.descricao = "Informe uma descrição.";
    if (!Number.isFinite(Number(fields.valor.value)) || Number(fields.valor.value) <= 0) errors.valor = "Informe um valor positivo.";
    if (!fields.categoria.value) errors.categoria = "Selecione uma categoria.";
    if (!fields.data.value || Number.isNaN(Date.parse(`${fields.data.value}T00:00:00`))) errors.data = "Informe uma data válida.";
    Object.entries(errors).forEach(([name, message]) => { form.querySelector(`[data-edit-error="${name}"]`).textContent = message; });
    if (Object.keys(errors).length) { event.preventDefault(); fields[Object.keys(errors)[0]].focus(); }
  });
})();
