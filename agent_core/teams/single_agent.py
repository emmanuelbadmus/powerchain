import json
from agent_core.agents.assistant_agent import AssistantAgent
from agent_core.modules.toolset import agent_toolset
from agent_core.mcp.server import McpServer
from agent_core.mcp.client import McpClient


class SingleAgent(AssistantAgent):
    def __init__(
            self,
            api,
            name,
            model_client,
            messages,
            toolsets_list: list,
            handoffs=[],
            system_message="",
            console=None,
            workflow=None,
            rag_context: str = None):
        """
        SingleAgent aggregates tools from multiple toolset objects and behaves like an AssistantAgent.

        Args:
            name (str): The agent's name.
            model_client: An instance of an LLM client.
            messages: A Messages instance holding the conversation history.
            toolsets_list (list): A list of objects from which agent tools are extracted.
            handoffs (list, optional): List of agent names for possible handoffs.
            system_message (str, optional): A system instruction message.
            console (optional): A reference to a higher-level orchestrator.
            workflow (list, optional): A list of example workflows for guidance.
            rag_context (str, optional): A string of retrieved text for context.
        """
        # Create an MCP client and populate it with servers for each toolset
        mcp_client = McpClient()

        # We can either create one server per toolset or one big server.
        # Let's create one big server for simplicity as they are all local.
        main_server = McpServer(name="main_toolset")

        for toolset in toolsets_list:
            # agent_toolset returns a list of callable functions decorated with @agent_tool
            tool_functions = agent_toolset(toolset)
            for func in tool_functions:
                main_server.register_tool(func)

        # Also register handoffs if they are callable (though usually handoffs are strings in this codebase?)
        # BaseAgent expects handoffs to be a list of agent names, but AssistantAgent treated them as tools in the old code.
        # "self.tools = tools + handoffs" in old AssistantAgent.
        # So handoffs were passed as tools?
        # Let's inspect if handoffs are callables.
        for handoff in handoffs:
            if callable(handoff):
                 main_server.register_tool(handoff)

        mcp_client.add_server(main_server)

        super().__init__(
            name,
            model_client,
            messages,
            api,
            handoffs,
            mcp_client=mcp_client,
            system_message=system_message,
            console=console)
        
        self.toolsets_list = toolsets_list
        self.workflow = workflow
        self.rag_context = rag_context

    def run_query(self, user_prompt: str):
        """
        Override run_query to inject RAG context and/or workflow context if defined.
        """
        
        # Start with the core task
        user_prompt = f"### USER QUERY: {user_prompt}"

        # 1. Prepend workflow guidance if it exists
        if self.workflow:
            workflow_text = json.dumps(self.workflow, indent=2)
            workflow_section = (
                "The following workflows are **examples** of how similar tasks "
                "have been solved. Use them for inspiration, but prioritize the actual task.\n"
                "### Example of Expert workflow-query pairs:\n"
                f"{workflow_text}\n"
            )
            user_prompt = f"{workflow_section}\n{user_prompt}"

        # 2. Prepend RAG context if it exists. This goes on top to provide factual grounding first.
        if self.rag_context:
            rag_section = (
                "Use the following retrieved context from reference documents to help answer the user's query. "
                "Use them for inspiration, but prioritize the actual task"
                "### Retrieved Contexts are:\n"
                f"{self.rag_context}\n"
            )
            user_prompt = f"{rag_section}\n{user_prompt}"
        
        # The prompt is now fully augmented with any available context
        return super().run_query(user_prompt)