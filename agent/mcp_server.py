from fastmcp import FastMCP
from .bigquery_tools import get_leader, get_lowest_energy, get_driver_status, get_race_summary

mcp = FastMCP("Live Race Agent")

@mcp.tool()
def current_leader() -> dict:
    """Returns the driver currently leading the race, their team, lap time and energy level."""
    return get_leader()

@mcp.tool()
def lowest_energy_driver() -> dict:
    """Returns the driver with the lowest energy remaining. Useful for predicting who might struggle in the final laps."""
    return get_lowest_energy()

@mcp.tool()
def driver_status(driver_name: str) -> dict:
    """Returns the current status of a specific driver including position, lap time and energy. Pass the driver's last name exactly as it appears in the data."""
    return get_driver_status(driver_name)

@mcp.tool()
def race_summary() -> list:
    """Returns the full current leaderboard — all 6 drivers with their positions, lap times and energy levels."""
    return get_race_summary()

if __name__ == "__main__":
    print("Starting MCP server...")
    mcp.run(transport="sse")
