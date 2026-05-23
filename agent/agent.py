import asyncio
from google import genai
from google.genai import types
from mcp import ClientSession
from mcp.client.sse import sse_client
import os
from dotenv import load_dotenv
try:
    import dns_fix
except ImportError:
    pass

load_dotenv()


MCP_URL = "http://127.0.0.1:8000/sse"
gemini_client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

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

async def ask(user_message: str) -> str:
    conversation_history.append(
        types.Content(role="user", parts=[types.Part(text=user_message)])
    )

    async with sse_client(MCP_URL) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            print("MCP connected, listing tools...")
            mcp_tools = (await session.list_tools()).tools
            tools = build_gemini_tools(mcp_tools)

            while True:
                print("Calling Gemini...")
                response = gemini_client.models.generate_content(
                    model="gemini-2.5-flash",
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        tools=tools
                    ),
                    contents=conversation_history
                )
                print("Gemini responded.")

                candidate = response.candidates[0]
                has_function_call = any(part.function_call for part in candidate.content.parts)

                if has_function_call:
                    conversation_history.append(
                        types.Content(role="model", parts=candidate.content.parts)
                    )
                    tool_results = []
                    for part in candidate.content.parts:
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
                    reply = response.text
                    conversation_history.append(
                        types.Content(role="model", parts=[types.Part(text=reply)])
                    )
                    return reply

async def main():
    print("Live Race Agent ready. Type your question or 'quit' to exit.\n")
    while True:
        question = input("You: ").strip()
        if question.lower() == "quit":
            break
        answer = await ask(question)
        print(f"Agent: {answer}\n")

asyncio.run(main())
