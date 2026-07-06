Markdown# 🔍 TruthLens AI

TruthLens AI is an intelligent, multi-agent truth-verification and semantic analysis workspace engineered natively within the **Google Antigravity platform** using the code-first **Agent Development Kit (ADK 2.0)** framework. 

By shifting away from fragile single-prompt AI workflows, TruthLens handles complex text payloads by distributing the cognitive workload asynchronously across a team of coordinated sub-agents. It strips emotional framing, isolates atomic assertions, verifies contextual logical progression, and hosts a live interoperable gateway compliant with the **Model Context Protocol (MCP)** specification.

---

## 🏗️ Architectural Overview

TruthLens leverages the **ADK 2.0 Graph Workflow engine** inside the Google Antigravity ecosystem to manage predictable data state transitions without context degradation.

[ Input Payload ]│▼🛡️ [ Edge Security Guardrails ] ── (400 Bad Request if Malformed)│▼🤖 [ claim_extractor Agent ] ──── (Filters fluff, fragments atomic claims)│▼🤖 [ fact_checker Agent ] ─────── (Maps logical fallacies & structural bias)│▼🤖 [ verdict_agent Agent ] ────── (Computes Credibility Index & updates state)│▼📊 [ Interactive Dashboard / Live MCP Manifest ]
### Core Execution Tiers (`agents.py`)
1. **`claim_extractor`**: Operates as an objective structural parser. It ingests raw unstructured data, eliminates marketing hyperbole, and breaks text down into an array of isolated, verifiable claims.
2. **`fact_checker`**: Performs deep cognitive evaluation over the isolated assertions, checking for structural inconsistencies and classic logical errors (non-sequiturs, false dichotomies, ad hominem attacks).
3. **`verdict_agent`**: Consolidates downstream agent diagnostic payloads, applies a deterministic scoring matrix, and maps the final multi-dimensional safety matrix to the frontend workspace.

---

## 🛡️ Defensive Engineering & Security Guardrails

TruthLens is designed with a defense-in-depth layout to prevent exploitation at the application edge:
* **Shift-Left PII Sanitization:** A regex-driven middleware layer automatically redacts sensitive personal identifiers (PII), such as email configurations and system strings, prior to invoking downstream model layers.
* **Validation Edge Gate:** Strict input constraints reject empty or malformed inputs right at the API threshold, returning a quick `400 Bad Request` safety block to prevent endpoint exhaustion and injection attacks.

---

## 🌐 Model Context Protocol (MCP) Interoperability

The backend gateway surfaces an active, compliant **Model Context Protocol (MCP)** tool manifest endpoint at `/mcp/manifest`. 

This maps our multi-agent pipeline into standard JSON-RPC tool contracts. Any outside agentic ecosystem, autonomous AI client, or enterprise network can discover, parse, and execute TruthLens live as a standard modular plug-in without custom manual code integrations.

---

## 🚀 Local Installation & Setup

### Prerequisites
* Python 3.11+
* Docker (for containerized deployments)
* A valid Google AI Studio/Gemini API Key

### Standard Local Deployment
1. Clone the repository:
   ```bash
   git clone [https://github.com/manidharreddy0909/truthlens.git](https://github.com/manidharreddy0909/truthlens.git)
   cd truthlens
Set up your virtual environment and install dependencies:Bashpython -m venv .venv
source .venv/bin/activate  # On Windows use: .venv\Scripts\activate
pip install -r requirements.txt
Create a .env file in the root directory:Code snippetGOOGLE_API_KEY=your_actual_gemini_api_key_here
PYTHONUNBUFFERED=1
Launch the application:Bashpython main.py
Open your browser and navigate to http://localhost:8080 to access the interactive dashboard workspace.🐳 Containerization & Cloud DeploymentTruthLens is configured with an unbuffered, multi-stage Dockerfile optimal for deployment on Cloud Run or Render.Build and run the container locally:Bashdocker build -t truthlens:latest .
docker run -p 8080:8080 --env-file .env truthlens:latest
Note: The environment runs with PYTHONUNBUFFERED=1 ensuring that all process execution tracing is streamed live to your cloud logger instantly for immediate pipeline monitoring.🛠️ Technology StackDevelopment platform: Google Antigravity Application & IDE  Agentic Framework: Google Agent Development Kit (ADK 2.0)Core Routing Runtime: Python 3.11 / FastAPI / Pydantic v2Interoperability Standard: Model Context Protocol (MCP) Manifest JSON Schema
