(() => {
  const modal = document.querySelector("[data-new-expense-modal]");
  const form = document.querySelector("#new-expense-form");
  if (!modal || !form) return;
  const closeButtons = modal.querySelectorAll("[data-new-expense-close]");
  const error = modal.querySelector("[data-new-expense-error]");
  const dateField = form.querySelector("[name=data]");
  if (dateField && !/^\d{4}-\d{2}-\d{2}$/.test(dateField.value)) {
    const now = new Date();
    dateField.value = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  }
  let previousOverflow = "";
  const close = () => {
    modal.hidden = true;
    modal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = previousOverflow;
  };
  const open = () => {
    document.querySelectorAll("dialog[open]").forEach((dialog) => dialog.close("cancel"));
    previousOverflow = document.body.style.overflow;
    modal.hidden = false;
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    form.querySelector("input:not([type=hidden])")?.focus();
  };
  document.addEventListener("leaftrail:open-new-expense", open);
  document.querySelectorAll(".dashboard-add").forEach((link) => link.addEventListener("click", (event) => {
    if (!document.querySelector("[data-dashboard]")) return;
    event.preventDefault();
    open();
  }));
  closeButtons.forEach((button) => button.addEventListener("click", close));
  modal.addEventListener("click", (event) => { if (event.target === modal) close(); });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !modal.hidden) close();
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.hidden = true;
    try {
      const response = await fetch(form.action, { method: "POST", body: new FormData(form), redirect: "follow" });
      if (!response.ok) throw new Error("Não foi possível salvar o gasto.");
      close();
      window.location.reload();
    } catch (submissionError) {
      error.textContent = submissionError.message;
      error.hidden = false;
    }
  });
})();
