(() => {
  const addExpense = document.querySelector(".dashboard-add");
  if (!addExpense) return;
  document.addEventListener("keydown", (event) => {
    if (event.key.toLowerCase() !== "n" || event.ctrlKey || event.altKey || event.metaKey) return;
    const target = event.target;
    if (target instanceof Element && (target.closest("input, textarea, select, [contenteditable='true']") || target.isContentEditable)) return;
    if (document.querySelector("dialog[open]")) return;
    event.preventDefault();
    window.location.assign(addExpense.href);
  });
})();
