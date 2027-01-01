# Percepxion MCP tools reference

Quick reference for all tools exposed by the Percepxion MCP server. Designed for scanning and linking from issues or PRs.

## Tool count summary

- Total tools: 40 (39 active + 1 deprecated alias)
- Source file: `src/percepxion_mcp/server.py`

## Quick usage rules

- Call `login_with_env` once per MCP server process start.
- Many actions run as jobs. These tools return a job group record, not the final device output.
- Use `search_job_groups` to track job progress and results.
- Job names include a Unix timestamp suffix (e.g. `CLI_abc123_1742900000`) to prevent collisions.
- `organization_id`/`tenant_id` params accept either a UUID or an exact (case-insensitive)
  organization name. Name resolution scans visible devices' embedded tenant info via
  `/v3/device/search` (there's no dedicated organization-lookup endpoint) and is always
  filtered to organizations you're permitted for, a name match outside that set is rejected.
  An organization with zero visible devices can't be resolved by name; use its
  `organization_id` (UUID) directly, discoverable via `list_organizations`.

## Summary table

Class is the tool's MCP annotation: `read` tools carry `readOnlyHint: true`; `write` tools carry `readOnlyHint: false` and `destructiveHint: true`, and aren't registered when `MCP_READ_ONLY=true`. See the README's "Read-only mode" section.

| Category | Tool | Class | Returns final data | Primary API endpoint(s) | Follow up |
|---|---|---|---|---|---|
| Authentication | `login_with_env` | read | Yes | `POST /v2/user/login` | None |
| Organization | `list_organizations` | read | Yes | `GET /v1/tenant`; if that fails, `session.permitted_organization_ids` (login-derived) + `POST /v3/device/search` (best-effort names). The result's `source` says which | None |
| Organization | `list_tenants` (deprecated alias for `list_organizations`) | read | Yes | same as `list_organizations` | None |
| Inventory | `get_device_list` | read | Yes | `POST /v3/device/search` | None |
| Inventory | `get_device_details` | read | Yes | `POST /v3/device/get` | None |
| Inventory | `get_devices_by_organization` | read | Yes | `POST /v3/device/search` | None |
| Lifecycle | `import_and_assign_devices` | write | Yes (per-device) | `POST /v3/device/assign` | None |
| Lifecycle | `unassign_devices` | write | Yes | `POST /v3/device/unassign` | None |
| Lifecycle | `remove_device_from_platform` | write | Yes | `POST /v3/device/unassign` | None |
| Smart Groups | `create_smart_group` | write | Yes | `POST /v3/device/smartgroup/create` | None |
| Smart Groups | `list_smart_groups` | read | Yes | `POST /v3/device/smartgroup/search` | None |
| Smart Groups | `delete_smart_group` | write | Yes | `POST /v3/device/smartgroup/delete` | None |
| CLI | `send_direct_cli_command` | write | No | `POST /v1/job/jobgroup/create` | `search_job_groups` |
| Config | `update_device_config` | write | No | `POST /v1/telemetry/config/save` + `POST /v1/job/jobgroup/create` | `search_job_groups` |
| Config | `clone_device_config` | write | No | `POST /v1/telemetry/template/create` + `POST /v1/job/jobgroup/create` | `search_job_groups` |
| Config | `get_device_config` | read | Yes | `POST /v1/telemetry/config/view` | None |
| Config | `list_templates` | read | Yes | `POST /v1/telemetry/template/search` | None |
| Config | `delete_template` | write | Yes | `POST /v1/telemetry/template/delete` | None |
| Firmware | `get_device_firmware_status` | read | Yes | `POST /v3/device/get` | None |
| Firmware | `firmware_compliance_report` | read | Yes | `POST /v3/device/search` | None |
| Firmware | `update_firmware_by_smart_group` | write | No | `POST /v3/content/create` (multipart) | `search_job_groups` |
| Firmware | `list_firmware_content` | read | Yes | `POST /v3/content/search` | None |
| Device Operations | `reboot_device` | write | No | `POST /v1/job/jobgroup/create` | `search_job_groups` |
| Device Ports | `list_device_ports` | read | Yes | `POST /v3/port/search` (`parent_device_id:<id>` for a device ID; optional client-side `status` filter) | None |
| Device Ports | `find_held_ports` | read | Yes | `POST /v3/port/search`, paged across the fleet, filtered to Quarantine and Error. Needs SLC9000 firmware 9.8.0.0 or later | None |
| Access | `list_pam_keys` | read | Yes | `POST /v2/project/pam/integration-key/search` or `POST /v2/tenant/pam/integration-key/search`; metadata only, never a key value | None |
| Logs | `request_device_syslog_upload` | write | No | `POST /v1/job/jobgroup/create` | `search_job_groups` |
| Logs | `get_device_syslogs` | read | Yes | `POST /v1/storage/file/content/query` | None |
| Logs | `query_device_access_log` | read | Yes | `POST /v1/storage/file/devicelog/query-by-id` | None |
| Logs | `download_device_access_log` | read | Yes | `POST /v1/storage/file/devicelog/download` | None |
| Security | `get_security_telemetry` | read | Yes | `POST /v1/telemetry/stat/view` | None |
| Security | `get_port_telemetry` | read | Yes | `POST /v1/telemetry/stat/view` (filtered) | None |
| Audit | `investigate_audit_logs` | read | Yes | `POST /v1/audit/search` | None |
| Audit | `investigate_user_audit_logs` | read | Yes | `POST /v1/audit/user/search` | None |
| Access Control | `set_user_access` | write | Yes | `POST /v2/user/search` + `PUT /v1/user` | None |
| Jobs | `search_job_groups` | read | Yes | `POST /v1/job/jobgroup/search` | None |
| Jobs | `get_job_group` | read | Yes | `POST /v1/job/jobgroup/get` | None |
| Jobs | `get_cli_command_output` | read | Yes | `POST /v1/telemetry/result/search` (`type: "clicmd"`) | None |
| Jobs | `get_job_results_by_device` | read | Yes | `POST /v1/telemetry/result/device/search` | None |
| Credentials | `reconfigure_credentials` | write | Yes | Credential provider runtime switch | None |

### Deprecated aliases (still functional, use replacements)

| Deprecated tool | Replacement |
|---|---|
| `list_tenants` | `list_organizations` |

(`send_cli_command` and `automate_smart_group` were removed; use `send_direct_cli_command` and `create_smart_group`.)

## CLI Command Policy

`send_direct_cli_command` applies a security policy to prevent accidental destructive commands. By default, only read-only commands (show, get, ping, etc.) are allowed.

### Policy configuration

Set these environment variables in your `.env` to customize the policy:

```
# Allow write commands (set, configure, reload, etc.):
PERCEPXION_CLI_WRITE_ENABLED=true

# Comma-separated list of commands to always block:
PERCEPXION_CLI_DENY_COMMANDS=clear counters,debug ip packet,reload system

# Comma-separated list of commands to explicitly allow (if set, only these pass through):
PERCEPXION_CLI_PERMIT_COMMANDS=show version,show interfaces,ping,get config

# Disable all filtering (use with extreme caution):
PERCEPXION_CLI_YOLO=true
```

If `PERCEPXION_CLI_YOLO=true`, all commands pass through unfiltered. Use only in trusted environments.

## Job tracking pattern

Several tools create a Percepxion job group and return immediately. The device operation continues asynchronously. Use `search_job_groups` to poll status.

Job names use a Unix timestamp suffix to prevent collisions when multiple jobs target the same device.

### Example: run a CLI command

Step 1, dispatch the command:

```json
{ "device_id": "abc-123", "command": "show version" }
```

Returns a job group record with a name like `CLI_abc-123_1742900000`.

Step 2, search for the job group:

```json
{ "search_string": "CLI_abc-123", "job_type": "command", "subtype": "cli" }
```

### Example: apply a saved config update

Step 1, save and apply:

```json
{ "device_id": "abc-123", "property_name": "ntp_server", "new_value": "10.10.10.10", "apply_now": true }
```

Returns a save result and a job group record with a name like `Config_Update_abc-123_1742900000`.

Step 2, search for the apply job:

```json
{ "search_string": "Config_Update_abc-123", "job_type": "command", "subtype": "config" }
```

### Example: firmware compliance then update

Step 1, identify non-compliant devices:

```json
{ "expected_firmware_version": "9.7.0", "search_query": "*", "model_filter": "console-server" }
```

Step 2, create a Smart Group targeting those devices:

```json
{ "name": "fw-update-batch", "device_ids": ["d-001", "d-002"], "temporary": true }
```

Step 3, upload firmware and target the group:

```json
{
  "firmware_file_path": "/home/user/firmware/device-fw-9.8.0.tgz",
  "smart_group_ids": ["sg-abc"],
  "content_name": "device-fw-9.8.0",
  "version": "9.8.0"
}
```

Step 4, track the update job:

```json
{ "search_string": "device-fw-9.8.0", "job_type": "command" }
```
