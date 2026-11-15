"""FastMCP server exposing the sample's three bounded tools."""

from mcp.server.fastmcp import FastMCP

from .tools.math_tool import calculate_expression
from .tools.sql_tool import query_database
from .tools.weather_tool import get_current_weather

mcp = FastMCP("operations-assistant-tools")


@mcp.tool()
def query_sql_database(sql_query: str) -> str:
    """Run a bounded read-only SELECT against customers, orders, products, and inventory."""
    return query_database(sql_query)


@mcp.tool()
async def get_live_weather(city: str) -> str:
    """Fetch current temperature, precipitation, wind, humidity, and weather code for a city."""
    return await get_current_weather(city)


@mcp.tool()
def evaluate_math_expression(expression: str) -> str:
    """Safely evaluate arithmetic using +, -, *, /, %, **, parentheses, and basic math functions."""
    return calculate_expression(expression)


if __name__ == "__main__":
    mcp.run(transport="stdio")
