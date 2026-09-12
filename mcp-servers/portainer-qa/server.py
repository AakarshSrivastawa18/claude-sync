"""Portainer MCP Server for QA environment."""

import os
import json
import httpx
from mcp.server.fastmcp import FastMCP

PORTAINER_URL = os.environ.get("PORTAINER_URL", "https://logs-portainer.qa.onsurity.org")
PORTAINER_USERNAME = os.environ.get("PORTAINER_USERNAME", "developer-team")
PORTAINER_PASSWORD = os.environ.get("PORTAINER_PASSWORD", "")
ENDPOINT_ID = int(os.environ.get("PORTAINER_ENDPOINT_ID", "2"))

mcp = FastMCP("portainer-qa", instructions="Portainer QA environment — manage containers, services, stacks, and logs")

_token: str | None = None


async def _get_client() -> httpx.AsyncClient:
    global _token
    client = httpx.AsyncClient(base_url=PORTAINER_URL, verify=False, timeout=30)
    if not _token:
        resp = await client.post("/api/auth", json={"username": PORTAINER_USERNAME, "password": PORTAINER_PASSWORD})
        resp.raise_for_status()
        _token = resp.json()["jwt"]
    client.headers["Authorization"] = f"Bearer {_token}"
    return client


async def _api(method: str, path: str, **kwargs) -> dict | list | str:
    global _token
    client = await _get_client()
    resp = await getattr(client, method)(path, **kwargs)
    if resp.status_code == 401:
        _token = None
        client = await _get_client()
        resp = await getattr(client, method)(path, **kwargs)
    resp.raise_for_status()
    try:
        return resp.json()
    except Exception:
        return resp.text


# ── Container tools ──────────────────────────────────────────────────

@mcp.tool()
async def list_containers(all: bool = False) -> str:
    """List all Docker containers in the QA environment. Set all=True to include stopped containers."""
    params = {"all": "true"} if all else {}
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/containers/json", params=params)
    summary = []
    for c in data:
        name = c.get("Names", ["/unknown"])[0].lstrip("/")
        summary.append({
            "id": c["Id"][:12],
            "name": name,
            "image": c.get("Image", ""),
            "state": c.get("State", ""),
            "status": c.get("Status", ""),
        })
    return json.dumps(summary, indent=2)


@mcp.tool()
async def container_logs(container_id: str, tail: int = 100) -> str:
    """Get logs from a container. Use container ID (short or full) or name."""
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/containers/{container_id}/logs",
                      params={"stdout": "true", "stderr": "true", "tail": str(tail)})
    return data if isinstance(data, str) else json.dumps(data)


@mcp.tool()
async def container_inspect(container_id: str) -> str:
    """Inspect a container — full config, mounts, network, env vars, etc."""
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/containers/{container_id}/json")
    return json.dumps(data, indent=2)


@mcp.tool()
async def restart_container(container_id: str) -> str:
    """Restart a running container."""
    await _api("post", f"/api/endpoints/{ENDPOINT_ID}/docker/containers/{container_id}/restart")
    return f"Container {container_id} restarted successfully."


@mcp.tool()
async def stop_container(container_id: str) -> str:
    """Stop a running container."""
    await _api("post", f"/api/endpoints/{ENDPOINT_ID}/docker/containers/{container_id}/stop")
    return f"Container {container_id} stopped successfully."


@mcp.tool()
async def start_container(container_id: str) -> str:
    """Start a stopped container."""
    await _api("post", f"/api/endpoints/{ENDPOINT_ID}/docker/containers/{container_id}/start")
    return f"Container {container_id} started successfully."


# ── Service tools (Swarm) ───────────────────────────────────────────

@mcp.tool()
async def list_services() -> str:
    """List all Docker Swarm services in the QA environment."""
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/services")
    summary = []
    for s in data:
        spec = s.get("Spec", {})
        replicas = spec.get("Mode", {}).get("Replicated", {}).get("Replicas", "global")
        summary.append({
            "id": s["ID"][:12],
            "name": spec.get("Name", ""),
            "image": spec.get("TaskTemplate", {}).get("ContainerSpec", {}).get("Image", "").split("@")[0],
            "replicas": replicas,
        })
    return json.dumps(summary, indent=2)


@mcp.tool()
async def service_logs(service_id: str, tail: int = 100) -> str:
    """Get logs from a Swarm service."""
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/services/{service_id}/logs",
                      params={"stdout": "true", "stderr": "true", "tail": str(tail)})
    return data if isinstance(data, str) else json.dumps(data)


@mcp.tool()
async def service_inspect(service_id: str) -> str:
    """Inspect a Swarm service — full spec, placement, update config, etc."""
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/services/{service_id}/json")
    return json.dumps(data, indent=2)


# ── Stack tools ──────────────────────────────────────────────────────

@mcp.tool()
async def list_stacks() -> str:
    """List all stacks in Portainer."""
    data = await _api("get", "/api/stacks")
    summary = []
    for s in data:
        summary.append({
            "id": s.get("Id"),
            "name": s.get("Name", ""),
            "status": s.get("Status"),
            "type": s.get("Type"),
        })
    return json.dumps(summary, indent=2)


@mcp.tool()
async def stack_inspect(stack_id: int) -> str:
    """Get details of a specific stack including its compose file."""
    data = await _api("get", f"/api/stacks/{stack_id}")
    file = await _api("get", f"/api/stacks/{stack_id}/file")
    data["compose_file"] = file if isinstance(file, str) else file.get("StackFileContent", "")
    return json.dumps(data, indent=2)


# ── Image & Volume tools ────────────────────────────────────────────

@mcp.tool()
async def list_images() -> str:
    """List Docker images in the QA environment."""
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/images/json")
    summary = []
    for img in data:
        tags = img.get("RepoTags") or ["<none>"]
        summary.append({
            "id": img["Id"][:19],
            "tags": tags,
            "size_mb": round(img.get("Size", 0) / 1024 / 1024, 1),
        })
    return json.dumps(summary, indent=2)


@mcp.tool()
async def list_volumes() -> str:
    """List Docker volumes."""
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/volumes")
    return json.dumps(data.get("Volumes", data), indent=2)


# ── Network tools ───────────────────────────────────────────────────

@mcp.tool()
async def list_networks() -> str:
    """List Docker networks."""
    data = await _api("get", f"/api/endpoints/{ENDPOINT_ID}/docker/networks")
    summary = []
    for n in data:
        summary.append({
            "id": n["Id"][:12],
            "name": n.get("Name", ""),
            "driver": n.get("Driver", ""),
            "scope": n.get("Scope", ""),
        })
    return json.dumps(summary, indent=2)


if __name__ == "__main__":
    mcp.run()
