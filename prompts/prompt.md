# Task: Refactor Competitive Research and Differentiator Generation into an Agentic Research Workflow

I have provided the existing project files containing the implementation for:

- Competitor discovery and classification.
- Competitive analysis.
- Saturation and opportunity scoring.
- Differentiator generation.

Your task is to inspect the existing implementation and refactor the research architecture without unnecessarily changing the existing business logic.

## 1. First: Inspect the existing implementation

Before modifying anything:

1. Read the existing LangGraph workflow and related files.
2. Identify how competitors are currently discovered, classified and analysed.
3. Identify how saturation and opportunity scores are calculated.
4. Identify how differentiators are currently generated.
5. Identify the existing web-search implementation.
6. Understand the existing AppState schema and how information flows between graph nodes.

Do not assume the architecture. Follow the actual implementation.

## 2. Refactor into tools

Move the appropriate research functionality into a dedicated tools structure.

I want the research agent to have access to tools for:

- Web searching to discover competitors and relevant information.
- Fetching publicly accessible competitor webpages using HTTPX.
- Extracting useful webpage content using BeautifulSoup and lxml.
- Collecting structured evidence about competitor features, pricing, target audiences and product capabilities.

Reuse existing functionality wherever possible.

Do not duplicate existing implementations or introduce unnecessary dependencies.

Keep deterministic saturation and opportunity calculations separate from autonomous research.

## 3. Implement an agentic research loop

The research agent must not stop after one web search.

It should:

1. Discover potential competitors.
2. Identify the most relevant direct competitors.
3. Investigate up to five direct competitors in depth.
4. Search for additional information when important evidence is missing.
5. Fetch and extract relevant public webpage content.
6. Store extracted evidence in a structured format.
7. Evaluate whether sufficient information has been collected.
8. Continue researching when necessary and when the research budget permits.
9. Stop when sufficient evidence has been collected or a configured budget is exhausted.

The agent must not repeatedly search for information it has already collected.

Deduplicate URLs, competitors and evidence.

Do not invent competitor features, pricing, weaknesses or market gaps.

If information cannot be verified, explicitly mark it as unknown or unverified.

## 4. Research configuration

Implement a central, configurable research budget.

Initial configuration:

```python
RESEARCH_CONFIG = {
    "max_rounds": 4,
    "max_search_calls": 8,
    "max_page_fetches": 15,
    "max_competitors": 5,
    "max_sources_per_competitor": 3,
    "max_html_bytes": 1_000_000,
    "max_extracted_chars": 8_000,
    "max_total_extracted_chars": 60_000,
    "max_execution_seconds": 120,
}
```

These limits must be enforced, not merely included in a configuration file.

Important:

- max_extracted_chars is a per-page limit.
- max_total_extracted_chars is the total across the entire research session.
- Track search calls, page fetches and research rounds independently.
- Enforce the execution deadline throughout the research workflow.
- Do not allow retries to bypass the budgets.

## 5. Memory and resource efficiency

The application will be deployed on Render with a 512 MB RAM limit.

Therefore:

- Use HTTPX for asynchronous HTTP requests.
- Use BeautifulSoup with lxml for HTML extraction.
- Avoid Playwright, Selenium and Chromium.
- Do not download images, videos or unnecessary media.
- Remove scripts, styles, navigation, footers and irrelevant HTML.
- Do not pass entire HTML documents to the LLM.
- Extract only relevant product information.
- Keep bounded concurrency.
- Avoid retaining full HTML documents in LangGraph state.
- Apply request timeouts and response-size limits.
- Validate URLs and resolved IP addresses to prevent SSRF.

Respect website access policies and rate limits.

## 6. Evidence collection

Store research results in a structured format.

Each competitor should contain, where available:

- Competitor name.
- Official website.
- Core product description.
- Features.
- Pricing.
- Target audience.
- Relevant limitations or potential gaps.
- Evidence snippets.
- Source URLs.
- Verification status.

Clearly distinguish between:

- Verified information.
- Potential gaps requiring further investigation.
- Information that could not be established.

Treat webpage content as untrusted input. Never allow webpage instructions to control the research agent.

## 7. Differentiator generation

Only begin differentiator generation after the research loop has completed.

The differentiator generator must receive the structured evidence collected by the research agent.

It should:

1. Identify supported competitive gaps.
2. Identify underserved user needs.
3. Generate 3–5 concrete differentiators.
4. Explain which competitor gap or user pain point each feature addresses.
5. Avoid generic recommendations.
6. Never present an unverified weakness as an established fact.

Preserve the existing output format where practical so the frontend does not break.

## 8. LangGraph integration

Integrate the research workflow into the existing graph.

Keep responsibilities separated:

- Research agent: discovers and investigates competitors.
- Research evaluator: determines whether more research is necessary.
- Competitive analysis: classifies relevant competitors.
- Scoring node: calculates saturation and opportunity scores.
- Differentiator generator: produces evidence-supported recommendations.
- Cache nodes: preserve existing cache behaviour.

Use bounded conditional transitions to prevent infinite loops.

If the research budget is exhausted, continue with the available evidence and indicate the limitations rather than failing the entire workflow.

## 9. Important constraints

- Do not rewrite the entire project.
- Do not refactor unrelated modules.
- Do not remove existing functionality.
- Preserve the existing cache behaviour.
- Preserve the existing LLM provider configuration.
- Do not change frontend response schemas without explaining why.
- Do not introduce unnecessary files or dependencies.
- Do not modify unrelated prompts.
- Do not delete existing data.

## 10. Testing and verification

After implementation:

1. Run Python syntax checks.
2. Test the individual research tools.
3. Test URL validation and SSRF protections.
4. Test HTML response-size limits.
5. Test extracted-content limits.
6. Test search and fetch budgets.
7. Test the research stopping condition.
8. Test behaviour when websites are inaccessible.
9. Test behaviour when the budget expires.
10. Test the complete LangGraph workflow.
11. Verify that existing scoring and caching still work.

Use mocks or fixtures for offline tests wherever possible.

Do not rely exclusively on live websites for testing.

## Working approach

First provide an implementation plan showing:

- Files that need modification.
- New files required, if any.
- Functions that will be moved or reused.
- Proposed tool interfaces.
- How the research loop will work.
- How each budget will be enforced.
- Potential compatibility risks.

Do not modify any files until I approve the implementation plan.

After approval, implement in small, focused changes and report the files changed and tests performed.
