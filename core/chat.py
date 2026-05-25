from typing import Dict
from core.llmcall import LLM
from mcp_client import MCPClient
from core.tools import ToolManager


class Chat:
    def __init__(self, llm_service: LLM, clients: dict[str, MCPClient]):
        self.llm_service: LLM = llm_service
        self.clients: dict[str, MCPClient] = clients
        self.messages: list[Dict] = []

    async def _process_query(self, query: str):
        self.messages.append({"role": "user", "content": query})

    async def run(self, query: str) -> str:
        await self._process_query(query)

        while True:
            response = await self.llm_service.chat(
                messages=self.messages,
                tools=await ToolManager.get_all_tools(self.clients),
            )

            self.llm_service.add_assistant_message(
                self.messages, response["message"]
            )

            if response["stop_reason"] == "tool_calls":
                print(response["text"])
                tool_result_messages = await ToolManager.execute_tool_requests(
                    self.clients, response["message"].tool_calls or []
                )
                self.messages.extend(tool_result_messages)
            else:
                return response["text"]
