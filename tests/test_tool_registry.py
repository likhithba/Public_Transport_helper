
from src.tool_registry import ToolRegistry


def test_get_route_details_registered_and_logged(data, cm):
    session_id = "route-details-test"

    # Create a session for recording the tool call.
    cm.memory.create_session(session_id)

    # Initialise the registry with the existing memory manager.
    registry = ToolRegistry(data, memory=cm.memory)

    # Call get_route_details through ToolRegistry.
    result = registry.call(
        "get_route_details",
        session_id=session_id,
        turn=1,
        route_short="B101",
    )

    # Verify the tool execution.
    assert result.ok is True
    assert result.data is not None
    assert result.data["route_short"] == "B101"

    # Verify that the call was recorded in SQLite.
    calls = cm.memory.get_tool_calls(session_id)
    tool_names = [call["tool_name"] for call in calls]

    assert "get_route_details" in tool_names


def test_to_openai_tools_schema(data):
    from src.tool_registry import ToolRegistry

    registry = ToolRegistry(data)
    tools = registry.to_openai_tools()

    # Verify OpenAI function-calling structure.
    assert tools
    assert all(tool["type"] == "function" for tool in tools)

    # Verify get_route_details schema.
    route_tool = next(
        tool["function"]
        for tool in tools
        if tool["function"]["name"] == "get_route_details"
    )

    assert route_tool["parameters"]["type"] == "object"
    assert route_tool["parameters"]["properties"]["route_short"]["type"] == "string"
    assert "route_short" in route_tool["parameters"]["required"]
    assert route_tool["parameters"]["additionalProperties"] is False

    # Verify array parameters.
    trips_tool = next(
        tool["function"]
        for tool in tools
        if tool["function"]["name"] == "find_trips"
    )

    assert trips_tool["parameters"]["properties"]["options"]["type"] == "array"

