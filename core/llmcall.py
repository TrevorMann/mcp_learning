import asyncio
import json
import random
from typing import Optional, Union
from openai import RateLimitError
from mcp.types import Tool, PromptMessage, TextContent

_MAX_RETRIES = 6
_BASE_DELAY = 1.0
_MAX_DELAY = 60.0


class LLM:
    def __init__(self, client, model: str):
        self.client = client
        self.model = model

    def add_user_message(self, messages: list, content: Union[str, list]):
        messages.append({"role": "user", "content": content})

    def add_assistant_message(self, messages: list, message):
        msg = {"role": "assistant", "content": message.content}
        if message.tool_calls:
            msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in message.tool_calls
            ]
        messages.append(msg)

    async def chat(
        self,
        messages: list,
        tools: Optional[list[Tool]] = None,
        temperature: float = 1.0,
    ) -> dict:
        params = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }

        if tools:
            params["tools"] = to_openai_tools(tools)
            params["tool_choice"] = "auto"

        last_exc: RateLimitError | None = None
        for attempt in range(_MAX_RETRIES):
            try:
                response = await self.client.chat.completions.create(**params)
                message = response.choices[0].message
                return {
                    "message": message,
                    "stop_reason": response.choices[0].finish_reason,
                    "text": message.content or "",
                }
            except RateLimitError as e:
                last_exc = e
                retry_after = None
                if hasattr(e, "response") and e.response is not None:
                    retry_after = e.response.headers.get("retry-after")
                if retry_after is not None:
                    delay = float(retry_after)
                else:
                    delay = min(_BASE_DELAY * (2 ** attempt) + random.uniform(0, 1), _MAX_DELAY)
                print(f"Rate limited (attempt {attempt + 1}/{_MAX_RETRIES}). Retrying in {delay:.1f}s…")
                await asyncio.sleep(delay)

        raise last_exc


def to_openai_tools(tool_list: list[Tool]):
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": {
                    "type": "object",
                    "properties": tool.inputSchema.get("properties", {}),
                    "required": tool.inputSchema.get("required", []),
                },
            },
        }
        for tool in tool_list
    ]


def to_openai_messages(messages: list[PromptMessage]) -> list[dict]:
    return [
        {"role": m.role, "content": m.content.text}
        for m in messages
        if isinstance(m.content, TextContent)
    ]
