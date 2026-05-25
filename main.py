import asyncio
import sys
import os
from dotenv import load_dotenv
from contextlib import AsyncExitStack
from openai import AsyncOpenAI

from mcp_client import MCPClient
from core.llmcall import LLM
from core.cli_chat import CliChat
from core.cli import CliApp

load_dotenv()

_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
_DEFAULT_MODEL = "openai/gpt-4o-mini"
_REQUEST_TIMEOUT = 60.0


async def main():
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise EnvironmentError("OPENROUTER_API_KEY not set. Add it to .env.")

    client = AsyncOpenAI(
        base_url=_OPENROUTER_BASE_URL,
        api_key=api_key,
        default_headers={
            "X-Title": "CLI Starter",
            "HTTP-Referer": "https://github.com/anthropics/anthropic-sdk-python",
        },
        timeout=_REQUEST_TIMEOUT,
        max_retries=0,  # handled manually in LLM.chat with backoff
    )
    model = os.getenv("OPENROUTER_MODEL", _DEFAULT_MODEL)
    llm_service = LLM(client=client, model=model)

    command, args = (
        ("uv", ["run", "mcp_server.py"])
        if os.getenv("USE_UV", "0") == "1"
        else ("python", ["mcp_server.py"])
    )

    server_scripts = sys.argv[1:]

    async with AsyncExitStack() as stack:
        doc_client = await stack.enter_async_context(
            MCPClient(command=command, args=args)
        )
        clients = {"doc_client": doc_client}

        for i, server_script in enumerate(server_scripts):
            client_id = f"client_{i}_{server_script}"
            mcp_client = await stack.enter_async_context(
                MCPClient(command="uv", args=["run", server_script])
            )
            clients[client_id] = mcp_client

        chat = CliChat(
            doc_client=doc_client,
            clients=clients,
            llm_service=llm_service,
        )

        cli = CliApp(chat)
        await cli.initialize()
        await cli.run()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())
