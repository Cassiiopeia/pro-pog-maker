"""End-to-end proof: an MCP client drives create -> recommend -> auto-edit -> human volume edit -> resync -> render -> upload dry-run."""
import asyncio, json, sys, os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

CLIP = r"E:\StealSeriesGG\League-of-Legends__2026-12-06__02-55-37.mp4"
MUSIC = r"E:\pog-maker-output\music\synthetic_demo_140bpm.wav"
PROJ = r"E:\pog-maker-output\projects\mcp_session.pogproject.json"


def show(name, args, res):
    txt = res.content[0].text if res.content else ""
    try:
        txt = json.dumps(json.loads(txt), ensure_ascii=False)
    except Exception:
        pass
    print(f"\n>>> {name}({json.dumps(args, ensure_ascii=False)})\n{txt[:1100]}{' ...' if len(txt) > 1100 else ''}", flush=True)
    return json.loads(res.content[0].text) if res.content and not res.is_error else res


async def main():
    params = StdioServerParameters(command=sys.executable, args=["-m", "pro_pog_maker.agent.mcp_server"], env=dict(os.environ))
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            print("TOOLS:", ", ".join(t.name for t in tools.tools))

            async def call(n, **a):
                return show(n, a, await s.call_tool(n, a))
            await call("create_project", project=PROJ, clip=CLIP)
            await call("recommend_music", limit=5)
            await call("set_fields", project=PROJ, changes={"music.path": MUSIC, "music.title": "synthetic demo (stand-in for the chosen track)"})
            await call("auto_edit", project=PROJ)
            print("\n--- human edits in the UI: volume 0.5 + trim start 20s (locked) ---")
            await call("set_fields", project=PROJ, changes={"music.volume": 0.5, "trim.start": 20.0}, actor="human")
            await call("set_fields", project=PROJ, changes={"music.volume": 0.9})   # agent tries to overwrite -> skipped
            await call("suggest", project=PROJ, text="이 구간이 길어 보여요. 길이를 28초로 줄일까요?", patch={"length_sec": 28})
            await call("resync", project=PROJ)
            await call("get_timeline", project=PROJ)
            await call("render", project=PROJ)
            await call("get_history", project=PROJ, limit=6)
            await call("upload_short", project=PROJ)  # dry run only


asyncio.run(main())
