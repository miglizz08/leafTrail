from datetime import date
from threading import Thread

import pytest
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

import app as app_module
from database.connection import init_db


@pytest.fixture
def live_app(monkeypatch, tmp_path):
    database_path = tmp_path / "e2e" / "expenses.db"
    init_db(database_path)
    monkeypatch.setitem(app_module.app.config, "DATABASE_PATH", str(database_path))
    monkeypatch.setitem(app_module.app.config, "TESTING", True)

    server = make_server("127.0.0.1", 0, app_module.app, threaded=True)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=5)


def test_user_can_create_edit_and_delete_expense(live_app):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        try:
            page.goto(f"{live_app}/cadastro")
            page.locator("#nome").fill("Usuario de teste")
            page.locator("#email").fill("teste@example.com")
            page.locator("#senha").fill("senha-segura-123")
            page.get_by_role("button", name="Criar conta").click()
            expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()

            page.goto(f"{live_app}/novo-gasto")
            page.locator("#descricao").fill("Almoço de teste")
            page.locator("#valor").fill("35,50")
            page.locator("#categoria").select_option("alimentacao")
            page.locator("#data").fill(date.today().isoformat())
            page.get_by_role("button", name="Salvar Gasto").click()
            expect(page.get_by_role("status")).to_have_text("Gasto registrado com sucesso!")

            page.goto(live_app)
            expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
            expect(page.get_by_text("Almoço de teste")).to_be_visible()
            expect(page.get_by_text("R$ 35,50").first).to_be_visible()

            page.get_by_role("button", name="Editar gasto").click()
            edit_dialog = page.get_by_role("dialog", name="Editar Gasto")
            expect(edit_dialog).to_be_visible()
            edit_dialog.locator("#edit-description").fill("Almoço atualizado")
            edit_dialog.locator("#edit-amount").fill("42.00")
            edit_dialog.get_by_role("button", name="Salvar Alterações").click()
            expect(page.get_by_text("Almoço atualizado")).to_be_visible()
            expect(page.get_by_role("cell", name="R$ 42,00")).to_be_visible()

            page.get_by_role("button", name="Excluir gasto").click()
            delete_dialog = page.get_by_role("dialog", name="Excluir gasto?")
            expect(delete_dialog).to_be_visible()
            delete_dialog.get_by_role("button", name="Excluir").click()
            expect(page.get_by_role("cell", name="Nenhum gasto neste período.")).to_be_visible()
            expect(page.locator('[data-kpi-total="daily"]')).to_have_text("R$ 0,00")
        finally:
            browser.close()
