"""One-page web demo. Local: uvicorn app.main:app --reload  ->  http://127.0.0.1:8000"""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from agent import config
from agent.loop import run_agent

app = FastAPI(title="Export Control Agent")


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=500)    # short questions only: keeps cost bounded


@app.post("/ask")
def ask(body: Ask):
    r = run_agent(body.question)
    return {"answer": r.answer, "flagged": r.flagged, "flag_reasons": r.flag_reasons,
            "tool_calls": [c["name"] for c in r.tool_calls], "model": config.MODEL,
            "seconds": r.seconds}


# Not /healthz: Cloud Run reserves some paths ending in "z" (cloud.google.com/run/docs/issues).
@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Export Control Agent</title>
<style>body{font:16px/1.5 system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 16px;color:#222}
textarea{width:100%;height:80px;font:inherit;padding:8px}button{font:inherit;padding:8px 16px;margin-top:8px}
#out{white-space:pre-wrap;background:#f6f6f6;padding:16px;border-radius:6px;margin-top:16px;min-height:40px}
.meta{color:#666;font-size:14px}.flag{color:#a40000;font-weight:600}</style></head><body>
<h1>Export Control Agent</h1>
<p class="meta">Matches an item description to EU 2021/821 Annex I and US EAR Part 774 entries, with citations.
Public sources only. Not legal advice.</p>
<textarea id="q">Is a 5-axis machine tool with a positioning accuracy of 4 µm controlled under the EU list?</textarea>
<button id="go">Ask</button><div id="flag" class="flag"></div><div id="out"></div><div id="meta" class="meta"></div>
<script>
document.getElementById('go').addEventListener('click', async () => {
  const out = document.getElementById('out'), meta = document.getElementById('meta'), flag = document.getElementById('flag');
  out.textContent = 'Thinking...'; meta.textContent = ''; flag.textContent = '';
  const res = await fetch('/ask', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({question: document.getElementById('q').value})});
  const data = await res.json();
  if (!res.ok) { out.textContent = 'Error: ' + JSON.stringify(data); return; }
  out.textContent = data.answer;
  if (data.flagged) flag.textContent = 'Flagged for human review: ' + data.flag_reasons.join('; ');
  meta.textContent = data.model + ' · tools: ' + data.tool_calls.join(', ') + ' · ' + data.seconds + 's';
});
</script></body></html>"""
