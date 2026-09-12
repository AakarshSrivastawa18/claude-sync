"""Elasticsearch/Kibana MCP Server for ELK Prod environment."""

import os
import json
import httpx
from mcp.server.fastmcp import FastMCP

KIBANA_URL = os.environ.get("KIBANA_URL", "https://elk.prod.onsurity.com")
ELK_USERNAME = os.environ.get("ELK_USERNAME", "")
ELK_PASSWORD = os.environ.get("ELK_PASSWORD", "")

mcp = FastMCP(
    "elk-prod",
    instructions="ELK Prod environment — search and analyze application logs from Elasticsearch/Kibana",
)

_session_cookie: str | None = None


def _basic_auth() -> tuple[str, str]:
    return (ELK_USERNAME, ELK_PASSWORD)


async def _get_client() -> httpx.AsyncClient:
    """Get an authenticated httpx client for Kibana/ES API."""
    global _session_cookie
    client = httpx.AsyncClient(
        base_url=KIBANA_URL,
        verify=False,
        timeout=60,
        auth=_basic_auth(),
        headers={
            "kbn-xsrf": "true",
            "Content-Type": "application/json",
        },
    )
    return client


async def _es_request(method: str, path: str, body: dict | None = None) -> dict | list | str:
    """Make a request to Elasticsearch via Kibana's proxy or direct ES API."""
    client = await _get_client()
    try:
        # Try Kibana's console proxy first
        if method == "post" and body:
            resp = await client.post(
                "/api/console/proxy",
                params={"path": path, "method": "POST"},
                content=json.dumps(body),
            )
        elif method == "get":
            resp = await client.post(
                "/api/console/proxy",
                params={"path": path, "method": "GET"},
            )
        else:
            resp = await client.post(
                "/api/console/proxy",
                params={"path": path, "method": method.upper()},
                content=json.dumps(body) if body else None,
            )

        # If proxy doesn't work, try direct Elasticsearch path
        if resp.status_code in (404, 403):
            if method == "post" and body:
                resp = await client.post(f"/{path}", content=json.dumps(body))
            else:
                resp = await client.get(f"/{path}")

        resp.raise_for_status()
        try:
            return resp.json()
        except Exception:
            return resp.text
    finally:
        await client.aclose()


# ── Discovery tools ─────────────────────────────────────────────────


@mcp.tool()
async def list_indices(pattern: str = "*") -> str:
    """List available Elasticsearch indices. Use pattern to filter (e.g. 'app-logs-*')."""
    data = await _es_request("get", f"_cat/indices/{pattern}?format=json&s=index")
    if isinstance(data, list):
        summary = []
        for idx in data[:50]:  # limit output
            summary.append({
                "index": idx.get("index", ""),
                "health": idx.get("health", ""),
                "docs_count": idx.get("docs.count", ""),
                "store_size": idx.get("store.size", ""),
            })
        return json.dumps(summary, indent=2)
    return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)


@mcp.tool()
async def get_index_mapping(index: str) -> str:
    """Get field mappings for an index. Helps understand available fields for queries."""
    data = await _es_request("get", f"{index}/_mapping")
    return json.dumps(data, indent=2)


# ── Search tools ────────────────────────────────────────────────────


@mcp.tool()
async def search_logs(
    query: str,
    index: str = "*",
    service: str = "",
    size: int = 50,
    time_from: str = "now-7d",
    time_to: str = "now",
    sort_order: str = "desc",
) -> str:
    """Search ELK logs using a free-text query string.

    Args:
        query: Lucene/KQL query string (e.g. '"error" AND userId:abc123')
        index: Elasticsearch index pattern (default: all indices)
        service: Optional service name filter (e.g. 'offer-service')
        size: Number of results to return (default 50, max 200)
        time_from: Start time (default 'now-7d'). Supports ES date math.
        time_to: End time (default 'now')
        sort_order: 'desc' (newest first) or 'asc' (oldest first)
    """
    size = min(size, 200)

    must_clauses = [
        {"query_string": {"query": query, "default_operator": "AND"}},
        {"range": {"@timestamp": {"gte": time_from, "lte": time_to}}},
    ]

    if service:
        must_clauses.append({"match_phrase": {"service.keyword": service}})

    body = {
        "size": size,
        "sort": [{"@timestamp": {"order": sort_order}}],
        "query": {"bool": {"must": must_clauses}},
    }

    data = await _es_request("post", f"{index}/_search", body)

    if isinstance(data, dict) and "hits" in data:
        hits = data["hits"]
        total = hits.get("total", {})
        total_val = total.get("value", total) if isinstance(total, dict) else total
        results = []
        for hit in hits.get("hits", []):
            src = hit.get("_source", {})
            results.append({
                "timestamp": src.get("@timestamp", ""),
                "service": src.get("service", ""),
                "level": src.get("level", src.get("log.level", "")),
                "message": src.get("message", ""),
                "logger": src.get("logger_name", src.get("logger", "")),
                "index": hit.get("_index", ""),
            })
        return json.dumps({"total_hits": total_val, "returned": len(results), "logs": results}, indent=2)

    return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)


