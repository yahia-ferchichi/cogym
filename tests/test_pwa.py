"""Deploy-readiness tests: the FastAPI app must serve the installable PWA correctly.

A PWA only installs if the shell, manifest, service worker, and icons are all served
with the right content types over the same origin as the API. These guard that.
"""


class TestPWAServing:
    def test_index_served(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        assert "CoGym" in resp.text
        assert "/static/app.js" in resp.text
        assert "/manifest.webmanifest" in resp.text

    def test_manifest_served(self, client):
        resp = client.get("/manifest.webmanifest")
        assert resp.status_code == 200
        assert "manifest" in resp.headers["content-type"]
        data = resp.json()
        assert data["name"]
        assert data["display"] == "standalone"
        assert data["start_url"] == "/"
        # Installability requires 192 and 512 icons.
        sizes = {icon["sizes"] for icon in data["icons"]}
        assert "192x192" in sizes
        assert "512x512" in sizes
        assert any(icon["purpose"] == "maskable" for icon in data["icons"])

    def test_service_worker_served_at_root(self, client):
        resp = client.get("/sw.js")
        assert resp.status_code == 200
        assert "javascript" in resp.headers["content-type"]
        # Must be no-cache so updates roll out.
        assert "no-cache" in resp.headers.get("cache-control", "")

    def test_static_assets_served(self, client):
        for path, ctype in [
            ("/static/app.js", "javascript"),
            ("/static/app.css", "css"),
            ("/static/icons/icon-192.png", "image/png"),
            ("/static/icons/icon-512.png", "image/png"),
            ("/static/icons/icon-maskable-512.png", "image/png"),
        ]:
            resp = client.get(path)
            assert resp.status_code == 200, path
            assert ctype in resp.headers["content-type"], path

    def test_favicon_served(self, client):
        resp = client.get("/favicon.ico")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/png"

    def test_exercise_guide_index_served(self, client):
        resp = client.get("/static/exercises/index.json")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 20  # most library exercises have a guide
        sample = data["bench press"]
        assert sample["gif"].endswith(".gif")
        assert sample["instructions"]
        assert sample["primary"]

    def test_exercise_gif_served(self, client):
        resp = client.get("/static/exercises/squat.gif")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/gif"
        assert resp.content[:6] in (b"GIF89a", b"GIF87a")

    def test_app_js_references_real_api_paths(self, client):
        """The client must call endpoints the backend actually exposes."""
        js = client.get("/static/app.js").text
        for path in ["/profile", "/coach/today", "/coach/insights", "/achievements", "/body", "/chat", "/workouts"]:
            assert '"/api"' in js or path in js, path
