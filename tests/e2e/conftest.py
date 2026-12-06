# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Fixtures for end-to-end tests.

A real server runs in a background thread with temporary databases and
the synthetic demo data, and Playwright drives a headless Chromium browser
against it. CSRF protection is switched ON here, exactly as in production,
so the browser has to use the real forms.
"""

import threading
from types import SimpleNamespace

import pytest
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from app.cli import DEMO_PASSWORDS
from tests.conftest import build_app

ACCOUNTS = {
    "admin": ("admin@example.ac.uk", DEMO_PASSWORDS["admin"]),
    "kiran": ("kiran.rao@example.ac.uk", DEMO_PASSWORDS["staff"]),
    "lee": ("lee.park@example.ac.uk", DEMO_PASSWORDS["staff"]),
    "asha": ("asha.verma@student.example.ac.uk", DEMO_PASSWORDS["student"]),
    "ben": ("ben.cole@student.example.ac.uk", DEMO_PASSWORDS["student"]),
    "chen": ("chen.wei@student.example.ac.uk", DEMO_PASSWORDS["student"]),
}


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    app = build_app(tmp_path_factory.mktemp("e2e"), WTF_CSRF_ENABLED=True)
    seeded = app.test_cli_runner().invoke(args=["seed-demo"])
    assert "Demo data loaded" in seeded.output
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield SimpleNamespace(url=f"http://127.0.0.1:{server.server_port}", app=app)
    server.shutdown()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


@pytest.fixture
def new_page(browser):
    """Each call gives a page in a fresh browser context (separate cookies),
    like a different person on a different computer."""
    contexts = []

    def _new_page(width=1280, height=900):
        context = browser.new_context(viewport={"width": width, "height": height})
        contexts.append(context)
        return context.new_page()

    yield _new_page
    for context in contexts:
        context.close()


def log_in(page, server, who, password=None):
    email, default_password = ACCOUNTS.get(who, (who, None))
    page.goto(server.url + "/auth/login")
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password", exact=True).fill(password or default_password)
    page.get_by_role("button", name="Log in").click()
