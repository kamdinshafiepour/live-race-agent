try:
    import dns_fix
except ImportError:
    pass

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from google import genai
from google.genai import types
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.sse import sse_client
from contextlib import asynccontextmanager
from .bigquery_tools import get_race_summary, get_recent_events
import os

load_dotenv()

gemini_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MCP_URL = os.getenv("MCP_URL", "http://localhost:8000/sse")

system_prompt = "You are a live Formula E race analyst. Answer questions using the available tools. Be concise and direct."

conversation_history = []

def build_gemini_tools(mcp_tools) -> list:
    declarations = []
    for tool in mcp_tools:
        properties = {}
        required = tool.inputSchema.get("required", [])
        for prop_name, prop_info in tool.inputSchema.get("properties", {}).items():
            properties[prop_name] = types.Schema(
                type=prop_info["type"].upper(),
                description=prop_info.get("description", "")
            )
        declarations.append(types.FunctionDeclaration(
            name=tool.name,
            description=tool.description,
            parameters=types.Schema(
                type="OBJECT",
                properties=properties,
                required=required
            )
        ))
    return [types.Tool(function_declarations=declarations)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield

app = FastAPI(lifespan=lifespan)


async def run_agent(user_message: str) -> str:
    conversation_history.append(
        types.Content(role="user", parts=[types.Part(text=user_message)])
    )

    async with sse_client(MCP_URL) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            mcp_tools = (await session.list_tools()).tools
            tools = build_gemini_tools(mcp_tools)

            while True:
                response = gemini_client.models.generate_content(
                    model="gemini-2.5-flash",
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        tools=tools
                    ),
                    contents=conversation_history
                )

                candidate = response.candidates[0]
                parts = candidate.content.parts or []
                print(f"Finish reason: {candidate.finish_reason}")
                print(f"Parts: {parts}")
                print(f"Response text: {response.text}")
                has_function_call = any(part.function_call for part in parts)

                if has_function_call:
                    conversation_history.append(
                        types.Content(role="model", parts=candidate.content.parts)
                    )
                    tool_results = []
                    for part in parts:
                        if part.function_call:
                            fc = part.function_call
                            print(f"[Tool call: {fc.name}({dict(fc.args)})]")
                            result = await session.call_tool(fc.name, dict(fc.args))
                            result_data = {"result": result.content[0].text}
                            tool_results.append(types.Part.from_function_response(
                                name=fc.name,
                                response=result_data
                            ))
                    conversation_history.append(
                        types.Content(role="tool", parts=tool_results)
                    )
                else:
                    reply = response.text or ""
                    if not reply:
                        return "I couldn't get a response. Please try asking again."
                    conversation_history.append(
                        types.Content(role="model", parts=[types.Part(text=reply)])
                    )
                    return reply


class ChatRequest(BaseModel):
    message: str


@app.post("/chat")
async def chat(request: ChatRequest):
    reply = await run_agent(request.message)
    return {"reply": reply}


@app.get("/leaderboard")
async def leaderboard():
    return get_race_summary()


@app.get("/events")
async def events():
    return get_recent_events()


@app.get("/")
async def root():
    return FileResponse("static/index.html")


app.mount("/static", StaticFiles(directory="static"), name="static")
