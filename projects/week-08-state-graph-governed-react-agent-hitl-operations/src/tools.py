from __future__ import annotations

from collections.abc import Callable

from langchain_core.tools import BaseTool, StructuredTool


def query_service_metrics(service_name: str) -> dict[str, object]:
    """Read synthetic service health metrics for a named service."""
    if not service_name.strip():
        raise ValueError("service_name must not be empty")
    return {
        "service_name": service_name,
        "error_rate": 0.071,
        "requests_per_second": 1240,
        "source": "synthetic demo data",
    }


def check_billing_balance(account_id: str) -> dict[str, object]:
    """Read a synthetic billing balance for an account."""
    if not account_id.strip():
        raise ValueError("account_id must not be empty")
    return {
        "account_id": account_id,
        "balance_usd": 245.67,
        "source": "synthetic demo data",
    }


def scale_kubernetes_cluster(service_name: str, replica_count: int) -> dict[str, object]:
    """Simulate scaling a cluster; this demo does not contact Kubernetes."""
    if not service_name.strip():
        raise ValueError("service_name must not be empty")
    if not 1 <= replica_count <= 100:
        raise ValueError("replica_count must be between 1 and 100")
    return {
        "service_name": service_name,
        "replica_count": replica_count,
        "result": "simulated; no infrastructure was changed",
    }


def execute_wire_transfer(recipient_id: str, amount_usd: float) -> dict[str, object]:
    """Simulate a wire transfer; this demo does not move money."""
    if not recipient_id.strip():
        raise ValueError("recipient_id must not be empty")
    if not 0 < amount_usd <= 100_000:
        raise ValueError("amount_usd must be greater than 0 and at most 100000")
    return {
        "recipient_id": recipient_id,
        "amount_usd": amount_usd,
        "result": "simulated; no money was transferred",
    }


def simulate_retriable_failure(operation: str) -> dict[str, object]:
    """Always fail, for demonstrating duplicate-call loop containment."""
    raise RuntimeError(f"Injected demo failure for operation {operation!r}")


def _tool(
    function: Callable[..., object],
    *,
    name: str,
    description: str,
    is_sensitive: bool,
) -> BaseTool:
    return StructuredTool.from_function(
        func=function,
        name=name,
        description=description,
        metadata={"is_sensitive": is_sensitive},
    )


TOOLS: list[BaseTool] = [
    _tool(
        query_service_metrics,
        name="query_service_metrics",
        description="Read current synthetic health metrics for a service.",
        is_sensitive=False,
    ),
    _tool(
        check_billing_balance,
        name="check_billing_balance",
        description="Read the synthetic billing balance for an account.",
        is_sensitive=False,
    ),
    _tool(
        scale_kubernetes_cluster,
        name="scale_kubernetes_cluster",
        description="Simulate scaling a Kubernetes service to a replica count.",
        is_sensitive=True,
    ),
    _tool(
        execute_wire_transfer,
        name="execute_wire_transfer",
        description="Simulate a wire transfer to a recipient.",
        is_sensitive=True,
    ),
    _tool(
        simulate_retriable_failure,
        name="simulate_retriable_failure",
        description="Always fail; only use for the loop-protection demonstration.",
        is_sensitive=False,
    ),
]

TOOL_REGISTRY: dict[str, BaseTool] = {tool.name: tool for tool in TOOLS}
SENSITIVE_TOOLS = {
    tool.name for tool in TOOLS if tool.metadata and tool.metadata.get("is_sensitive")
}
