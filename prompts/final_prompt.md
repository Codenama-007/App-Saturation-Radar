> use ponytail for coding and RTK for token cost minimizing
  here is the plan
  refer the file @[final_prompt.md]
  i am already using Langchain_groq in @[ml_service/llm.py] it is commented out
  and use langchain-openrouter for using the it add that dependency in @[ml_service/requirements.txt]
  refer the code block in @[final_prompt.md]
  if you feel confused ask questions from me but dont hallucinate

Implement **Phase 2: Model Routing** in the App Saturation Radar project.

### Objective

Use two external model providers based on task complexity:

- **OpenRouter:** Lightweight tasks.
- **GPT-OSS:** Complex reasoning and research tasks.

No local Ollama model loading.

### Step 1 — Inspect existing implementation

Inspect:
- `ml_service/llm.py`
- `ml_service/nodes.py`
- `ml_service/graph.py`
- Existing model configuration.
- `.env.example` and environment-variable usage.
- Every existing LLM invocation.

Identify each node's responsibility, current model usage, expected output format, and dependencies.

Do not modify files until the inspection is complete.

### Step 2 — Centralize model configuration

Configure:

**OpenRouter**
- API key
- Base URL
- Model ID
- Temperature
- Token limits
- Timeout

**GPT-OSS**
- API key
- Provider endpoint
- Model ID
- Temperature
- Token limits
- Timeout

Keep all credentials in environment variables. Never hardcode API keys.

### Step 3 — Implement separate model clients

Create two reusable clients:

- `lightweight_llm` → OpenRouter.
- `complex_llm` → GPT-OSS.

Maintain compatible invocation interfaces wherever possible to minimize changes to existing LangGraph nodes.

### Step 4 — Assign models to nodes

Use the following proposed assignments:

| Node | Model |
|---|---|
| `understand_intent` | OpenRouter |
| `generate_query` | OpenRouter |
| `discover_and_classify` | OpenRouter |
| `evaluate_research` | GPT-OSS |
| `compare_products` | GPT-OSS |
| `suggest_features` | GPT-OSS |
| `calculate_scores` | Existing deterministic Python implementation |

Verify the actual node responsibilities before applying these assignments. Do not force an LLM into a node that does not need one.

### Step 5 — Error handling

Implement:
- Request timeouts.
- Rate-limit handling.
- Controlled retries.
- Provider failure handling.
- Invalid structured-output handling.

Avoid unlimited retries and unnecessary fallback calls.

### Step 6 — Testing and evaluation

Test:
- Each provider independently.
- Every node using its assigned model.
- Structured JSON output validity.
- Provider failures and timeouts.
- Complete LangGraph execution.
- Existing cache behaviour.
- Existing evaluation dataset.

Measure:
- Response quality.
- Latency.
- Token consumption.
- API cost.
- Failure rate.
- End-to-end execution time.

### Constraints

1. No local model loading.
2. No additional LLM calls solely for routing.
3. Preserve existing LangGraph topology.
4. Preserve existing state schemas and node contracts.
5. Do not unnecessarily modify prompts.
6. Keep semantic caching and embedding implementation unchanged.
7. Keep deterministic Python scoring.
8. Maintain Render 512 MB memory compatibility.
9. Do not expose API credentials in logs.
10. Do not refactor unrelated code.

### Working procedure

1. Inspect the existing architecture.
2. Map all LLM calls and their responsibilities.
3. Present the proposed file-level changes.
4. Wait for approval before modifying files.
5. Implement the model clients and routing.
6. Run relevant tests.
7. Report modified files, test results, latency, cost, and unresolved issues.

**Important:** Base all changes on the actual repository implementation. Do not invent functions, configurations, or provider endpoints. If GPT-OSS provider details are missing, ask before implementing that integration.

## Code block for langchain-OpenRouter 
from langchain_openrouter import ChatOpenRouter

os.environ["OPENROUTER_API_KEY"] = "sk-or-v1-..."

llm = ChatOpenRouter(
    model="openrouter/free",  # Or pin a specific model like "nvidia/nemotron-3-ultra-550b-a55b:free"
)