# Changelog

## [Unreleased]

## [2.4.0] - 2027-01-01

### Added
- **`find_held_ports`**: a fleet-wide list of console ports waiting for a review on the SLC (Quarantine or Error, or the states you pass), with the SLC, port, state, discovery event text and last-seen time. Read-only; pages the port index up to `max_ports`. Needs SLC9000 firmware 9.8.0.0 or later.
- **`list_pam_keys`**: PAM integration keys at project or organization scope, with name, key prefix, revoked state and dates. Read-only and metadata only: the tool copies known fields and never returns a key value. There is no tool to generate, regenerate or revoke a key or to rotate a password.
- `list_device_ports`: a `status` filter (one state or a list), and documentation of the port states and `connection.event`.

### Changed
- `list_organizations` (and `list_tenants`) read Percepxion's organization list (`GET /v1/tenant`), so every organization has its name, including ones with no devices. If that call fails the tool falls back to the session-derived list. The result has a new `source` field: `tenant_api` or `session`.

### Security
- `get_security_telemetry` no longer returns the running and startup configurations and the tech reports of managed devices, which can hold password hashes and keys. `data.omitted` names what was left out, as in `get_port_telemetry`.

### Fixed
- `get_port_telemetry` returned an empty port for every device, because it read the answer at the wrong level, and hid API errors. It now returns the port's values under `data.port`, by item name, without the managed device's configurations and tech report, which can hold password hashes. It says so when telemetry is turned off for the device, which is the default for a newly registered one.
- `import_and_assign_devices` adds a device that isn't in the project yet. Percepxion refused it with "Device is not assigned to project"; the tool now assigns it to the project first, then to the organization, and marks the result `added_to_project`.
- `list_device_ports` with a Percepxion device ID searches the port index as `parent_device_id:<id>`, since a bare device ID as search text matches no port. Results are also filtered to that device. A value that isn't a device ID is still searched as text, so a managed-device name keeps working.

## [2.3.0] - 2026-11-27

### Added
- **Read and write tool classes, read-only mode and a timed write window.** Every tool now carries the MCP standard annotations: the 24 read tools `readOnlyHint: true`, the 14 write tools `readOnlyHint: false` and `destructiveHint: true`, so clients can tell them apart. `MCP_READ_ONLY=true` registers read tools only, refuses a write tool called by name with a "read-only" error, and forces `PERCEPXION_CLI_WRITE_ENABLED` and `PERCEPXION_CLI_YOLO` off. `MCP_WRITES_UNTIL` (epoch seconds) turns the write tools off at that time, sends `tools/list_changed` to connected clients, and refuses later write calls from clients holding an older tool list; a time already past starts the server read-only. The window is capped at 7 days, ends on whichever of the wall and monotonic clocks reaches the deadline first, and is re-checked before each platform write inside multi-step write tools. A value that isn't whole seconds, is above 1e10 or is more than 7 days ahead starts the server read-only. Both default to off, so the tool list and behavior are unchanged unless they're set. A test fails on any tool registered without a class.

