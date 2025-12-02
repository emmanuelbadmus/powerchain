import time
import json
import os
from agent_core.llm_clients.base_client import BaseClient
from agent_core.modules.messages import ChatResponseMessage, ToolCall, ToolCallRequestMessage

try:
    from anthropic import Anthropic
except ImportError:
    raise ImportError("anthropic package not installed. Run: pip install anthropic")


class AnthropicClient(BaseClient):
    client_class: str = "AnthropicClient"

    def __init__(self, model, temperature=0.1, api_key=None, **kwargs):
        """
        Initialize the Anthropic client.

        Args:
            model (str): The model name (e.g., "claude-sonnet-4-20250514").
            api_key (str, optional): Your Anthropic API key.
            **kwargs: Additional parameters.
        """
        super().__init__(model, temperature, **kwargs)
        
        # Get API key from parameter, kwargs, or environment
        self.api_key = None
        if api_key:
            self.api_key = api_key
        elif 'api_key' in kwargs:
            self.api_key = kwargs['api_key']
        else:
            self.api_key = os.getenv('ANTHROPIC_API_KEY')
        
        if not self.api_key:
            raise ValueError(
                "Anthropic API key not provided. Please either:\n"
                "1. Set ANTHROPIC_API_KEY environment variable, or\n"
                "2. Pass api_key parameter to the client configuration"
            )
        
        # Initialize the Anthropic client
        try:
            self.api_client = Anthropic(api_key=self.api_key)
            # Test that it's properly initialized
            if not hasattr(self.api_client, 'messages'):
                raise ValueError("Anthropic client not properly initialized")
        except Exception as e:
            raise ValueError(f"Failed to initialize Anthropic client: {e}")

    def _convert_tools_for_anthropic(self, tools):
        """
        Convert OpenAI-style tools to Anthropic's expected schema format.
        """
        converted = []
        for t in tools:
            if "function" in t and isinstance(t["function"], dict):
                fn = t["function"]
                converted.append({
                    "name": fn.get("name", ""),
                    "description": fn.get("description", ""),
                    "input_schema": fn.get("parameters", {
                        "type": "object",
                        "properties": {}
                    })
                })
            else:
                converted.append(t)
        return converted

    def get_response(self, messages, tools=None):
        """
        Send the conversation history (and tools, if provided) to
        Anthropic's API and return the response.
        """
        start_time = time.time()

        # Debug: Verify client is properly initialized
        if not hasattr(self, 'api_client'):
            raise AttributeError("api_client not initialized")
        if not self.api_client:
            raise AttributeError("api_client is None")
        if isinstance(self.api_client, str):
            raise AttributeError(f"api_client is a string: {self.api_client}")
        if not hasattr(self.api_client, 'messages'):
            raise AttributeError(f"api_client missing messages attribute. Type: {type(self.api_client)}")

        # Extract system message if present
        system_prompt = None
        filtered_messages = []
        for msg in messages:
            if isinstance(msg, dict):
                if msg.get("role") == "system":
                    system_prompt = msg.get("content")
                else:
                    filtered_messages.append(msg)
            elif hasattr(msg, "role"):
                if msg.role == "system":
                    system_prompt = msg.content
                else:
                    filtered_messages.append(msg)

        # Convert messages for Anthropic
        try:
            api_messages = self._convert_messages_for_anthropic(filtered_messages)
        except Exception as e:
            raise RuntimeError(f"Message conversion failed: {e}")

        # Prepare API call
        api_params = {
            "model": self.model,
            "max_tokens": 4096,
            "temperature": self.temperature,
            "messages": api_messages,
        }
        if system_prompt:
            api_params["system"] = system_prompt

        # Convert and add tools
        if tools:
            try:
                api_params["tools"] = self._convert_tools_for_anthropic(tools)
            except Exception as e:
                raise RuntimeError(f"Tool conversion failed: {e}")

        # Call Anthropic API
        try:
            response = self.api_client.messages.create(**api_params)
        except Exception as e:
            raise RuntimeError(f"Anthropic API call failed: {e}")
        
        elapsed_time = round(time.time() - start_time, 4)

        # Detect tool calls
        if tools is not None and response.content and any(
            getattr(block, "type", "") == "tool_use" for block in response.content
        ):
            message_type = ToolCallRequestMessage
            response_tool_calls = []
            
            for block in response.content:
                if getattr(block, "type", "") == "tool_use":
                    tool_call = ToolCall(
                        id=getattr(block, "id", ""),
                        name=getattr(block, "name", ""),
                        arguments=json.dumps(getattr(block, "input", {})),
                        tool_type="function"
                    )
                    response_tool_calls.append(tool_call)
            
            content = "".join(getattr(block, "text", "") for block in response.content if getattr(block, "type", "") == "text")
            
        else:
            message_type = ChatResponseMessage
            response_tool_calls = None
            content = "".join(
                getattr(block, "text", "") for block in response.content if getattr(block, "type", "") == "text"
            )

        # Return structured response
        return message_type(
            role='assistant',
            content=content,
            message=response,
            prompt_tokens=getattr(response.usage, "input_tokens", 0),
            cached_tokens=getattr(response.usage, 'cache_read_input_tokens', 0),
            completion_tokens=getattr(response.usage, "output_tokens", 0),
            total_tokens=getattr(response.usage, "input_tokens", 0) + getattr(response.usage, "output_tokens", 0),
            time_elapsed=elapsed_time,
            tool_calls=response_tool_calls,
            source=self.client_info()
        )

    def _convert_messages_for_anthropic(self, messages):
        """
        Convert internal message format to Anthropic API format.
        This properly handles tool use and tool result messages while maintaining
        the required alternating user/assistant pattern and tool_use/tool_result correspondence.
        """
        api_messages = []
        i = 0
        
        while i < len(messages):
            msg = messages[i]
            
            # Handle dict format
            if isinstance(msg, dict):
                role = msg.get("role")
                content = msg.get("content", "")
                
                if role == "tool":
                    # This is a tool result - need to find the corresponding assistant message with tool_use
                    tool_call_id = msg.get("tool_call_id")
                    
                    # Look backwards to find the assistant message with matching tool_use
                    assistant_msg_found = False
                    for j in range(len(api_messages) - 1, -1, -1):
                        if (api_messages[j]["role"] == "assistant" and 
                            isinstance(api_messages[j]["content"], list)):
                            for block in api_messages[j]["content"]:
                                if (block.get("type") == "tool_use" and 
                                    block.get("id") == tool_call_id):
                                    assistant_msg_found = True
                                    break
                            if assistant_msg_found:
                                break
                    
                    if not assistant_msg_found:
                        # Skip this tool result as it has no corresponding tool_use
                        print(f"Warning: Skipping tool result with ID {tool_call_id} - no corresponding tool_use found")
                        i += 1
                        continue
                    
                    # Add tool result as user message
                    api_messages.append({
                        "role": "user",
                        "content": [{
                            "type": "tool_result",
                            "tool_use_id": tool_call_id,
                            "content": str(content)
                        }]
                    })
                else:
                    # Regular message
                    api_messages.append({
                        "role": role,
                        "content": str(content) if isinstance(content, str) else content
                    })
            
            # Handle object format
            else:
                role = getattr(msg, 'role', 'user')
                content = getattr(msg, 'content', '')
                
                if role == "tool":
                    # Tool result message
                    tool_call_id = getattr(msg, 'tool_call_id', None)
                    
                    if not tool_call_id:
                        print(f"Warning: Tool message missing tool_call_id, skipping")
                        i += 1
                        continue
                    
                    # Check if we have a corresponding tool_use in previous assistant message
                    assistant_msg_found = False
                    for j in range(len(api_messages) - 1, -1, -1):
                        if (api_messages[j]["role"] == "assistant" and 
                            isinstance(api_messages[j]["content"], list)):
                            for block in api_messages[j]["content"]:
                                if (block.get("type") == "tool_use" and 
                                    block.get("id") == tool_call_id):
                                    assistant_msg_found = True
                                    break
                            if assistant_msg_found:
                                break
                    
                    if not assistant_msg_found:
                        print(f"Warning: Skipping tool result with ID {tool_call_id} - no corresponding tool_use found")
                        i += 1
                        continue
                    
                    api_messages.append({
                        "role": "user",
                        "content": [{
                            "type": "tool_result",
                            "tool_use_id": tool_call_id,
                            "content": str(content)
                        }]
                    })
                
                elif hasattr(msg, 'message') and msg.message is not None:
                    # This is a message that stores the original Anthropic response
                    if hasattr(msg.message, 'content'):
                        # Extract content blocks from the stored Anthropic response
                        content_blocks = []
                        for block in msg.message.content:
                            if getattr(block, "type", "") == "text":
                                content_blocks.append({
                                    "type": "text",
                                    "text": getattr(block, "text", "")
                                })
                            elif getattr(block, "type", "") == "tool_use":
                                content_blocks.append({
                                    "type": "tool_use",
                                    "id": getattr(block, "id", ""),
                                    "name": getattr(block, "name", ""),
                                    "input": getattr(block, "input", {})
                                })
                        
                        api_messages.append({
                            "role": role,
                            "content": content_blocks if content_blocks else [{"type": "text", "text": str(content)}]
                        })
                    else:
                        # Fallback
                        api_messages.append({
                            "role": role,
                            "content": str(content)
                        })
                else:
                    # Simple message
                    api_messages.append({
                        "role": role,
                        "content": str(content)
                    })
            
            i += 1
        
        return api_messages

    def to_dict(self):
        return {
            'client_class': self.client_class,
            'model': self.model,
            'temperature': self.temperature
        }