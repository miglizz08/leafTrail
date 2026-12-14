(() => {
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-password-toggle]");
    if (!button) return;

    const field = button.closest(".auth-password-field");
    const input = field?.querySelector("input[type='password'], input[type='text']");
    if (!input) return;

    const isVisible = input.type === "password";
    input.type = isVisible ? "text" : "password";
    button.setAttribute("aria-pressed", String(isVisible));
    button.setAttribute("aria-label", isVisible ? "Ocultar senha" : "Mostrar senha");
    button.title = isVisible ? "Ocultar senha" : "Mostrar senha";
    button.querySelector(".auth-eye-show").hidden = isVisible;
    button.querySelector(".auth-eye-hide").hidden = !isVisible;
    input.focus({ preventScroll: true });
  });
})();
