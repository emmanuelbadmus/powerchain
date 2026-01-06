from typing import List, Dict, Any, Optional
from agent_core.mcp.server import McpServer
from agent_core.mcp.model import McpTool

class McpClient:
    def __init__(self):
        self.servers: List[McpServer] = []

    def add_server(self, server: McpServer):
        self.servers.append(server)

    def list_tools(self) -> List[Dict[str, Any]]:
        """
        Returns a list of tool definitions in the format expected by the LLM client (e.g. OpenAI format).
        """
        all_tools = []
        for server in self.servers:
            for tool in server.list_tools():
                tool_dict = {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.schema,
                    }
                }
                all_tools.append(tool_dict)
        return all_tools

    def call_tool(self, name: str, args: Dict[str, Any]) -> Any:
        """
        Finds the tool in the connected servers and executes it.
        """
        for server in self.servers:
            if name in server.tools:
                return server.call_tool(name, args)

        raise ValueError(f"Tool '{name}' not found in any connected server.")
