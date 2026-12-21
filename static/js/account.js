(function () {
  'use strict';
  const tabs = Array.from(document.querySelectorAll('[data-account-tab]'));
  const panels = { email: document.getElementById('panel-email'), password: document.getElementById('panel-password') };
  function activate(name) { tabs.forEach((tab) => { const active = tab.dataset.accountTab === name; tab.setAttribute('aria-selected', active); }); Object.entries(panels).forEach(([key, panel]) => { if (panel) panel.hidden = key !== name; }); }
  tabs.forEach((tab, index) => tab.addEventListener('click', () => activate(tab.dataset.accountTab)) || tab.addEventListener('keydown', (event) => { if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') { event.preventDefault(); const next = event.key === 'ArrowRight' ? (index + 1) % tabs.length : (index - 1 + tabs.length) % tabs.length; tabs[next].focus(); activate(tabs[next].dataset.accountTab); } }));
  document.querySelectorAll('.password-toggle').forEach((button) => button.addEventListener('click', () => { const input = button.parentElement.querySelector('input'); const shown = input.type === 'text'; input.type = shown ? 'password' : 'text'; button.setAttribute('aria-pressed', String(!shown)); button.setAttribute('aria-label', shown ? 'Mostrar senha' : 'Ocultar senha'); button.querySelector('i').classList.toggle('fa-eye', shown); button.querySelector('i').classList.toggle('fa-eye-slash', !shown); }));
}());
