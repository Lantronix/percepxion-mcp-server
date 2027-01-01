"""Port states, held ports, the /v1/tenant organization list and PAM key metadata."""
from unittest.mock import patch

from percepxion_mcp import client as cm
from percepxion_mcp import server

DEVICE = "00204AEXAMPLE0000000000000000001"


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


# ---------------------------------------------------------------------------
# import_and_assign_devices
# ---------------------------------------------------------------------------

_ORG = "a1aa0869-f4d6-4579-b662-cea9fcc65bfe"
_NEW_DEVICE = {"device_id": DEVICE, "device_name": "SLC-A", "serial_num": "0080A3000001"}
_NOT_IN_PROJECT = {
    "ok": False,
    "error": "API error for /v3/device/assign",
    "status_code": 400,
    "details": {"status": 400, "code": "ERROR", "message": ["Device is not assigned to project"]},
}


def _assign(answers):
    with patch.object(server, "_resolve_organization", return_value=_ORG), \
            patch.object(server, "_api_post", side_effect=answers) as post:
        result = server.import_and_assign_devices([_NEW_DEVICE], organization_id=_ORG)
    return result["data"]["results"][0], [c.kwargs["json_body"] for c in post.call_args_list]


def test_assign_adds_a_new_device_to_the_project_first():
    done = {"ok": True, "data": {"code": "SUCCESS"}}
    result, bodies = _assign([_NOT_IN_PROJECT, done, done])
    assert result["ok"] is True
    assert result["added_to_project"] is True
    assert [b.get("tenant_id") for b in bodies] == [_ORG, None, _ORG]


def test_assign_reports_a_refused_project_step():
    denied = {"ok": False, "error": "API error", "status_code": 403, "details": {"code": "ACCESS_DENIED"}}
    result, bodies = _assign([_NOT_IN_PROJECT, denied])
    assert result["ok"] is False
    assert result["status_code"] == 403
    assert "added_to_project" not in result
    assert len(bodies) == 2


def test_assign_makes_one_call_for_a_device_already_in_the_project():
    result, bodies = _assign([{"ok": True, "data": {"code": "SUCCESS"}}])
    assert result["ok"] is True
    assert "added_to_project" not in result
    assert len(bodies) == 1


def test_assign_does_not_retry_other_errors():
    other = {"ok": False, "error": "API error", "status_code": 400, "details": {"message": ["Invalid serial"]}}
    result, bodies = _assign([other])
    assert result["ok"] is False
    assert len(bodies) == 1


# ---------------------------------------------------------------------------
# get_port_telemetry
# ---------------------------------------------------------------------------

def _port_telemetry(answer, port=3):
    with patch.object(server, "_resolve_organization", return_value=_ORG), \
            patch.object(server, "_api_post", return_value=answer):
        return server.get_port_telemetry(DEVICE, port, organization_id=_ORG)


_P3 = "telemetry/port:3/status_record/"
_TELEMETRY = {"ok": True, "data": {"status_record": [
    {"name": "telemetry/cm/status_record/status", "items": [{"name": "x/uptime", "value": "1"}]},
    {"name": _P3 + "dp_info", "items": [
        {"name": _P3 + "dp_info/status", "value": "Managed"},
        {"name": _P3 + "dp_info/md_run_config", "value": "enable secret 5 HASH"},
        {"name": _P3 + "dp_info/md_start_config", "value": "enable secret 5 HASH"},
        {"name": _P3 + "dp_info/md_tech_report", "value": "report"},
        {"name": _P3 + "dp_info/md_hostname", "value": "edge-01"}]},
    {"name": _P3 + "scripts", "items": [{"name": _P3 + "scripts/name", "value": None}]},
]}}


def test_get_port_telemetry_returns_the_port():
    data = _port_telemetry(_TELEMETRY)["data"]
    assert data == {
        "port_number": 3, "port": {"status": "Managed", "md_hostname": "edge-01"}, "script": {"name": None},
        "omitted": ["md_run_config", "md_start_config", "md_tech_report"]}
    assert "HASH" not in str(data)


def test_get_port_telemetry_reports_a_missing_port_and_telemetry_that_is_off():
    assert "port 9" in _port_telemetry(_TELEMETRY, port=9)["error"]
    assert "turned on" in _port_telemetry({"ok": True, "data": {"device_id": DEVICE}})["error"]


def test_get_port_telemetry_passes_an_api_error_on():
    denied = {"ok": False, "error": "API error", "status_code": 400}
    assert _port_telemetry(denied) == denied


# ---------------------------------------------------------------------------
# get_security_telemetry
# ---------------------------------------------------------------------------

def _security_telemetry(answer, **kwargs):
    with patch.object(server, "_resolve_organization", return_value=_ORG), \
            patch.object(server, "_api_post", return_value=answer):
        return server.get_security_telemetry(DEVICE, organization_id=_ORG, **kwargs)


def test_get_security_telemetry_leaves_out_device_configurations():
    result = _security_telemetry(_TELEMETRY)
    assert "HASH" not in str(result)
    assert result["data"]["omitted"] == ["md_run_config", "md_start_config", "md_tech_report"]
    groups = {g["name"]: [i["name"] for i in g["items"]] for g in result["data"]["status_record"]}
    assert groups[_P3 + "dp_info"] == [_P3 + "dp_info/status", _P3 + "dp_info/md_hostname"]
    assert len(groups) == 3
    # The answer it was given isn't changed.
    assert "HASH" in str(_TELEMETRY)


def test_get_security_telemetry_looks_inside_nested_items():
    nested = {"ok": True, "data": {"status_record": [{"name": _P3 + "dp_info", "items": [
        {"name": _P3 + "dp_info/group", "items": [
            {"name": _P3 + "dp_info/md_run_config", "value": "enable secret 5 HASH"}, {"name": "a", "value": "1"}]}]}]}}
    result = _security_telemetry(nested, selected=False)
    assert "HASH" not in str(result)
    assert result["data"]["status_record"][0]["items"][0]["items"] == [{"name": "a", "value": "1"}]


def test_get_security_telemetry_with_telemetry_off_and_api_errors():
    off = _security_telemetry({"ok": True, "data": {"device_id": DEVICE, "status_record": None}})
    assert off["data"] == {"device_id": DEVICE, "status_record": None, "omitted": []}
    denied = {"ok": False, "error": "API error", "status_code": 400}
    assert _security_telemetry(denied) == denied
