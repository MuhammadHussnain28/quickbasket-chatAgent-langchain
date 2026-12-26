"""Web page tests (W8): served by our backend, with no secrets and only our own scripts."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.test_api import Backend

WEB = Path(__file__).resolve().parent.parent / "web"
FILES = ["index.html", "tokens.css", "base.css", "style.css", "api.js", "render.js", "app.js"]


@pytest.fixture
def backend(tmp_path: Path) -> Backend:
    return Backend(tmp_path, ["Hello"])


def test_page_and_its_files_are_served(backend: Backend) -> None:
    assert "QuickBasket" in backend.http.get("/").text
    for name in FILES[1:]:
        assert backend.http.get(f"/{name}").status_code == 200


def test_api_still_works_next_to_the_page(backend: Backend) -> None:
    assert backend.http.get("/api/health").json() == {"status": "ok"}
    assert backend.http.get("/docs").status_code == 200
    assert backend.http.get("/api/unknown").status_code == 404


@pytest.mark.parametrize("path", ["/.env", "/../.env", "/%2e%2e/.env", "/..%2f.env"])
def test_files_outside_the_page_are_never_served(backend: Backend, path: str) -> None:
    assert backend.http.get(path).status_code == 404


def test_W8a_no_file_holds_a_secret() -> None:
    names = ["AIza", "gsk_", "pcsk_", "API_KEY", "QB-SECRET", "PINECONE", "GROQ"]
    for path in WEB.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert not [name for name in names if name in text], path.name


def test_W8b_only_own_scripts_and_own_address() -> None:
    page = (WEB / "index.html").read_text(encoding="utf-8")
    assert "script-src 'self'" in page
    assert "connect-src 'self'" in page
    scripts = re.findall(r"<script[^>]*>", page)
    assert scripts
    assert all('src="' in tag and "//" not in tag for tag in scripts)
    assert not re.search(r"\son\w+=", page)


def test_W2b_text_is_never_added_as_html() -> None:
    for path in WEB.glob("*.js"):
        code = path.read_text(encoding="utf-8")
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(", code)
