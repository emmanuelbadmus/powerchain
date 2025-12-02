# This is a hack wrapper to use OpenAI's more robust tool schema creation

import json
from typing import Callable, Union
from agents import Agent, FunctionTool, function_tool


def prune_self_from_schema(schema: dict) -> dict:
    schema = schema.copy()
    schema["properties"] = {
        k: v for k, v in schema.get("properties", {}).items() if k != "self"
    }
    if "required" in schema:
        schema["required"] = [k for k in schema["required"] if k != "self"]
    return schema


def function_to_tool_json_agents(func: Callable) -> dict:

    agent = Agent(
        name="Assistant",
        tools=[function_tool(func)],
    )
    tool = agent.tools[0]
    assert isinstance(tool, FunctionTool)
    # schema = prune_self_from_schema(tool.params_json_schema)
    schema = tool.params_json_schema

    # Build the final tool schema dictionary.
    tool_dict = {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": schema,
        }
    }
    print(json.dumps(tool_dict, indent=2))
    return tool_dict
