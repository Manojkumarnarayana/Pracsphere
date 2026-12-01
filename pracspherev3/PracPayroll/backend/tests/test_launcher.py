"""Top-bar app grid: GET /api/launcher forwards the person's token to PracHub's catalogue."""


def test_launcher_needs_sign_in(http):
    assert http.get("/api/launcher").status_code == 401


def test_launcher_lists_tiles_with_section_urls(http, login, hub):
    hub.catalogue = [
        {"app_key": "pracgst", "name": "PracGST", "description": "GST returns", "icon": "receipt",
         "web_url": "https://gst.example/", "status": "up", "category": "compliance",
         "nav": [{"label": "Returns", "path": "/returns", "min_level": "viewer"},
                 {"label": "Portal", "url": "https://gst.example/portal"}, {"path": "/no-label"}]},
    ]
    h = login("member")
    r = http.get("/api/launcher", headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    tile = body["tiles"][0]
    assert tile["name"] == "PracGST" and tile["category"] == "compliance"
    assert tile["nav"] == [{"label": "Returns", "url": "https://gst.example/returns"},
                           {"label": "Portal", "url": "https://gst.example/portal"}]
    assert hub.catalogue_tokens == [h["Authorization"].split(" ", 1)[1]]  # the person's own token, not a service key


def test_launcher_when_hub_is_down(http, login, hub):
    hub.down = True
    r = http.get("/api/launcher", headers=login("viewer"))
    assert r.status_code == 200
    assert r.json() == {"available": False, "tiles": [], "hub_url": None}
