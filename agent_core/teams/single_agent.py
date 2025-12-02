import json
from agent_core.agents.assistant_agent import AssistantAgent
from agent_core.modules.toolset import agent_toolset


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
        # Aggregate all tools from the provided toolset objects.
        aggregated_tools = []
        for toolset in toolsets_list:
            toolset_list = agent_toolset(toolset)
            aggregated_tools.extend(toolset_list)

        super().__init__(
            name,
            model_client,
            messages,
            api,
            handoffs,
            aggregated_tools,
            system_message,
            console)
        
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