### Security
- `reconfigure_credentials` is refused on the HTTP and SSE transports (`http`, `sse`, `both`, including the Docker image's default). One process serves every remote client, so one client must not switch the credential provider for all of them. Set `PERCEPXION_CREDENTIAL_PROVIDER` in the server's environment instead. The tool still works on stdio.

## [2.2.0] - 2026-11-15

### Added
- **Azure Key Vault credential provider.** `PERCEPXION_CREDENTIAL_PROVIDER=azure` reads a JSON `username`/`password` secret from `AZURE_KEYVAULT_URL` (secret name `AZURE_KEYVAULT_SECRET_NAME`, default `percepxion-credentials`). Authentication uses `DefaultAzureCredential`, so managed identity, workload identity, a service principal or `az login` all work. Access-denied, missing-secret, no-identity and unreachable-vault failures each return a specific error, and the secret value never appears in one. Install with the new `azure` extra. `reconfigure_credentials` accepts `azure`.

## [2.1.0] - 2026-11-13

### Added
- **`command` credential provider.** `PERCEPXION_CREDENTIAL_PROVIDER=command` runs `PERCEPXION_CREDENTIAL_COMMAND` at login and reads the credentials from its output, either a JSON object with `username` and `password` or the password alone with `PERCEPXION_USERNAME`. Any secrets manager with a CLI works this way (1Password, Bitwarden Secrets Manager, Infisical, Delinea, Keeper, an in-house script). The command runs without a shell, has a configurable timeout (`PERCEPXION_CREDENTIAL_COMMAND_TIMEOUT`, default 30 seconds) and its output never reaches the MCP client: a failure returns the exit status, and the first 200 characters of stderr go to the server log only. `reconfigure_credentials` accepts `command`.
- **`_FILE` variables for the `env` provider.** `PERCEPXION_USERNAME_FILE` and `PERCEPXION_PASSWORD_FILE` read the value from the first line of a file, for Docker and Kubernetes secrets. Setting both a variable and its `_FILE` form is an error.

### Security
- dnspython 2.9.1 to 2.9.2 for CVE-2026-128089, reported by `pip-audit`. No other lockfile changes; `pip-audit` reports no known vulnerabilities.

## [2.0.0] - 2026-11-02

### Breaking
- **Remote transports need client authentication.** The HTTP transports (`http`, `sse`, `both`) now require `Authorization: Bearer <MCP_AUTH_TOKEN>` on every request. On a non-loopback `MCP_HOST` the server refuses to start without `MCP_AUTH_TOKEN` (or `MCP_AUTH_TOKEN_FILE`) and without `MCP_ALLOWED_HOSTS`. To upgrade an existing SSE deployment: set both variables, then add the `Authorization` header to every client. `MCP_ALLOW_UNAUTHENTICATED=1` keeps the old behavior, with a warning, for deployments behind a gateway that authenticates clients.
- `MCP_HOST` now defaults to `127.0.0.1` (was `0.0.0.0`). The Docker image still sets `0.0.0.0`.
- On the remote transports `update_firmware_by_smart_group` is disabled until `PERCEPXION_FIRMWARE_DIR` is set.

### Added
- **Streamable HTTP transport** at `/mcp`, the current MCP transport. `MCP_TRANSPORT=both` serves it and the legacy SSE transport (`/sse`, messages under `/messages/`) from one process, so existing SSE clients keep working while new clients move to Streamable HTTP. `MCP_TRANSPORT=http` serves Streamable HTTP only; `sse` and `stdio` behave as before. The Docker image now defaults to `both` on port 8765.
- `MCP_STATELESS_HTTP` (answer each Streamable HTTP request without a session, for load-balanced replicas) and `MCP_ALLOWED_ORIGINS` (browser origins allowed to call the server).
- **Experimental API-token authentication**, off unless `PERCEPXION_API_TOKEN` is set: `login_with_env` skips the login call and requests send `Authorization: Bearer` with no CSRF header. It targets a proposed Percepxion capability that isn't available on the backend yet; leave it unset and use username and password login.

### Changed
- FastMCP 3.4.7 to 3.4.11 (latest 3.x) and the rest of the lockfile refreshed within the existing ranges, among them starlette 1.6.0 to 1.10.0, uvicorn 0.52.1 to 0.54.0, pydantic 2.13.4 to 2.14.2 and sse-starlette 3.4.8 to 3.6.0. The MCP SDK stays at 1.30.0, the latest 1.x. FastMCP 4 and MCP SDK 2 implement the 2026-07-28 protocol revision and are a separate upgrade.
- `uvicorn` is now a declared dependency (the HTTP transports start it directly).

### Security
- Bearer-token client authentication on the remote transports, compared in constant time, and Host/Origin validation on every request when the server listens on a non-loopback address (DNS-rebinding protection). See **Breaking**.
- The Docker image runs as an unprivileged user (uid 10001).
- Firmware paths are confined to `PERCEPXION_FIRMWARE_DIR` after resolving symlinks, and a path outside it is refused before the server checks whether it exists.
- Lockfile updates resolve advisories reported by `pip-audit`: FastMCP GHSA-7xgj-8392-5q4r (fixed in 3.4.10), Authlib (nine advisories, fixed by 1.9.2), certifi PYSEC-2026-4320 (2026.10.23), dnspython CVE-2026-114605 (2.9.1), joserfc CVE-2026-119283 and CVE-2026-119284 (1.7.7) and opentelemetry-api CVE-2026-114603 (1.45.2). FastMCP 3.4.8 also applies Host and Origin protection to the SSE transport. `pip-audit` reports no known vulnerabilities in the new lockfile.

## [1.2.1] - 2026-10-19

### Added
- **Continuous integration** (`.github/workflows/ci.yml`): every pull request and push to `main` runs the test suite on Python 3.11 and 3.12 against the hash-verified lockfile, a `pip-audit` scan of locked dependencies, a `gitleaks` scan of full git history, and a container build. The dependency audit also re-runs weekly. Workflow actions are pinned to commit SHAs and kept current by Dependabot.
- **Pull request template** with the verification checklist expected before review.

### Fixed
- **Tool count in the docs**: `docs/tools.md` said 37 tools (36 active + 1 deprecated alias). The server registers 38: 37 active plus the deprecated `list_tenants` alias. The README and skill were already correct.
- **Lockfile now resolves for every supported Python** (`requirements.txt`): it was compiled on Python 3.12 only, so `pip install -r requirements.txt` failed hash verification on Python 3.11 (`backports.tarfile` unpinned), even though `requires-python` is `>=3.11`. Regenerated as a universal lockfile with platform and version markers.

### Security
- PyJWT 2.13.0 to 2.15.1 and urllib3 2.7.0 to 2.8.0 in the lockfile, resolving published advisories reported by `pip-audit`. No other pinned versions changed.
- mcp SDK 1.29.0 to 1.30.0 in the lockfile, resolving CVE-2026-59951 reported by `pip-audit`. No other pinned versions changed.

## [1.2.0] - 2026-08-27

### Added
- `set_user_access(usernames, enabled, organization_id=None)` tool: suspends (`enabled=false`) or resumes (`enabled=true`) Percepxion user access in bulk via `POST /v2/user/search` (resolve usernames to IDs and current state) + `PUT /v1/user` (verified live against Percepxion 6.13). This is the remediation companion to `investigate_user_audit_logs`: investigate an incident, confirm with the operator, then suspend. Suspend/resume only, never create or delete. Idempotent (users already in the target state are left alone), reports unknown usernames instead of failing, and carries the same operator-confirmation expectation as CLI and firmware actions.
- Session `correlation_id`: `login_with_env` now generates a per-login correlation id, returns it, and logs it. The id is appended to the audit `description` of MCP-brokered device commands (`send_direct_cli_command`), so a sequence of actions in one session is traceable in both the MCP server logs and the Percepxion audit trail. This is an MCP-side audit aid; it does not reach the console server's own firmware audit log.
- `_api_put` client helper for the endpoints that require HTTP PUT (`PUT /v1/user`).

## [1.1.0] - 2026-08-12

### Added
- `get_cli_command_output(job_group_id, device_id, organization_id=None)` tool: retrieves the actual CLI output text for a completed `send_direct_cli_command` job via `POST /v1/telemetry/result/search` (`type: "clicmd"`). Previously only job *status* was retrievable through this server; the output text itself was not.
- `get_job_results_by_device(job_group_id, result_type="clicmd", ...)` tool: per-device result rollup for a multi-device job (e.g. a Smart Group firmware push or a CLI command sent to several devices at once) via the sibling endpoint `POST /v1/telemetry/result/device/search`.

### Fixed
- `list_organizations`/`list_tenants` and organization-name resolution reported zero permitted organizations for Project Admin accounts. Root cause: `session.permitted_organization_ids` was captured only from `user.group[].tenant_id` in the login response, which is empty by design for that role, Project Admin access is granted at the project level with no per-organization group entries, and Percepxion has no endpoint that enumerates a project's member organizations directly. Now trusts `/v3/device/search`'s backend-scoped results for Project Admin sessions instead of gating on the empty permission set. `user.tenant_id` (not just `group[].tenant_id`) is also now folded into the permitted set, covering the Tenant Admin single-organization case.
- Job/telemetry/content/Smart-Group/audit tool calls silently omitted `organization_id`/`tenant_id` when the caller didn't supply one. Percepxion requires an explicit tenant scope on these calls for Project Admin accounts (`tenant_user`/`tenant_admin` accounts are auto-scoped to their one organization and are unaffected); omitting it previously surfaced as an opaque `400 ACCESS_DENIED: "Invalid access to tenant."` from the API. Affected tools now raise a clear, actionable error identifying the missing `organization_id` before making the request. Device-registry tools (`get_device_list`, `get_device_details`, `list_device_ports`) are unaffected, Percepxion doesn't require tenant scoping on those regardless of role.

## [1.0.0] - 2026-07-13

### Added
- Organization-name lookup: `organization_id`/`tenant_id` params across all tools now accept either a UUID or an exact (case-insensitive) organization display name. Names are resolved by scanning visible devices' embedded `tenant[]` info via `POST /v3/device/search` (bounded pagination, a few pages max) since there's no dedicated organization-lookup endpoint. Resolution is hard-scoped to the authenticated user's own login-derived RBAC permissions (`session.permitted_organization_ids`, captured from `user.group[].tenant_id` in the `/v2/user/login` response): a name match for an organization outside that set is rejected, not returned, this is a real permission boundary, not just a UX filter. A UUID-shaped value always skips name resolution entirely (no extra API call, pure passthrough, unchanged from prior behavior). Zero matches or ambiguous (2+) matches raise a clear error naming the problem instead of guessing.

### Fixed
- `list_organizations`/`list_tenants` were calling `POST /v1/tenant/search`, an endpoint that does not exist server-side (`400 VALIDATION_FAILED`, "Route defined in Swagger specification but there is no defined post operation"). Both tools always failed in production; this was masked by fully-mocked tests. Reimplemented using `session.permitted_organization_ids` (login-derived, authoritative) for the ID list, with best-effort display names resolved from visible devices via `/v3/device/search`. An organization with zero visible devices now appears with a known `organization_id` but `name: null`, that's a documented limitation, not a bug: there is no other endpoint that exposes organization display names.
- CLI policy: `check_command` now rejects commands containing embedded `\r`/`\n` before normalization, closing a deny-list bypass (e.g. `"show version\nreload\nwrite erase"` previously normalized to a single string that passed the read-prefix check and matched no deny-list entry).
- Audit logging added to 9 destructive tools that previously had none: `import_and_assign_devices`, `unassign_devices`, `remove_device_from_platform`, `delete_smart_group`, `update_device_config`, `clone_device_config`, `reboot_device`, `update_firmware_by_smart_group`, `delete_template`.
- `_resolve_tenant`/`_resolve_organization` now logs a warning when it silently falls back to the configured default organization scope, instead of failing silently.
- `get_devices_by_organization` was not routing its `organization_id`/`tenant_id` value through `_resolve_organization`, so it never got the name-resolution (or default-scope-fallback) behavior applied to every other tool. Fixed for consistency with the rest of the tool surface.

### Changed
- Renamed "tenant" terminology to "organization" across the tool surface to match Percepxion's actual product hierarchy (Project > Portal > Organization). Every tool that previously accepted `tenant_id` now accepts `organization_id` as the primary parameter; `tenant_id` still works as a deprecated alias (organization_id wins if both are set). `PERCEPXION_DEFAULT_ORGANIZATION_ID` is the new primary env var; `PERCEPXION_DEFAULT_TENANT_ID` keeps working as a legacy fallback. `list_tenants` is now a deprecated alias for the new `list_organizations` tool. The outgoing Percepxion API field (payload key `tenant_id`) is unchanged, that's an external API constraint.

## [0.4.4] - 2026-06-30

### Added
- CyberArk Central Credential Provider (CCP) backend (`providers/cyberark.py`). Fetches Percepxion admin credentials from the CyberArk AIM Web Service REST API (`GET /AIMWebService/api/Accounts`) at login time. Required env vars: `CYBERARK_URL`, `CYBERARK_APP_ID`, `CYBERARK_SAFE`, `CYBERARK_OBJECT`. Optional mTLS support via `CYBERARK_CERT_PATH` and `CYBERARK_KEY_PATH`. Set `CYBERARK_VERIFY_SSL=false` to skip server cert verification in lab environments.
- `reconfigure_credentials` tool now accepts `'cyberark'` as a valid provider.

## [0.4.3] - 2026-06-18

### Added
- Configurable transport mode via `MCP_TRANSPORT` env var (`stdio` default, `sse` for HTTP deployments). `MCP_HOST` (default `0.0.0.0`) and `MCP_PORT` (default `8765`) set the SSE bind address and port. Existing stdio users (Claude Code, Claude Desktop) are unaffected.
- `EXPOSE 8765` in Dockerfile.

## [0.4.2] - 2026-06-18

### Added
- `get_port_telemetry(device_id, port_number, tenant_id)` tool: queries `/v1/telemetry/stat/view` and returns filtered telemetry for a single port, managed-device hostname, model, serial, IP, OS version, uptime, CPU/memory/flash usage, and associated scripts. Eliminates the full-payload fetch + manual JSON parse required when only one port's data is needed.

### Changed
- `get_security_telemetry` docstring rewritten to accurately describe what the tool returns: full per-port `dp_info` records with up to 20 managed-device fields, console manager info, firmware state, network probes, and audit/syslog records. The previous one-liner ("Retrieve telemetry statistics useful for security analysis") gave no signal this was the canonical source for port-level and managed-device inventory, causing callers to miss it and report false "no managed devices" results.
- `list_device_ports` docstring updated with an explicit NOTE that the tool returns port connection state only and does not include managed-device attachment details. Redirects callers to `get_security_telemetry` or `get_port_telemetry` for managed-device identity.

## [0.4.1] - 2026-06-16

### Fixed
- `get_job_group`: payload key changed from `id` to `job_group_id`; the Percepxion API requires the longer key and returned a `VALIDATION_ERROR` with the old one
- `list_device_ports`: endpoint corrected from `/v1/device/port/search` (404 in production) to `/v3/port/search`; payload key changed from `device_id` to `search_string` to match the actual API contract discovered via live network capture

## [0.4.0] - 2026-05-29

### Added
- CLI command policy (`cli_policy.py`), read-only by default; configurable deny list, permit list, write mode, and YOLO mode via env vars (`PERCEPXION_CLI_WRITE_ENABLED`, `PERCEPXION_CLI_YOLO`, `PERCEPXION_CLI_MAX_LENGTH`, `PERCEPXION_CLI_DENY_COMMANDS`, `PERCEPXION_CLI_PERMIT_COMMANDS`)
- Credential provider system (`providers/`), pluggable backends for env vars (default), HashiCorp Vault, and AWS Secrets Manager; selected via `PERCEPXION_CREDENTIAL_PROVIDER`
- `reconfigure_credentials` tool, switch credential provider at runtime without restarting the server
- 9 new API tools: `list_smart_groups`, `delete_smart_group`, `get_job_group`, `reboot_device`, `get_device_config`, `list_firmware_content`, `list_templates`, `delete_template`, `list_device_ports`
- `PERCEPXION_DEFAULT_TENANT_ID` env var documented in env table
- Test suite, 56 tests covering CLI policy, credential providers, session/client helpers, and tool integration (pytest + pytest-httpserver)
- `CLAUDE.md`, guided onboarding for Claude Code users
- `config/setup-instructions.md`, step-by-step setup for all OS and credential provider combinations

### Changed
- Default `PERCEPXION_API_URL` is now `https://api.percepxion.ai/api` (production). The sandbox (`api.gopercepxion.ai`) is documented as a user-configurable option.
- `send_direct_cli_command` validates commands against CLI policy before dispatching; read-only by default
- `login_with_env` reads the active credential provider dynamically (supports runtime switching via `reconfigure_credentials`)
- Firmware path check uses `Path.is_relative_to()` instead of string prefix matching (fixes a path traversal bypass)
- Removed deprecated tool aliases `automate_smart_group` and `send_cli_command`
- `pyproject.toml`, dependencies pinned with upper bounds; `[dev]` and `[aws]` optional extras added
- Codebase split into focused modules: `config.py` (env vars), `client.py` (HTTP session and helpers), `server.py` (tool definitions only)

## [0.3.0] - 2026-03-23

### Added
- `list_tenants` tool, list organizations visible to the current user; needed to discover `tenant_id` values for scoped operations
- `create_smart_group` tool, canonical replacement for `automate_smart_group` with clearer naming and expanded docstring
- `PERCEPXION_FIRMWARE_DIR` env var, when set, restricts `update_firmware_by_smart_group` to files in the specified directory
- CLI command audit logging, `send_direct_cli_command` now logs device ID and command string to stderr for audit purposes

### Changed
- `automate_smart_group` is now a deprecated alias for `create_smart_group`; existing workflows continue to function
- `send_cli_command` docstring updated to mark it as deprecated in favor of `send_direct_cli_command`
- `update_firmware_by_smart_group` uses `Path.resolve()` to normalize paths before directory restriction check
- `docs/tools.md`, updated job tracking examples to reflect timestamp-based job names; added deprecated aliases table; added firmware compliance + update workflow example
- README rewritten, added Percepxion product context, expanded security section, added Claude Code connection instructions, restructured tool reference tables, added troubleshooting table

## [0.2.0] - 2026-03-23

### Added
- Stderr logging via Python `logging` module, auth events, API errors, and request failures are now visible when debugging
- Unix timestamp suffix on CLI, config, and syslog job names to prevent name collisions when multiple jobs target the same device

### Changed
- Dependency versions pinned in `requirements.txt`: `fastmcp>=3.1.0,<4.0`, `requests>=2.32.0,<3.0`, `python-dotenv>=1.2.0,<2.0`

## [0.1.0] - 2026-03-04

- Initial repo packaging of the Percepxion FastMCP server PoC

[Unreleased]: https://github.com/Lantronix/percepxion-mcp-server/compare/v2.4.0...HEAD
[2.4.0]: https://github.com/Lantronix/percepxion-mcp-server/compare/v2.3.0...v2.4.0
