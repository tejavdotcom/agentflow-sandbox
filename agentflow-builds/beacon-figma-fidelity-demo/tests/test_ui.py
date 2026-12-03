from fastapi.testclient import TestClient

from app.main import app


def test_html_and_self_hosted_font_are_served():
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")
        assert '<dialog id="declare-dialog"' in response.text
        assert 'id="response-form"' in response.text
        font = client.get("/static/inter.css")
        assert font.status_code == 200
        assert "data:font/woff2;base64," in font.text


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}
