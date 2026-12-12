"""Port states, held ports, the /v1/tenant organization list and PAM key metadata."""
from unittest.mock import patch

from percepxion_mcp import client as cm
from percepxion_mcp import server

DEVICE = "00204A2MEB0SNZRJ4ATJVKF4RG1G8NCU"


def _port(n, status, parent=DEVICE, event=None, name="SLC-A"):
    conn = {"status": status}
    if event is not None:
        conn["event"] = event
    return {
        "name": f"Port-{n}",
        "port_number": n,
        "parent_device_id": parent,
        "parent_device_name": name,
        "connection": conn,
        "status_info": {"last_seen_time": "2026-12-12T20:00:00Z"},
    }


# ---------------------------------------------------------------------------
# list_device_ports
# ---------------------------------------------------------------------------

def test_list_device_ports_uses_parent_device_query_for_a_device_id(authed_session, httpserver):
    httpserver.expect_request("/api/v3/port/search", method="POST").respond_with_json(
        {"total": 2, "result": [_port(1, "Managed"), _port(2, "Quarantine", event="device changed")]}
    )
    with patch.object(cm, "API_BASE_URL", httpserver.url_for("/api")):
        result = server.list_device_ports(device_id=DEVICE)
    assert result["ok"] is True
    body = httpserver.log[-1][0].get_json()
    assert body["search_string"] == f"parent_device_id:{DEVICE}"
    assert [p["port_number"] for p in result["data"]["result"]] == [1, 2]
    assert result["data"]["result"][1]["connection"]["event"] == "device changed"


def test_list_device_ports_keeps_text_search_for_a_name(authed_session, httpserver):
    httpserver.expect_request("/api/v3/port/search", method="POST").respond_with_json(
        {"total": 1, "result": [_port(14, "Managed")]}
    )
    with patch.object(cm, "API_BASE_URL", httpserver.url_for("/api")):
        result = server.list_device_ports(device_id="edge-switch-01")
    assert httpserver.log[-1][0].get_json()["search_string"] == "edge-switch-01"
    assert result["data"]["result"][0]["port_number"] == 14


def test_list_device_ports_drops_other_devices_ports(authed_session, httpserver):
    httpserver.expect_request("/api/v3/port/search", method="POST").respond_with_json(
        {"total": 2, "result": [_port(1, "Managed"), _port(1, "Managed", parent="0" * 32)]}
    )
    with patch.object(cm, "API_BASE_URL", httpserver.url_for("/api")):
        result = server.list_device_ports(device_id=DEVICE)
    assert len(result["data"]["result"]) == 1
    assert result["data"]["returned"] == 1


def test_list_device_ports_status_filter(authed_session, httpserver):
    httpserver.expect_request("/api/v3/port/search", method="POST").respond_with_json(
        {"total": 3, "result": [_port(1, "Managed"), _port(2, "Quarantine"), _port(3, "Error")]}
    )
    with patch.object(cm, "API_BASE_URL", httpserver.url_for("/api")):
        result = server.list_device_ports(device_id=DEVICE, status=["quarantine", "Error"])
    assert [p["port_number"] for p in result["data"]["result"]] == [2, 3]
    assert result["data"]["status_filter"] == ["error", "quarantine"]
    assert result["data"]["total"] == 3


def test_list_device_ports_flat_status_still_filters(authed_session, httpserver):
    httpserver.expect_request("/api/v3/port/search", method="POST").respond_with_json(
        {"total": 2, "result": [
            {"name": "Port-1", "port_number": 1, "status": "Connected", "parent_device_id": DEVICE},
            {"name": "Port-2", "port_number": 2, "status": "Disconnected", "parent_device_id": DEVICE},
        ]}
    )
    with patch.object(cm, "API_BASE_URL", httpserver.url_for("/api")):
        result = server.list_device_ports(device_id=DEVICE, status="Disconnected")
    assert [p["port_number"] for p in result["data"]["result"]] == [2]


# ---------------------------------------------------------------------------
# find_held_ports
# ---------------------------------------------------------------------------

def test_find_held_ports_pages_and_filters():
    pages = [
        {"ok": True, "data": {"total": 3, "result": [
            _port(1, "Managed"), _port(2, "Quarantine", event="Device on port 2 changed", name="SLC-B"),
        ]}},
        {"ok": True, "data": {"total": 3, "result": [_port(5, "Error", parent="1" * 32, name="SLC-A")]}},
    ]
    calls = []

    def post(path, json_body=None, **_):
        calls.append(json_body)
        return pages[len(calls) - 1]

    with patch.object(server, "_api_post", side_effect=post):
        result = server.find_held_ports()
    data = result["data"]
    assert data["count"] == 2
    assert [(h["parent_device_name"], h["port_number"], h["state"]) for h in data["held_ports"]] == [
        ("SLC-A", 5, "Error"), ("SLC-B", 2, "Quarantine"),
    ]
    assert data["held_ports"][1]["event"] == "Device on port 2 changed"
    assert data["ports_scanned"] == 3
    assert data["truncated"] is False
    assert calls[0]["offset"] == 0 and calls[1]["offset"] == 2


