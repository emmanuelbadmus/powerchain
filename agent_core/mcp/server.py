from typing import List, Callable, Dict, Any
from agent_core.mcp.model import McpTool
from agent_core.modules.tool_schema import function_to_tool_json

class McpServer:
    def __init__(self, name: str = "default"):
        self.name = name
        self.tools: Dict[str, McpTool] = {}

    def register_tool(self, func: Callable):
        """
        Registers a Python function as an MCP tool.
        It uses the tool_schema utility to generate the JSON schema.
        """
        tool_json = function_to_tool_json(func)
        name = tool_json["function"]["name"]
        description = tool_json["function"]["description"]
        schema = tool_json["function"]["parameters"]

        tool = McpTool(
            name=name,
            description=description,
            schema=schema,
            func=func
        )
        self.tools[name] = tool
        # print(f"[{self.name}] Registered tool: {name}")

    def list_tools(self) -> List[McpTool]:
        return list(self.tools.values())

    def call_tool(self, name: str, args: Dict[str, Any]) -> Any:
        if name not in self.tools:
            raise ValueError(f"Tool '{name}' not found in server '{self.name}'")
        return self.tools[name].func(**args)
