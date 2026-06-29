import json
import uuid
from typing import Any

import httpx
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from openai import AsyncOpenAI
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from memory.working import (
    add_message,
    anchor_message,
    clear_working_memory,
    get_working_memory,
    init_working_memory,
    set_context_level,
)
from memory.short_term import get_recent_context, store_session_summary
from memory.long_term import retrieve_long_term_context
from tools.filesystem import list_notes, read_note, write_note
from tools.web_tools import fetch_url, search_arxiv, get_github_repo
from tools.knowledge_tools import get_context, get_note_content, query_graph
from models.database import get_db

router = APIRouter()

client = AsyncOpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url=settings.DEEPSEEK_BASE_URL,
)

# Available tools for function calling
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "Search the user's knowledge base (notes, concepts, papers) using hybrid retrieval",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "top_k": {"type": "integer", "description": "Number of results", "default": 5},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_note",
            "description": "Get the full content of a specific note",
            "parameters": {
                "type": "object",
                "properties": {"slug": {"type": "string", "description": "Note slug"}},
                "required": ["slug"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_note_to_vault",
            "description": "Write a new note to the Obsidian vault",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path in vault"},
                    "content": {"type": "string", "description": "Markdown content"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_vault_notes",
            "description": "List notes in a vault folder",
            "parameters": {
                "type": "object",
                "properties": {"folder": {"type": "string", "description": "Folder path", "default": ""}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_web",
            "description": "Search the web for current information",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "URL to fetch"}},
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_knowledge_graph",
            "description": "Query the Neo4j knowledge graph",
            "parameters": {
                "type": "object",
                "properties": {"cypher": {"type": "string", "description": "Cypher query"}},
                "required": ["cypher"],
            },
        },
    },
]


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    use_knowledge_base: bool = True


class ChatResponse(BaseModel):
    session_id: str
    response: str
    context_used: list[str]
    memory_tier: str


