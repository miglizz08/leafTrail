(() => {
  const dialog = document.querySelector(".delete-dialog");
  if (!dialog) return;

  let pendingForm = null;
  const expenseName = dialog.querySelector("[data-delete-expense-name]");

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-delete-trigger], [data-expense-id]");
    if (!trigger) return;

    pendingForm = trigger.closest("form[data-delete-form]");
    if (!pendingForm && trigger.dataset.expenseId) {
      pendingForm = document.createElement("form");
      pendingForm.method = "post";
      pendingForm.action = `/gastos/${encodeURIComponent(trigger.dataset.expenseId)}/excluir`;
      pendingForm.dataset.temporaryDeleteForm = "true";
      const csrfToken = document.querySelector('form.logout-form input[name="csrf_token"]')?.value;
      if (csrfToken) {
        const csrfInput = document.createElement("input");
        csrfInput.type = "hidden";
        csrfInput.name = "csrf_token";
        csrfInput.value = csrfToken;
        pendingForm.append(csrfInput);
      }
      document.body.append(pendingForm);
    }
    if (!pendingForm) return;

    expenseName.textContent = pendingForm.dataset.expenseName || trigger.dataset.expenseName || "este gasto";
    dialog.showModal();
  });

  dialog.addEventListener("close", () => {
    const formToSubmit = pendingForm;
    pendingForm = null;
    if (!formToSubmit) return;
    if (dialog.returnValue === "confirm") {
      formToSubmit.requestSubmit();
    } else if (formToSubmit.dataset.temporaryDeleteForm) {
      formToSubmit.remove();
    }
  });
})();