@mcp.tool()
async def search_logs_raw(
    query: str,
    index: str = "*",
    service: str = "",
    size: int = 50,
    time_from: str = "now-7d",
    time_to: str = "now",
) -> str:
    """Search ELK logs and return full raw _source documents (all fields).

    Use this when you need to see all fields in the log entry, not just the summary.

    Args:
        query: Lucene/KQL query string
        index: Elasticsearch index pattern
        service: Optional service name filter
        size: Number of results (default 50, max 100)
        time_from: Start time (default 'now-7d')
        time_to: End time (default 'now')
    """
    size = min(size, 100)

    must_clauses = [
        {"query_string": {"query": query, "default_operator": "AND"}},
        {"range": {"@timestamp": {"gte": time_from, "lte": time_to}}},
    ]

    if service:
        must_clauses.append({"match_phrase": {"service.keyword": service}})

    body = {
        "size": size,
        "sort": [{"@timestamp": {"order": "desc"}}],
        "query": {"bool": {"must": must_clauses}},
    }

    data = await _es_request("post", f"{index}/_search", body)

    if isinstance(data, dict) and "hits" in data:
        hits = data["hits"]
        total = hits.get("total", {})
        total_val = total.get("value", total) if isinstance(total, dict) else total
        sources = [hit.get("_source", {}) for hit in hits.get("hits", [])]
        return json.dumps({"total_hits": total_val, "returned": len(sources), "logs": sources}, indent=2)

    return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)


@mcp.tool()
async def search_by_user(
    user_id: str,
    service: str = "",
    index: str = "*",
    size: int = 50,
    time_from: str = "now-7d",
    time_to: str = "now",
) -> str:
    """Search ELK logs for a specific user ID across common user ID fields.

    Args:
        user_id: The user ID to search for
        service: Optional service name filter
        index: Elasticsearch index pattern
        size: Number of results (default 50, max 200)
        time_from: Start time (default 'now-7d')
        time_to: End time (default 'now')
    """
    # Search across common userId field names
    query = f'"{user_id}"'
    return await search_logs(
        query=query,
        index=index,
        service=service,
        size=size,
        time_from=time_from,
        time_to=time_to,
    )


@mcp.tool()
async def custom_es_query(index: str, query_body: str) -> str:
    """Execute a custom Elasticsearch query body (advanced).

    Args:
        index: Elasticsearch index pattern
        query_body: Raw Elasticsearch query JSON as a string
    """
    try:
        body = json.loads(query_body)
    except json.JSONDecodeError as e:
        return f"Invalid JSON: {e}"

    data = await _es_request("post", f"{index}/_search", body)
    if isinstance(data, dict):
        return json.dumps(data, indent=2)
    return str(data)


@mcp.tool()
async def get_services(index: str = "*", time_from: str = "now-7d", time_to: str = "now") -> str:
    """List all unique service names found in logs within the given time range.

    Args:
        index: Elasticsearch index pattern
        time_from: Start time (default 'now-7d')
        time_to: End time (default 'now')
    """
    body = {
        "size": 0,
        "query": {
            "range": {"@timestamp": {"gte": time_from, "lte": time_to}}
        },
        "aggs": {
            "services": {
                "terms": {"field": "service.keyword", "size": 100}
            }
        },
    }

    data = await _es_request("post", f"{index}/_search", body)

    if isinstance(data, dict) and "aggregations" in data:
        buckets = data["aggregations"]["services"]["buckets"]
        services = [{"service": b["key"], "doc_count": b["doc_count"]} for b in buckets]
        return json.dumps(services, indent=2)

    return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)


@mcp.tool()
async def count_logs(
    query: str = "*",
    index: str = "*",
    service: str = "",
    time_from: str = "now-7d",
    time_to: str = "now",
) -> str:
    """Count log entries matching a query.

    Args:
        query: Lucene query string (default '*' for all)
        index: Elasticsearch index pattern
        service: Optional service name filter
        time_from: Start time (default 'now-7d')
        time_to: End time (default 'now')
    """
    must_clauses = [
        {"query_string": {"query": query, "default_operator": "AND"}},
        {"range": {"@timestamp": {"gte": time_from, "lte": time_to}}},
    ]

    if service:
        must_clauses.append({"match_phrase": {"service.keyword": service}})

    body = {"query": {"bool": {"must": must_clauses}}}

    data = await _es_request("post", f"{index}/_count", body)

    if isinstance(data, dict):
        return json.dumps(data, indent=2)
    return str(data)


if __name__ == "__main__":
    mcp.run()
