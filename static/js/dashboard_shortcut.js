(() => {
  const addExpense = document.querySelector(".dashboard-add");
  if (!addExpense) return;
  document.addEventListener("keydown", (event) => {
    if (event.key.toLowerCase() !== "n" || event.ctrlKey || event.altKey || event.metaKey) return;
    const target = event.target;
    if (target instanceof Element && (target.closest("input, textarea, select, [contenteditable='true']") || target.isContentEditable)) return;
    if (document.querySelector("dialog[open]")) return;
    if ([...document.querySelectorAll(".expense-modal, [role='dialog']")].some((overlay) => {
      const style = getComputedStyle(overlay);
      return !overlay.hidden && overlay.getAttribute("aria-hidden") !== "true" && style.display !== "none" && style.visibility !== "hidden" && Number(style.opacity) > 0;
    })) return;
    event.preventDefault();
    document.dispatchEvent(new CustomEvent("leaftrail:open-new-expense"));
  });
})();
