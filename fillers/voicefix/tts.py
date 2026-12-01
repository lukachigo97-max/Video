import asyncio, os, sys, ssl, json
import edge_tts, certifi
# trust the session proxy CA as well
os.environ["SSL_CERT_FILE"] = "/root/.ccr/ca-bundle.crt"
async def go(text, voice, rate, out):
    c = edge_tts.Communicate(text, voice, rate=rate, proxy=os.environ.get("HTTPS_PROXY"), boundary="WordBoundary")
    marks = []
    with open(out, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary": marks.append((ch["offset"]/1e7, ch["duration"]/1e7, ch["text"]))
    print(out, marks)
text, voice, rate, out = sys.argv[1:5]
asyncio.run(go(text, voice, rate, out))
