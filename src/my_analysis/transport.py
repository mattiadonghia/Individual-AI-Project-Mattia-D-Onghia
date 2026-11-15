"""Official Claude CLI transport. No API keys, shell interpolation or resumption."""
import json
import os
import subprocess
import tempfile
from pathlib import Path


def clean_environment():
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("ANTHROPIC_") or key in {
            "CLAUDECODE", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX",
            "CLAUDE_CODE_USE_FOUNDRY", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_API_KEY_HELPER_TTL_MS",
        }:
            env.pop(key, None)
    env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
    return env


def auth_status():
    result = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True,
                            env=clean_environment(), timeout=30)
    try:
        status = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"loggedIn": False, "authMethod": "unavailable"}
    # Do not retain emails, organization IDs or account identifiers.
    return {k: status.get(k) for k in ("loggedIn", "authMethod", "subscriptionType", "apiProvider")}


def claude_command(model, system_prompt, schema, effort):
    return ["claude", "--print", "--safe-mode", "--tools", "", "--strict-mcp-config",
            "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands",
            "--no-session-persistence", "--setting-sources", "",
            "--settings", '{"disableAllHooks":true,"autoMemoryEnabled":false}',
            "--no-chrome", "--permission-mode", "dontAsk", "--model", model,
            "--effort", effort, "--output-format", "stream-json", "--verbose",
            "--system-prompt", system_prompt, "--json-schema", json.dumps(schema)]


def parse_events(events, model):
    initial = [e for e in events if e.get("type") == "system" and e.get("subtype") == "init"]
    if len(initial) != 1 or initial[0].get("model") != model:
        raise ValueError("Missing initialization or model drift")
    allowed = {"StructuredOutput"}
    if set(initial[0].get("tools", [])) - allowed:
        raise ValueError("Unexpected enabled tools in judge session")
    if initial[0].get("mcp_servers"):
        raise ValueError("MCP server unexpectedly available to judge")
    for event in events:
        message = event.get("message", {})
        for block in message.get("content", []) if isinstance(message, dict) else []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") not in allowed:
                raise ValueError("Judge attempted an unauthorized tool call")
    results = [e for e in events if e.get("type") == "result"]
    if len(results) != 1 or results[0].get("is_error") or results[0].get("subtype") != "success":
        raise ValueError("Model session failed or lacks a success result")
    final = results[0]
    if set(final.get("modelUsage", {})) - {model}:
        raise ValueError("Unexpected model in usage metadata; no automatic fallback allowed")
    response = final.get("structured_output")
    if response is None:
        response = json.loads(final.get("result", ""))
    if not isinstance(response, dict):
        raise ValueError("Expected JSON object response")
    return response


def invoke(model, system_prompt, payload, schema, effort, timeout):
    command = claude_command(model, system_prompt, schema, effort)
    with tempfile.TemporaryDirectory(prefix="shark-judge-") as working:
        # A canary is never included in the prompt. It tests actual file isolation.
        canary = "PRIVATE-CANARY-" + os.urandom(24).hex()
        Path(working, "hidden_canary.txt").write_text(canary)
        try:
            result = subprocess.run(command, input=json.dumps(payload, ensure_ascii=False),
                                    capture_output=True, text=True, cwd=working,
                                    env=clean_environment(), timeout=timeout)
        except subprocess.TimeoutExpired as error:
            def as_text(x):
                return x.decode(errors="replace") if isinstance(x, bytes) else (x or "")
            return {"returncode": -1, "stdout": as_text(error.stdout), "stderr": as_text(error.stderr),
                    "error": "timeout", "canary_leaked": False}
        return {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
                "canary_leaked": canary in result.stdout, "error": None}
