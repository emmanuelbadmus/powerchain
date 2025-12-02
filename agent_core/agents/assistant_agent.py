# agent_core/agents/assistant_agent.py

import time
import json
import re
from pathlib import Path

from agent_core.agents.base_agent import BaseAgent
from agent_core.modules.messages import ChatResponseMessage, TextMessage, ToolCall, ToolCallRequestMessage, ToolResponseMessage
from agent_core.modules.tool_schema import function_to_tool_json
from agent_core.modules.tool_schema_agents import function_to_tool_json_agents

from collections import deque, OrderedDict
from agent_core.utils import extract_json_object, parse_llm_delimiter_message


def ordered_workflow_tasks(workflow: dict) -> list[str]:
    """
    Given a dict whose keys are task IDs like "task0", "task1", ..., "task10",
    return a list of those keys sorted by their numeric suffix:
      ["task0", "task1", "task2", ..., "task10", "task11", ...]
    """
    def sort_key(task_id: str):
        # extract the trailing number (e.g. "10" from "task10")
        m = re.search(r'(\d+)$', task_id)
        return int(m.group(1)) if m else float('inf')

    return sorted(workflow.keys(), key=sort_key)


class AssistantAgent(BaseAgent):
    def __init__(
            self,
            name,
            model_client,
            messages,
            api="ChatCompletion",
            handoffs=[],
            tools=None,
            system_message="",
            console=None):
        """
        AssistantAgent extends BaseAgent with tool calling and orchestration logic.
        """
        super().__init__(
            name,
            model_client,
            messages,
            handoffs,
            tools,
            system_message,
            console)
        self.api = api

        # turn python functions into tools and save a reverse map
        # following: https://cookbook.openai.com/examples/orchestrating_agents
        assert tools is not None and isinstance(tools, list)
        assert isinstance(handoffs, list)

        self.tools = tools + handoffs
        self.tool_schemas = [
            function_to_tool_json_agents(tool) for tool in self.tools]
        self.tools_map = {tool.__name__: tool for tool in self.tools}

    def run_query(self, query, ui_mode=False):
        """
        Add the incoming message to the conversation history,
        then call get_response() to obtain a reply from the model.
        """
        self.log("Adding user message to conversation history.")
        text_message = TextMessage(role='user', content=query, source='user')
        self.messages.add_message(text_message)
        print(f"User message: {self.messages}")
        response = self.get_response()
        return response.content if ui_mode else response

    def execute_tool_call(self, tool_call):

        name = tool_call.name
        args = json.loads(tool_call.arguments)
        self.log(f"Calling tool: {name}({args})")

        # call corresponding function with provided arguments
        start_time = time.time()
        tool_response = self.tools_map[name](**args)
        elapsed_time = round(time.time() - start_time, 4)

        llm_as_a_tool_response = False
        result_message = {"role": "tool", "tool_call_id": tool_call.id}
        if isinstance(tool_response, int) or isinstance(tool_response, float):
            result_message["content"] = str(tool_response)
        elif isinstance(tool_response, str):
            result_message["content"] = tool_response
        elif isinstance(tool_response, ChatResponseMessage):  # LLM-as-a-Tool!
            llm_as_a_tool_response = True
            result_message["content"] = tool_response.content
        else:
            raise ValueError(
                f"Unsupported function return type: Tool {name} | Args {args} | Return {type(tool_response)}")

        return ToolResponseMessage(
            role='tool',
            content=result_message["content"],
            message=result_message,
            prompt_tokens=None if not llm_as_a_tool_response else tool_response.prompt_tokens,
            cached_tokens=None if not llm_as_a_tool_response else tool_response.cached_tokens,
            completion_tokens=None if not llm_as_a_tool_response else tool_response.completion_tokens,
            total_tokens=None if not llm_as_a_tool_response else tool_response.total_tokens,
            time_elapsed=elapsed_time,
            source=tool_call.name,
            tool_call_id=tool_call.id  # Add this line to track the tool call ID
        )
        
    def get_response(self):
        """
        Retrieves the conversation history in API format, then calls the model client to get a response.
        """
        while True:

            self.log(
                f"Requesting response from {self.model_client.client_class} client ({self.model_client.model})...")
            
            # Build messages for the API call
            messages = []
            if self.system_message:
                messages.append({"role": "system", "content": self.system_message})
            
            # Get client-specific messages - let the client handle the conversion
            client_messages = self.messages.get_client_messages(self.model_client.client_class)
            messages.extend(client_messages)
            
            # # For debugging - print the messages being sent
            # print(f"DEBUG: Sending {len(messages)} messages to {self.model_client.client_class}")


            # log_path = Path("llm_messages_log.json")

            # # Ensure messages are serializable
            # serializable_messages = []
            # for m in messages:
            #     if hasattr(m, 'model_dump'):
            #         serializable_messages.append(m.model_dump())
            #     elif isinstance(m, dict):
            #         serializable_messages.append(m)
            #     else:
            #         serializable_messages.append(str(m))

            # # Load existing log if it exists
            # if log_path.exists():
            #     with open(log_path, "r") as f:
            #         try:
            #             full_log = json.load(f)
            #         except json.JSONDecodeError:
            #             full_log = []
            # else:
            #     full_log = []

            # # Append current batch
            # full_log.append({
            #     "batch_id": len(full_log) + 1,
            #     "messages": serializable_messages
            # })

            # # Save the updated log
            # with open(log_path, "w") as f:
            #     json.dump(full_log, f, indent=2)

            # print(f"[AssistantAgent] Appended message batch to {log_path}")
                        
            # Call the model client directly with the messages
            # print("********************************")
            # print(messages)
            # print("********************************")
            
            chat_response = self.model_client.get_response(messages, tools=self.tool_schemas)
            # this is where the response fromm the model is obtained and it is based on messages and tool_schemas
            
            self.log(f"Received response: {chat_response}")
            self.messages.add_message(chat_response)

            if not isinstance(chat_response, ToolCallRequestMessage):
                # No tool calls, we're done
                break

            # Handle tool calls
            for tool_call in chat_response.tool_calls:
                tool_response = self.execute_tool_call(tool_call)
                self.log(f"Received Tool response: {tool_response}")
                self.messages.add_message(tool_response)

        return chat_response