@router.post("/send", response_model=ChatResponse)
async def send_message(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    session_id = req.session_id or str(uuid.uuid4())
    mem = await get_working_memory(session_id)

    # Progressive disclosure: start at level 0, escalate if needed
    await set_context_level(session_id, 0)

    # Build context from memory tiers
    context_used = []

    # Get relevant long-term context
    if req.use_knowledge_base:
        lt_context = await retrieve_long_term_context(req.message, max_results=5)
        context_used = [c["slug"] for c in lt_context]
    else:
        lt_context = []

    # Get recent short-term context (skip db queries if kb is disabled)
    if req.use_knowledge_base:
        st_context = await get_recent_context()
    else:
        st_context = []

    # Build system prompt with progressive disclosure
    system_prompt = _build_system_prompt(lt_context, st_context, mem)

    messages = [{"role": "system", "content": system_prompt}]
    messages += mem.get("messages", [])[-20:]
    messages.append({"role": "user", "content": req.message})

    # Call DeepSeek with function calling
    response = await client.chat.completions.create(
        model=settings.AI_CHAT_MODEL,
        messages=messages,
        temperature=0.7,
        max_tokens=2048,
        timeout=httpx.Timeout(30.0, connect=10.0),
    )

    assistant_message = response.choices[0].message

    # Handle tool calls
    if assistant_message.tool_calls:
        for tool_call in assistant_message.tool_calls:
            func_name = tool_call.function.name
            func_args = json.loads(tool_call.function.arguments)

            tool_result = await _execute_tool(func_name, func_args)

            messages.append({"role": "assistant", "content": None, "tool_calls": [tool_call]})
            messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": json.dumps(tool_result)})

        # Second call with tool results
        response = await client.chat.completions.create(
            model=settings.AI_CHAT_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=4096,
        )
        assistant_message = response.choices[0].message

    final_response = assistant_message.content or ""

    # Update working memory
    await add_message(session_id, "user", req.message)
    await add_message(session_id, "assistant", final_response)

    return ChatResponse(
        session_id=session_id,
        response=final_response,
        context_used=context_used,
        memory_tier=_determine_memory_tier(lt_context, st_context),
    )


@router.websocket("/ws/{session_id}")
async def chat_websocket(websocket: WebSocket, session_id: str):
    """Streaming chat via WebSocket with progressive context loading."""
    await websocket.accept()
    await init_working_memory(session_id)

    try:
        while True:
            data = await websocket.receive_json()
            message = data.get("message", "")

            if message.startswith("/end"):
                summary = await clear_working_memory(session_id)
                await store_session_summary(session_id, summary)
                await websocket.send_json({"type": "session_ended", "summary": summary})
                break

            # Get relevant context
            lt_context = await retrieve_long_term_context(message, max_results=5)

            # Build messages
            mem = await get_working_memory(session_id)
            system_prompt = _build_system_prompt(lt_context, [], mem)
            messages = [{"role": "system", "content": system_prompt}]
            messages += mem.get("messages", [])[-10:]
            messages.append({"role": "user", "content": message})

            # Stream response
            stream = await client.chat.completions.create(
                model=settings.AI_CHAT_MODEL,
                messages=messages,
                stream=True,
                temperature=0.7,
                max_tokens=4096,
            )

            full_response = ""
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    token = chunk.choices[0].delta.content
                    full_response += token
                    await websocket.send_json({"type": "token", "content": token})

            # Store in working memory
            await add_message(session_id, "user", message)
            await add_message(session_id, "assistant", full_response)

            # Send context info
            await websocket.send_json({
                "type": "context",
                "sources": [c["slug"] for c in lt_context],
            })

    except WebSocketDisconnect:
        summary = await clear_working_memory(session_id)
        await store_session_summary(session_id, summary)


async def _execute_tool(func_name: str, args: dict) -> Any:
    """Execute a tool function and return results."""
    tool_map = {
        "search_knowledge_base": lambda: get_context(args["query"], args.get("top_k", 5)),
        "get_note": lambda: get_note_content(args["slug"]),
        "write_note_to_vault": lambda: write_note(args["path"], args["content"]),
        "list_vault_notes": lambda: list_notes(args.get("folder", "")),
        "search_web": lambda: fetch_url(args["url"]),
        "query_knowledge_graph": lambda: query_graph(args["cypher"]),
    }

    handler = tool_map.get(func_name)
    if handler:
        try:
            result = await handler()
            return result
        except Exception as e:
            return {"error": str(e)}
    return {"error": f"Unknown tool: {func_name}"}


def _build_system_prompt(
    lt_context: list[dict],
    st_context: list[dict],
    working_memory: dict,
) -> str:
    """Build progressive disclosure system prompt."""

    context_level = working_memory.get("context_level", 0)
    kb_context = ""

    if context_level >= 0 and lt_context:
        # Level 0: titles + summaries only
        kb_context = "Relevant knowledge base entries:\n"
        for c in lt_context[:5]:
            kb_context += f"- [{c.get('title', '')}] (L{c.get('digest_level', 0)}): {c.get('summary', '')[:200]}\n"

    if context_level >= 2 and lt_context:
        # Level 2+: full content for deep dives
        kb_context += "\nFull content available for the top results above. Use get_note() to retrieve if needed.\n"

    if context_level >= 3 and st_context:
        kb_context += "\nRecent activity:\n"
        for ctx in st_context[-3:]:
            kb_context += f"- {ctx.get('content', '')[:300]}\n"

    return f"""You are Synapse, the AI assistant of an "自进化AI知识库" (self-evolving knowledge base). You help the user learn, think deeply, and build knowledge.

You have access to the user's Obsidian vault, PostgreSQL knowledge index, and Neo4j knowledge graph. Use the available tools to retrieve relevant knowledge before answering.

Your style:
- Be concise and insightful
- When relevant, reference the user's own notes
- Suggest connections the user might not have noticed
- If you detect a knowledge gap, point it out and suggest what to read

{kb_context}

Current session context level: {context_level}/3 (progressive disclosure)
"""


def _determine_memory_tier(lt_context: list, st_context: list) -> str:
    if lt_context and st_context:
        return "L3+L2"
    elif lt_context:
        return "L3"
    elif st_context:
        return "L2"
    return "L1 (working only)"
