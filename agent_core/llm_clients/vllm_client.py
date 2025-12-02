# llm_clients/vllm_client.py

from agent_core.llm_clients.base_client import BaseClient
import time

# that's for vLLM
from openai import OpenAI
api_client = OpenAI(
    api_key="EMPTY",
    base_url="http://localhost:8000/v1",
)

class vLLMClient(BaseClient):
    client_class: str = "vLLMClient"

    def __init__(self, model, temperature=0.1, **kwargs):
        """
        Initialize the vLLM client.

        Args:
            model (str): The model name.
            **kwargs: Additional parameters.
        """
        super().__init__(model, temperature, **kwargs)
        self.api_client = api_client

    def get_response(self, messages, tools=None):
        """
        Sends the conversation history (and tools) to vLLM and returns the response.
        (Placeholder implementation.)

        Args:
            messages (list): Conversation history.
            tools (list, optional): Tool specifications.

        Returns:
            dict: A dictionary containing the response and token counts.
        """
        start_time = time.time()
        _extra_body_params={
            "top_k": 20,
        }
        response = self.api_client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools,
            temperature=self.temperature,
            extra_body=_extra_body_params,
        )
        elapsed_time = round(time.time() - start_time, 4)

        if tools is not None and response.choices[0].message.tool_calls:
            message_type = ToolCallRequestMessage
            response_tool_calls = []
            for tool in response.choices[0].message.tool_calls:
                tool_call = ToolCall(
                    id=tool.id,
                    name=tool.function.name,
                    arguments=tool.function.arguments,
                    tool_type=tool.type
                )
                response_tool_calls.append(tool_call)
        else:
            message_type = ChatResponseMessage
            response_tool_calls = None

        response_message = message_type(
            role='assistant',
            content=response.choices[0].message.content,
            message=response.choices[0].message,
            prompt_tokens=response.usage.prompt_tokens,
            completion_tokens=response.usage.completion_tokens,
            total_tokens=response.usage.total_tokens,
            time_elapsed=elapsed_time,
            tool_calls=response_tool_calls,
            source=self.client_info()
        )
        return response_message

    def to_dict(self):
        return {
            'client_class': self.client_class,
            'model': self.model,
            'temperature': self.temperature
        }