def test_find_held_ports_custom_states_and_cap():
    page = {"ok": True, "data": {"total": 1000, "result": [_port(n, "Authenticating") for n in range(1, 101)]}}
    with patch.object(server, "_api_post", return_value=page) as post:
        result = server.find_held_ports(states=["Authenticating"], max_ports=100)
    assert post.call_count == 1
    assert result["data"]["count"] == 100
    assert result["data"]["truncated"] is True


def test_find_held_ports_api_error_passes_through():
    with patch.object(server, "_api_post", return_value={"ok": False, "error": "API error", "status_code": 500}):
        result = server.find_held_ports()
    assert result["ok"] is False


# ---------------------------------------------------------------------------
# list_organizations
# ---------------------------------------------------------------------------

def test_list_organizations_reads_the_tenant_list(authed_session, httpserver):
    httpserver.expect_request("/api/v1/tenant", method="GET").respond_with_json(
        {"count": 2, "tenants": [
            {"id": "b" * 8, "name": "Zeta Org", "description": ""},
            {"id": "a" * 8, "name": "Alpha Org", "description": "lab"},
        ]}
    )
    with patch.object(cm, "API_BASE_URL", httpserver.url_for("/api")):
        result = server.list_organizations()
    data = result["data"]
    assert data["source"] == "tenant_api"
    assert [o["name"] for o in data["organizations"]] == ["Alpha Org", "Zeta Org"]
    assert data["organizations"][0]["organization_id"] == "a" * 8
    assert data["total"] == 2


def test_list_organizations_accepts_a_bare_list(authed_session):
    with patch.object(server, "_api_get", return_value={"ok": True, "data": [{"tenant_id": "t1", "name": "One"}]}):
        result = server.list_organizations(search_query="one")
    assert result["data"]["organizations"] == [{"organization_id": "t1", "name": "One", "description": None}]


def test_list_organizations_falls_back_to_the_session(authed_session, monkeypatch):
    monkeypatch.setattr(authed_session, "permitted_organization_ids", ["org-1"], raising=False)
    with patch.object(server, "_api_get", return_value={"ok": False, "error": "x", "status_code": 404}), \
            patch.object(server, "_harvest_organization_candidates", return_value={"org-1": "Org One"}):
        result = server.list_organizations()
    assert result["data"]["source"] == "session"
    assert result["data"]["organizations"] == [{"organization_id": "org-1", "name": "Org One"}]


# ---------------------------------------------------------------------------
# list_pam_keys
# ---------------------------------------------------------------------------

_KEYS = {"total": 2, "result": [
    {"id": "k1", "name": "CPM", "key_prefix": "px-pam-AAAA", "key_type": "pam", "scope_type": "project",
     "revoked": False, "created_at": "2026-11-21T10:00:00Z", "api_key": "px-pam-SHOULD-NEVER-APPEAR"},
    {"id": "k2", "name": "Old", "key_prefix": "px-pam-BBBB", "revoked": True, "revoked_at": "2026-11-24T10:00:00Z"},
]}


def test_list_pam_keys_project_scope_strips_unknown_fields():
    with patch.object(server, "_api_post", return_value={"ok": True, "data": _KEYS}) as post:
        result = server.list_pam_keys()
    path = post.call_args.args[0]
    assert path == "/v2/project/pam/integration-key/search"
    assert "tenant_id" not in post.call_args.kwargs["json_body"]
    keys = result["data"]["keys"]
    assert len(keys) == 2
    assert all("api_key" not in k for k in keys)
    assert "SHOULD-NEVER-APPEAR" not in str(result)


def test_list_pam_keys_organization_scope_and_revoked_filter():
    with patch.object(server, "_resolve_organization", return_value="tenant-uuid"), \
            patch.object(server, "_api_post", return_value={"ok": True, "data": _KEYS}) as post:
        result = server.list_pam_keys(scope="organization", organization_id="Lab Org", include_revoked=False)
    assert post.call_args.args[0] == "/v2/tenant/pam/integration-key/search"
    assert post.call_args.kwargs["json_body"]["tenant_id"] == "tenant-uuid"
    assert [k["id"] for k in result["data"]["keys"]] == ["k1"]


def test_list_pam_keys_rejects_unknown_scope():
    with patch.object(server, "_api_post") as post:
        result = server.list_pam_keys(scope="global")
    assert result["ok"] is False
    post.assert_not_called()
