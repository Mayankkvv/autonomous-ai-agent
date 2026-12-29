<p align="center">
  <a href="https://autonomous-ai-agent-n80y.onrender.com/ui"><img src="docs/assets/agentos.svg" width="100%" alt="AgentOS — Autonomous AI Research Agent"></a>
</p>

<p align="center">
  <strong><a href="https://autonomous-ai-agent-n80y.onrender.com/ui">Try the live app</a></strong> &nbsp; · &nbsp;
  <a href="https://autonomous-ai-agent-n80y.onrender.com/docs">Explore the API</a> &nbsp; · &nbsp;
  <a href="#quickstart">Run locally</a> &nbsp; · &nbsp;
  <a href="#tech-stack">Tech stack</a>
</p>

<p align="center">
  <a href="https://github.com/Mayankkvv/autonomous-ai-agent/commits/main"><img src="https://img.shields.io/github/last-commit/Mayankkvv/autonomous-ai-agent?style=flat-square&amp;logo=github&amp;labelColor=151F36&amp;color=4169D8" alt="Last commit"></a>
  <a href="https://github.com/Mayankkvv/autonomous-ai-agent/stargazers"><img src="https://img.shields.io/github/stars/Mayankkvv/autonomous-ai-agent?style=flat-square&amp;logo=github&amp;labelColor=151F36&amp;color=7857BE" alt="GitHub stars"></a>
  <a href="https://github.com/Mayankkvv/autonomous-ai-agent/forks"><img src="https://img.shields.io/github/forks/Mayankkvv/autonomous-ai-agent?style=flat-square&amp;logo=github&amp;labelColor=151F36&amp;color=11766F" alt="GitHub forks"></a>
</p>

AgentOS turns a question into a research plan, gathers evidence, and critiques the draft before presenting the answer. Follow each stage in the chat interface or stream the same events into your own app.

> **Try a comparison**
>
> Compare lithium-ion and sodium-ion batteries for grid storage. Use a table for cost, lifetime, and availability, then explain which trade-off matters most.

## How it works

| Stage | What happens | What you see |
| :--- | :--- | :--- |
| **01 · Plan** | The [planner](app/agents/planner.py) breaks the question into smaller research tasks. | Task count and estimated complexity |
| **02 · Research** | The [researcher](app/agents/researcher.py) checks the cache, selects tools, and combines findings. | Tools used, findings, and cache status |
| **03 · Critique** | The [critic](app/agents/critic.py) checks the draft for gaps and suggests improvements. | A score out of 10 and a revision indicator |

The [pipeline](app/services/pipeline.py) sends progress and answer text as server-sent events. The [chat interface](frontend/index.html) renders Markdown headings, lists, tables, links, and code blocks. Reopen a session to read the same formatting later.

## Tech stack

<img src="docs/assets/stack.svg" width="100%" alt="Python, FastAPI, Pydantic, Groq, Tavily, arXiv, HTML5, CSS, JavaScript, pytest, Docker and Render">

- **Inference** runs through [Groq](https://console.groq.com/) with `openai/gpt-oss-20b` as the default model.
- **Research** uses [Tavily](https://www.tavily.com/), Wikipedia, arXiv, DuckDuckGo Instant Answers, and a model-based fallback. See the [tool registry](app/tools/registry.py).
- **Storage** combines IndexedDB for browser history with JSON files for server conversations and cached research.

## Quickstart

Use Python 3.11 or 3.12 and a [Groq API key](https://console.groq.com/keys). The frontend is served by FastAPI, so one process runs the whole app.

```bash
git clone https://github.com/Mayankkvv/autonomous-ai-agent.git
cd autonomous-ai-agent
python -m venv .venv
```

Activate the environment and copy the configuration template.

| Shell | Activate | Create the config file |
| :--- | :--- | :--- |
| macOS / Linux | `source .venv/bin/activate` | `cp .env.example .env` |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` | `Copy-Item .env.example .env` |

Set `GROQ_API_KEY` in `.env`. Optionally add `TAVILY_API_KEY` for Tavily search or change `GROQ_MODEL` to another model your Groq account can access. Keep the file out of version control.

```bash
python -m pip install -r requirements.txt
python main.py
```

Open [local chat](http://localhost:8000/ui), [interactive API docs](http://localhost:8000/docs), or the [health check](http://localhost:8000/api/v1/health).

<details>
<summary><strong>Run with Docker Compose or deploy to Render</strong></summary>

With Docker Compose, create the same `.env` file and run the following command from the repository root. The [Compose configuration](docker-compose.yaml) mounts `data/` and `logs/` on the host.

```bash
docker compose up --build
```

For Render, connect your fork as a Blueprint using [render.yaml](render.yaml). Supply the API keys in the Render dashboard. The service starts Uvicorn and checks `/api/v1/health`.

</details>

## API examples

Stream a question from a terminal with the local server running. The `-N` flag disables curl's output buffering.

```bash
curl -N http://localhost:8000/api/v1/agent/stream \
  -H "Content-Type: application/json" \
  -d '{"query":"How does a solar cell convert light into electricity?"}'
```

Watch for `pipeline_start`, `step`, `answer_start`, `token`, and `done` events. A failed run can emit `error`. To add a follow-up to the same server session, include the returned `session_id` in the next request.

| Method | Route | Purpose |
| :--- | :--- | :--- |
| POST | `/api/v1/agent/run` | Return one JSON response with the answer and pipeline trace |
| POST | `/api/v1/agent/stream` | Stream progress and answer text |
| GET | `/api/v1/agent/tools` | Check which research tools are available |
| GET | `/api/v1/agent/memory/sessions` | List recent server sessions |
| GET | `/api/v1/agent/memory/session/{session_id}` | Read a conversation, optionally limited by `last_n` |
| GET | `/api/v1/agent/stats` | Read server session, message, and cache totals |

## Sessions and privacy

**In the browser**, Sessions lists chats by latest activity and displays creation times in your local time zone. Sessions and Messages count history saved in this browser for this site. Use **Export** before clearing site data and **Import** to move chats to another browser.

**On the server**, cache counters cover active research entries and their hits. Server conversation totals include all clients. Files on ephemeral hosting can disappear during a restart or deployment.

> [!IMPORTANT]
> The server memory endpoints are unauthenticated. Avoid sensitive queries on the public demo. Restrict access before hosting private conversations.

## Testing and contributing

Run the model and history tests locally with mocked model responses.

```bash
python -m pytest -q test_llm_model.py test_history.py
```

For integration checks, start the local server and run `python test_pipeline.py` in a second terminal. These checks can use live API quota.

[Report an issue](https://github.com/Mayankkvv/autonomous-ai-agent/issues) or open a pull request from a feature branch. Include what changed, how you tested it, and a screenshot for visual changes.

---

<sub>Built by <a href="https://github.com/Mayankkvv">Mayankkvv</a> · Technology marks from <a href="https://simpleicons.org/">Simple Icons</a> and <a href="https://github.com/lobehub/lobe-icons">LobeHub Icons</a> (<a href="docs/assets/LobeHub-LICENSE.txt">MIT license</a>). All trademarks belong to their respective owners.</sub>
