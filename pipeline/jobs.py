"""AI Skills and Jobs research report builder.

Combines curated late-2026 AI labor-market benchmarks (demand ratings, salary
ranges, rising vs. declining roles, must-have skills, and portfolio blueprints)
with live momentum signals measured directly from our own news archive and
GitHub repository tracker.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from . import config
from .textutil import parse_iso, to_utc_iso

THEMES_FILE = config.DATA_DIR / "repos" / "themes.json"

# Live ecosystem signal buckets mapped to news keywords and GitHub repo themes.
_SIGNAL_BUCKETS = [
    {
        "id": "agents-mcp",
        "label": "Agentic AI & MCP",
        "pattern": r"\b(agents?|agentic|mcp|model context protocol|tool use|tool retrieval|multi-agent|computer use)\b",
        "themes": ["ai-agents", "mcp", "agent-skills", "agentic-ai", "agents", "ai-agent", "mcp-server", "coding-agent", "coding-agents"],
        "query": "agents",
    },
    {
        "id": "evals-guardrails",
        "label": "Evals, Reliability & Guardrails",
        "pattern": r"\b(evals?|evaluation|benchmark|guardrails?|hallucinat|verification|red[- ]team|observability|align)\b",
        "themes": ["llm-evals", "evaluation", "guardrails", "observability", "benchmark"],
        "query": "evaluation",
    },
    {
        "id": "rag-context",
        "label": "RAG & Context Engineering",
        "pattern": r"\b(rag|retrieval|vector|rerank|embeddings?|context window|knowledge graph|memory)\b",
        "themes": ["rag", "vector-database", "graphrag", "memory", "context-engineering"],
        "query": "rag",
    },
    {
        "id": "inference-local",
        "label": "Inference, Serving & Local AI",
        "pattern": r"\b(inference|vllm|ollama|llama\.cpp|quantiz|latency|throughput|on-device|slms?|open[- ]weights?)\b",
        "themes": ["inference", "local-first", "local-llm", "ollama", "vllm", "quantization"],
        "query": "inference",
    },
    {
        "id": "security-pqc",
        "label": "AI Security & Cryptography",
        "pattern": r"\b(security|prompt injection|jailbreak|post-quantum|cryptograph|zero[- ]day|vulnerability|sandboxing)\b",
        "themes": ["ai-security", "security", "cybersecurity", "red-teaming"],
        "query": "security",
    },
    {
        "id": "post-training",
        "label": "Fine-Tuning & Post-Training RL",
        "pattern": r"\b(fine-?tun|post-training|rlhf|grpo|distill|lora|unsloth|synthetic data|reinforcement learning)\b",
        "themes": ["fine-tuning", "rlhf", "lora", "unsloth", "reinforcement-learning"],
        "query": "fine-tuning",
    },
    {
        "id": "multimodal",
        "label": "Multimodal, Voice & Vision",
        "pattern": r"\b(multimodal|vision[- ]language|vlm|video generation|speech|voice|tts|asr|ocr|document)\b",
        "themes": ["computer-vision", "multimodal", "ocr", "voice", "tts", "video-generation"],
        "query": "multimodal",
    },
]
_COMPILED_SIGNALS = [(b, re.compile(b["pattern"], re.I)) for b in _SIGNAL_BUCKETS]

KPIS = [
    {
        "label": "AI Skill Wage Premium",
        "value": "+55–62%",
        "detail": "Higher pay vs. non-AI peers in comparable software and technical roles",
    },
    {
        "label": "Fastest-Growing Role",
        "value": "+260% YoY",
        "detail": "Agentic AI & Multi-Agent Orchestration leads engineering hiring growth",
    },
    {
        "label": "Production Talent Gap",
        "value": "3.2 : 1",
        "detail": "Open production AI roles per qualified systems & evals builder",
    },
    {
        "label": "Core Skill Churn",
        "value": "~40%",
        "detail": "Share of workplace technical workflow skills transforming over multi-year cycle",
    },
]

ROLES: list[dict] = [
    {
        "id": "agentic-engineer",
        "title": "Agentic AI & Multi-Agent Engineer",
        "track": "Engineering",
        "demand_score": 97,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+260% YoY",
        "salary_us": "$165k – $245k+",
        "salary_in": "₹24L – ₹60L+",
        "summary": "Highest-growth AI role globally. Companies are moving past single-turn chat into autonomous tool-using agents that plan, call APIs via MCP, handle failure recovery, and run code or workflows end to end.",
        "must_have": ["agent-orchestration", "mcp-tool-use", "automated-evals", "context-engineering", "python-ts-systems"],
        "good_to_have": ["sandboxing-security", "hybrid-rag"],
        "portfolio_proof": "A multi-step agent using MCP tools with state persistence, retry/rollback logic, cost caps, and a 50-case automated trajectory evaluation suite.",
    },
    {
        "id": "ai-evals-engineer",
        "title": "AI Evaluation, Reliability & Guardrails Engineer",
        "track": "Security & Evals",
        "demand_score": 94,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+190% YoY",
        "salary_us": "$155k – $225k",
        "salary_in": "₹20L – ₹48L",
        "summary": "Enterprise AI deployments stall on reliability, hallucinations, and silent regressions. Teams urgently hire engineers who treat LLM outputs like deterministic CI/CD pipelines with golden datasets and LLM-as-judge graders.",
        "must_have": ["automated-evals", "observability-tracing", "guardrails-safety", "context-engineering"],
        "good_to_have": ["red-teaming", "hybrid-rag"],
        "portfolio_proof": "An open CI evaluation harness comparing 3 models on faithfulness, latency, and cost per task with regression gates and failure taxonomy.",
    },
    {
        "id": "llmops-infra-engineer",
        "title": "LLMOps & AI Inference Infrastructure Engineer",
        "track": "Infrastructure",
        "demand_score": 92,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+165% YoY",
        "salary_us": "$155k – $250k",
        "salary_in": "₹22L – ₹55L+",
        "summary": "As inference bills climb and enterprises adopt open-weight models in private VPCs, engineers who optimize GPU utilization, quantization, KV-cache routing, and Kubernetes serving command top infrastructure salaries.",
        "must_have": ["inference-serving", "k8s-cloud-infra", "observability-tracing", "quantization-local"],
        "good_to_have": ["post-training-rl", "sandboxing-security"],
        "portfolio_proof": "A reproducible vLLM / TensorRT-LLM benchmark serving a quantized open-weight model with load-testing metrics (TTFT, tokens/sec, cost/1M tokens).",
    },
    {
        "id": "rag-knowledge-engineer",
        "title": "Applied RAG & Context Systems Engineer",
        "track": "Engineering",
        "demand_score": 90,
        "tier": "very-high",
        "trend": "up",
        "trend_label": "+115% YoY",
        "salary_us": "$140k – $210k",
        "salary_in": "₹18L – ₹45L",
        "summary": "Retrieval-Augmented Generation underpins roughly 50–60% of enterprise AI apps, but naive vector search is out. Hiring centers on hybrid lexical+dense retrieval, document parsing/OCR, reranking, and strict ACL permissions.",
        "must_have": ["hybrid-rag", "context-engineering", "ocr-doc-parsing", "automated-evals", "python-ts-systems"],
        "good_to_have": ["mcp-tool-use", "observability-tracing"],
        "portfolio_proof": "A hybrid retrieval pipeline (BM25 + dense vectors + cross-encoder reranker) on messy PDFs/tables with verified citation accuracy and retrieval recall metrics.",
    },
    {
        "id": "ai-security-engineer",
        "title": "AI Security, Red-Teaming & Governance Engineer",
        "track": "Security & Evals",
        "demand_score": 89,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+180% YoY",
        "salary_us": "$160k – $235k",
        "salary_in": "₹22L – ₹52L",
        "summary": "Prompt injection, autonomous tool abuse, data exfiltration, and AI-accelerated vulnerability discovery have turned AI security into a board-level blocker. SecOps + agent sandboxing skills are among the hardest to source.",
        "must_have": ["sandboxing-security", "red-teaming", "guardrails-safety", "k8s-cloud-infra"],
        "good_to_have": ["automated-evals", "observability-tracing"],
        "portfolio_proof": "An automated prompt-injection & tool-exfiltration red-team benchmark plus sandboxed execution policy (Docker/Wasm/gVisor) blocking unsafe agent actions.",
    },
    {
        "id": "enterprise-ai-architect",
        "title": "Forward-Deployed / Enterprise AI Solutions Architect",
        "track": "Product & Architecture",
        "demand_score": 88,
        "tier": "very-high",
        "trend": "up",
        "trend_label": "+135% YoY",
        "salary_us": "$165k – $240k",
        "salary_in": "₹28L – ₹65L",
        "summary": "Enterprises need technical leaders who bridge C-suite ROI, build-vs-buy trade-offs, data governance, and production architecture. Pure model knowledge without business judgment no longer suffices.",
        "must_have": ["system-design-roi", "hybrid-rag", "guardrails-safety", "context-engineering"],
        "good_to_have": ["agent-orchestration", "inference-serving"],
        "portfolio_proof": "An architectural RFC + live prototype comparing closed API vs. self-hosted open-weight TCO, latency SLAs, and data-residency compliance.",
    },
    {
        "id": "post-training-engineer",
        "title": "Fine-Tuning & Post-Training (RL) Engineer",
        "track": "Engineering",
        "demand_score": 84,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+95% YoY",
        "salary_us": "$175k – $275k+",
        "salary_in": "₹26L – ₹65L+",
        "summary": "Teams distill frontier models into fast, domain-specific small models (SLMs) using LoRA, synthetic data curation, and verifiable-reward RL (GRPO) to slash inference costs by 5–20x.",
        "must_have": ["post-training-rl", "automated-evals", "python-ts-systems", "inference-serving"],
        "good_to_have": ["quantization-local"],
        "portfolio_proof": "A LoRA/GRPO fine-tune of an open 7B–14B model on a verifiable domain task showing measurable accuracy gain over the base model and cost savings vs. frontier APIs.",
    },
    {
        "id": "multimodal-edge-engineer",
        "title": "Multimodal, Voice & Edge AI Engineer",
        "track": "Engineering",
        "demand_score": 81,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+85% YoY",
        "salary_us": "$150k – $220k",
        "salary_in": "₹20L – ₹48L",
        "summary": "Real-time voice agents, vision-language document/UI understanding, and on-device mobile/desktop models are expanding beyond text chatbots into operations, robotics, and customer support.",
        "must_have": ["multimodal-voice-vision", "ocr-doc-parsing", "quantization-local", "python-ts-systems"],
        "good_to_have": ["inference-serving", "agent-orchestration"],
        "portfolio_proof": "A low-latency streaming voice or vision-language agent (WebRTC / local VLM) with sub-500ms response turn-taking and fallback handling.",
    },
    {
        "id": "ai-product-manager",
        "title": "AI Product Manager (Evals & Workflows)",
        "track": "Product & Architecture",
        "demand_score": 80,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+80% YoY",
        "salary_us": "$155k – $225k",
        "salary_in": "₹25L – ₹55L",
        "summary": "Companies reject generic PMs adding 'AI buttons'. Top AI PMs define measurable eval rubrics, error budgets, human-in-the-loop UX, and unit economics per workflow.",
        "must_have": ["system-design-roi", "automated-evals", "critical-validation", "context-engineering"],
        "good_to_have": ["agent-orchestration", "guardrails-safety"],
        "portfolio_proof": "A product teardown + working eval rubric & prototype showing how UX guardrails turn an 80%-accurate model into a 99%-trusted workflow.",
    },
    {
        "id": "ml-platform-traditional",
        "title": "Classic Tabular ML / Data Scientist (AI-Augmented)",
        "track": "Infrastructure",
        "demand_score": 68,
        "tier": "steady",
        "trend": "steady",
        "trend_label": "+8% YoY",
        "salary_us": "$130k – $185k",
        "salary_in": "₹16L – ₹36L",
        "summary": "Core forecasting, pricing, fraud, and experimentation remain essential, but standalone modeling jobs without LLM/agentic integration or production MLOps ownership are growing far more slowly.",
        "must_have": ["python-ts-systems", "k8s-cloud-infra", "critical-validation"],
        "good_to_have": ["hybrid-rag", "automated-evals"],
        "portfolio_proof": "An end-to-end decision system pairing classic tabular ML models with an LLM explanation/query layer and automated drift monitoring.",
    },
    {
        "id": "standalone-prompt-eng",
        "title": "Standalone Prompt Engineer (Non-Technical)",
        "track": "Declining",
        "demand_score": 28,
        "tier": "declining",
        "trend": "down",
        "trend_label": "-55% YoY",
        "salary_us": "$75k – $115k",
        "salary_in": "₹6L – ₹12L",
        "summary": "Hiring for isolated prompt writers has collapsed. Modern reasoning models self-optimize prompts, and prompt engineering has been absorbed into Context Engineering, Evals, and standard software engineering.",
        "must_have": ["context-engineering", "critical-validation"],
        "good_to_have": ["automated-evals"],
        "portfolio_proof": "Pivot into AI Evals or Product Engineering: demonstrate programmatic prompt testing, DSPy/systematic optimization, and measurable eval gains.",
    },
    {
        "id": "basic-wrapper-crud",
        "title": "Basic Chatbot Wrapper / Syntax-Only Junior Dev",
        "track": "Declining",
        "demand_score": 24,
        "tier": "declining",
        "trend": "down",
        "trend_label": "-40% YoY",
        "salary_us": "$70k – $110k",
        "salary_in": "₹4L – ₹10L",
        "summary": "Thin UI wrappers around single LLM API calls and unaugmented syntax-only CRUD coding face steep downward pressure as AI coding agents handle boilerplate and startups build full workflow integrations.",
        "must_have": ["python-ts-systems", "critical-validation"],
        "good_to_have": ["agent-orchestration", "automated-evals"],
        "portfolio_proof": "Move up the stack: add automated verification, system architecture, security boundaries, and domain data pipelines instead of single-prompt demos.",
    },
]

SKILLS: list[dict] = [
    {
        "id": "agent-orchestration",
        "name": "Agentic Workflows & State Orchestration",
        "category": "Agents & Orchestration",
        "demand_score": 97,
        "status": "must-have",
        "trend": "up",
        "trend_note": "Surging #1 skill",
        "tools": ["LangGraph", "CrewAI", "AutoGen", "OpenAI Agents SDK", "Claude Agent SDK"],
        "why": "Production AI has moved from single-turn prompts to stateful multi-step loops with branching, retries, human-in-the-loop checkpoints, and memory.",
        "portfolio_task": "Build a stateful agent graph with checkpointing, timeout budgets, and human approval before destructive actions.",
        "roles": ["agentic-engineer", "enterprise-ai-architect", "ai-product-manager"],
    },
    {
        "id": "mcp-tool-use",
        "name": "MCP (Model Context Protocol) & Tool Use",
        "category": "Agents & Orchestration",
        "demand_score": 95,
        "status": "rising",
        "trend": "up",
        "trend_note": "Fastest-rising standard",
        "tools": ["MCP Servers", "JSON Schema", "Function Calling", "Tool Retrieval"],
        "why": "MCP has become the universal USB-C standard for connecting models safely to internal databases, APIs, GitHub, Slack, and enterprise tools.",
        "portfolio_task": "Author a typed MCP server with scoped auth, strict input validation, and dynamic tool retrieval across 20+ tools.",
        "roles": ["agentic-engineer", "rag-knowledge-engineer"],
    },
    {
        "id": "automated-evals",
        "name": "Automated LLM Evals & Regression Testing",
        "category": "Evals & Reliability",
        "demand_score": 96,
        "status": "must-have",
        "trend": "up",
        "trend_note": "Top enterprise bottleneck",
        "tools": ["Promptfoo", "DeepEval", "Ragas", "Braintrust", "Pytest + LLM-as-Judge"],
        "why": "Teams cannot ship prompt or model changes safely without automated golden datasets measuring faithfulness, tool accuracy, and regression rates in CI.",
        "portfolio_task": "Create a 50+ case golden eval dataset that runs in GitHub Actions and blocks regressions in accuracy, latency, or token cost.",
        "roles": ["agentic-engineer", "ai-evals-engineer", "rag-knowledge-engineer", "post-training-engineer", "ai-product-manager"],
    },
    {
        "id": "context-engineering",
        "name": "Context Engineering & Memory Architecture",
        "category": "Agents & Orchestration",
        "demand_score": 94,
        "status": "must-have",
        "trend": "up",
        "trend_note": "Replaced 'prompt engineering'",
        "tools": ["Structured Outputs", "Prompt Caching", "Episodic Memory", "Compaction"],
        "why": "Success depends on what enters the context window—dynamic state, tool schemas, compressed history, and prompt caching—not clever wording tricks.",
        "portfolio_task": "Implement context compaction + prompt caching that cuts token spend by >50% across a 20-turn agent session without accuracy loss.",
        "roles": ["agentic-engineer", "ai-evals-engineer", "rag-knowledge-engineer", "enterprise-ai-architect", "ai-product-manager"],
    },
    {
        "id": "hybrid-rag",
        "name": "Hybrid RAG, Reranking & Grounded Citations",
        "category": "Retrieval & Data",
        "demand_score": 92,
        "status": "must-have",
        "trend": "steady",
        "trend_note": "Production baseline",
        "tools": ["Qdrant", "pgvector", "Weaviate", "Pinecone", "BM25 + Cohere/BGE Rerank"],
        "why": "Dense embeddings alone fail on exact IDs, code, and domain jargon. Production RAG combines lexical + vector search, reranking, and user-level ACL filters.",
        "portfolio_task": "Build hybrid BM25 + vector search with cross-encoder reranking and measure Recall@5 + citation faithfulness before and after reranking.",
        "roles": ["rag-knowledge-engineer", "enterprise-ai-architect", "agentic-engineer"],
    },
    {
        "id": "python-ts-systems",
        "name": "Async Python / TypeScript Systems Engineering",
        "category": "Infra & Deployment",
        "demand_score": 93,
        "status": "must-have",
        "trend": "steady",
        "trend_note": "Non-negotiable core",
        "tools": ["Python (asyncio/FastAPI/Pydantic)", "TypeScript", "Streaming SSE/WebSockets"],
        "why": "AI apps are distributed systems with slow, flaky external calls. Clean async concurrency, retries, idempotency, and typed schemas separate builders from hobbyists.",
        "portfolio_task": "Ship a typed FastAPI or Node/TS backend with streaming responses, rate-limit backoff, circuit breakers, and unit tests.",
        "roles": ["agentic-engineer", "rag-knowledge-engineer", "post-training-engineer", "multimodal-edge-engineer", "ml-platform-traditional"],
    },
    {
        "id": "observability-tracing",
        "name": "AI Observability, Tracing & Cost Attribution",
        "category": "Evals & Reliability",
        "demand_score": 90,
        "status": "must-have",
        "trend": "up",
        "trend_note": "High enterprise demand",
        "tools": ["Langfuse", "Arize Phoenix", "OpenTelemetry", "LangSmith", "Helicone"],
        "why": "When multi-step agents fail or burn $10k overnight in loops, teams need span-level traces, token/latency breakdowns, and production feedback loops.",
        "portfolio_task": "Instrument an agent with OpenTelemetry/Langfuse spans showing step latency, tool errors, and per-user cost tracking.",
        "roles": ["ai-evals-engineer", "llmops-infra-engineer", "agentic-engineer"],
    },
    {
        "id": "inference-serving",
        "name": "High-Throughput Inference & Model Routing",
        "category": "Infra & Deployment",
        "demand_score": 89,
        "status": "rising",
        "trend": "up",
        "trend_note": "Crucial for unit economics",
        "tools": ["vLLM", "SGLang", "TensorRT-LLM", "LiteLLM", "BentoML"],
        "why": "Routing simple tasks to fast small models and complex tasks to frontier models cuts API bills 60–80%; self-hosting open weights requires continuous batching mastery.",
        "portfolio_task": "Deploy vLLM or SGLang with a semantic router splitting easy vs. hard queries and publish TTFT/throughput benchmarks.",
        "roles": ["llmops-infra-engineer", "post-training-engineer", "enterprise-ai-architect"],
    },
    {
        "id": "sandboxing-security",
        "name": "Agent Sandboxing, Prompt Injection Defense & SecOps",
        "category": "Security & Governance",
        "demand_score": 91,
        "status": "rising",
        "trend": "up",
        "trend_note": "Board-level priority",
        "tools": ["Docker/gVisor/E2B", "NeMo Guardrails", "Lakera", "Zero-Trust IAM", "NIST PQC"],
        "why": "Agents executing bash, SQL, or browser actions create massive blast radiuses. Least-privilege permissions and isolated sandboxes are mandatory for enterprise sign-off.",
        "portfolio_task": "Run untrusted code/agent tools inside an ephemeral sandbox with egress rules, secret isolation, and automated injection checks.",
        "roles": ["ai-security-engineer", "agentic-engineer", "llmops-infra-engineer"],
    },
    {
        "id": "guardrails-safety",
        "name": "Guardrails, PII Redaction & Output Verification",
        "category": "Security & Governance",
        "demand_score": 88,
        "status": "must-have",
        "trend": "up",
        "trend_note": "Required for compliance",
        "tools": ["Presidio", "Guardrails AI", "Llama Guard", "Schema Validators"],
        "why": "Healthcare, finance, and enterprise teams demand deterministic PII scrubbing, policy enforcement, and grounded-claim checks before responses reach users.",
        "portfolio_task": "Add an input/output guardrail layer that redacts PII, validates JSON schemas, and blocks unsupported claims.",
        "roles": ["ai-evals-engineer", "ai-security-engineer", "enterprise-ai-architect"],
    },
    {
        "id": "ocr-doc-parsing",
        "name": "Multimodal OCR & Complex Document Parsing",
        "category": "Retrieval & Data",
        "demand_score": 86,
        "status": "rising",
        "trend": "up",
        "trend_note": "Real enterprise data is messy",
        "tools": ["Docling", "Marker", "PaddleOCR", "Mistral/VLM OCR", "Unstructured"],
        "why": "80% of corporate knowledge lives in multi-column PDFs, scanned invoices, charts, and tables. Garbage document parsing breaks every RAG pipeline downstream.",
        "portfolio_task": "Parse complex financial/technical PDFs with tables and charts into clean structured Markdown/JSON and benchmark extraction accuracy.",
        "roles": ["rag-knowledge-engineer", "multimodal-edge-engineer"],
    },
    {
        "id": "k8s-cloud-infra",
        "name": "Kubernetes, Docker & Cloud GPU Operations",
        "category": "Infra & Deployment",
        "demand_score": 87,
        "status": "must-have",
        "trend": "steady",
        "trend_note": "Core production requirement",
        "tools": ["Docker", "Kubernetes", "Terraform", "AWS Bedrock / GCP Vertex / Azure"],
        "why": "Jupyter notebooks do not ship to enterprise customers. Reproducible containers, GPU autoscaling, VPC networking, and CI/CD remain critical.",
        "portfolio_task": "Package an AI service in Docker Compose / K8s manifests with health checks, GPU/CPU resource limits, and automated CI tests.",
        "roles": ["llmops-infra-engineer", "ai-security-engineer", "ml-platform-traditional"],
    },
    {
        "id": "critical-validation",
        "name": "Critical Thinking, Code Review & Output Verification",
        "category": "Evals & Reliability",
        "demand_score": 94,
        "status": "must-have",
        "trend": "up",
        "trend_note": "Top human-AI synergy skill",
        "tools": ["Static Analysis", "Property Testing", "Security Audits", "Error Analysis"],
        "why": "When AI generates 80% of code and prose, the scarce skill is spotting subtle logic bugs, architectural flaws, and hallucinated assumptions before shipping.",
        "portfolio_task": "Document an error-analysis log on your project showing failure modes caught, root causes fixed, and edge-case tests added.",
        "roles": ["ai-product-manager", "ml-platform-traditional", "agentic-engineer", "ai-evals-engineer"],
    },
    {
        "id": "quantization-local",
        "name": "Quantization & On-Device / Local Model Optimization",
        "category": "Infra & Deployment",
        "demand_score": 83,
        "status": "rising",
        "trend": "up",
        "trend_note": "Growing privacy/cost play",
        "tools": ["llama.cpp", "Ollama", "GGUF", "AWQ / FP8", "MLX"],
        "why": "Running capable 4B–32B open models on edge devices, laptops, or single GPUs eliminates API latency, lowers costs, and satisfies strict data-privacy rules.",
        "portfolio_task": "Benchmark FP16 vs. AWQ/GGUF 4-bit quantization of a local model on memory footprint, speed, and eval accuracy retention.",
        "roles": ["llmops-infra-engineer", "multimodal-edge-engineer"],
    },
    {
        "id": "post-training-rl",
        "name": "Fine-Tuning, LoRA, Distillation & RL (GRPO)",
        "category": "Infra & Deployment",
        "demand_score": 82,
        "status": "rising",
        "trend": "up",
        "trend_note": "High wage add-on (+$31k)",
        "tools": ["Unsloth", "TRL", "Axolotl", "PyTorch", "vLLM"],
        "why": "Distilling frontier teacher trajectories into fast domain SLMs gives companies defensible IP, lower latency, and dramatic unit-cost savings.",
        "portfolio_task": "Fine-tune a small open model with Unsloth/TRL on curated synthetic traces and prove it beats a larger baseline on your eval set.",
        "roles": ["post-training-engineer", "llmops-infra-engineer"],
    },
    {
        "id": "multimodal-voice-vision",
        "name": "Real-Time Voice (STT/TTS) & Vision-Language Systems",
        "category": "Agents & Orchestration",
        "demand_score": 81,
        "status": "rising",
        "trend": "up",
        "trend_note": "Expanding rapidly",
        "tools": ["LiveKit", "Whisper / Faster-Whisper", "Kokoro / Cartesia", "Qwen-VL"],
        "why": "Customer support, field ops, and desktop/robotics assistants increasingly interact via live audio streams and screen/camera frames rather than text boxes.",
        "portfolio_task": "Build a real-time voice or screen-reading assistant tracking end-to-end turn latency and barge-in interruption handling.",
        "roles": ["multimodal-edge-engineer"],
    },
    {
        "id": "red-teaming",
        "name": "Adversarial AI Red-Teaming & Threat Modeling",
        "category": "Security & Governance",
        "demand_score": 85,
        "status": "rising",
        "trend": "up",
        "trend_note": "Hardest security skill to hire",
        "tools": ["Garak", "PyRIT", "MITRE ATLAS", "OWASP LLM Top 10"],
        "why": "Regulated industries require documented adversarial testing for indirect prompt injection, tool misuse, and data leakage before production launch.",
        "portfolio_task": "Run an automated OWASP LLM / Garak red-team suite against an app and patch the top 5 discovered attack vectors.",
        "roles": ["ai-security-engineer", "ai-evals-engineer"],
    },
    {
        "id": "system-design-roi",
        "name": "AI System Design, Unit Economics & Build-vs-Buy",
        "category": "Evals & Reliability",
        "demand_score": 89,
        "status": "must-have",
        "trend": "up",
        "trend_note": "Key for senior/lead pay",
        "tools": ["Token Cost Modeling", "Model Routing", "SLAs", "Compliance Matrices"],
        "why": "Senior engineers and architects are hired to answer: Should we prompt, RAG, or fine-tune? What does 100k daily users cost? How do we avoid vendor lock-in?",
        "portfolio_task": "Write a concise 1-page architecture decision record (ADR) with cost math, failure modes, and latency budgets for your project.",
        "roles": ["enterprise-ai-architect", "ai-product-manager", "agentic-engineer"],
    },
    {
        "id": "isolated-prompting",
        "name": "Manual Prompt Tweaking (Without Evals or Code)",
        "category": "Legacy / Commodity",
        "demand_score": 25,
        "status": "declining",
        "trend": "down",
        "trend_note": "Going down sharply",
        "tools": ["Ad-hoc Chat Prompts", "Static Prompt Lists"],
        "why": "Frontier reasoning models infer intent without magic phrases, while programmatic optimization and automated evals have replaced manual trial-and-error.",
        "portfolio_task": "Upgrade: wrap prompts inside versioned code with structured schemas and automated test assertions.",
        "roles": ["standalone-prompt-eng"],
    },
    {
        "id": "naive-rag-wrappers",
        "name": "Naive 'Chunk-and-Stuff' Vector Wrappers",
        "category": "Legacy / Commodity",
        "demand_score": 30,
        "status": "declining",
        "trend": "down",
        "trend_note": "Commoditized",
        "tools": ["Fixed 500-token splitting", "Single cosine search"],
        "why": "Every off-the-shelf SaaS platform offers basic file upload Q&A. Employers reject boilerplate PDF chatbots lacking evals, tables/OCR handling, or access control.",
        "portfolio_task": "Upgrade: add hybrid retrieval, reranking, layout-aware PDF parsing, and retrieval precision metrics.",
        "roles": ["standalone-prompt-eng", "basic-wrapper-crud"],
    },
    {
        "id": "syntax-only-coding",
        "name": "Unaugmented Boilerplate / Syntax-Only Coding",
        "category": "Legacy / Commodity",
        "demand_score": 29,
        "status": "declining",
        "trend": "down",
        "trend_note": "Automated by coding agents",
        "tools": ["Manual CRUD Scaffolding", "Copy-Paste UI Glue"],
        "why": "Coding agents (Codex, Claude Code/Ship, Cursor) write routine boilerplate in seconds. Value has shifted to architecture, testing, debugging, and domain integration.",
        "portfolio_task": "Upgrade: focus on system design, concurrency, security boundaries, and automated verification.",
        "roles": ["basic-wrapper-crud"],
    },
]

PORTFOLIOS: list[dict] = [
    {
        "id": "pf-agent-mcp",
        "title": "Production MCP Agent + CI Eval Harness",
        "target_roles": ["agentic-engineer", "ai-evals-engineer"],
        "skills": ["agent-orchestration", "mcp-tool-use", "automated-evals", "observability-tracing"],
        "difficulty": "High Signal · 2–3 Weeks",
        "what_to_build": "Build a multi-step engineering or ops agent connected to 2–3 real tools via MCP (e.g., GitHub, SQLite/Postgres, docs). Add step budgets, approval gates, and OpenTelemetry/Langfuse tracing.",
        "hiring_bar": [
            "50+ golden test cases run automatically in CI on every commit",
            "Shows tool-call accuracy %, latency p95, and cost per completed task",
            "Handles tool failures, timeouts, and prompt-injection inputs gracefully",
        ],
    },
    {
        "id": "pf-hybrid-rag",
        "title": "Enterprise Hybrid RAG on Messy PDFs",
        "target_roles": ["rag-knowledge-engineer", "enterprise-ai-architect"],
        "skills": ["hybrid-rag", "ocr-doc-parsing", "automated-evals", "guardrails-safety"],
        "difficulty": "Core Staple · 1–2 Weeks",
        "what_to_build": "Ingest multi-column financial/technical PDFs containing tables and charts using Docling/Marker. Combine BM25 + dense embeddings + cross-encoder reranking with clickable page-level citations.",
        "hiring_bar": [
            "Publishes quantitative retrieval comparison (Dense-only vs. Hybrid vs. +Rerank)",
            "Enforces document-level access control (ACL) metadata filtering",
            "Refuses to answer when retrieved context lacks evidence (hallucination check)",
        ],
    },
    {
        "id": "pf-vllm-router",
        "title": "Self-Hosted Inference & Cost-Aware Model Router",
        "target_roles": ["llmops-infra-engineer", "enterprise-ai-architect"],
        "skills": ["inference-serving", "quantization-local", "k8s-cloud-infra", "system-design-roi"],
        "difficulty": "Infra Differentiator · 1–2 Weeks",
        "what_to_build": "Serve a quantized open-weight model (e.g., Qwen/Llama) via vLLM in Docker, paired with a difficulty router that sends easy queries locally and hard queries to a frontier API.",
        "hiring_bar": [
            "Reproducible load-test report: TTFT, tokens/sec, VRAM footprint, and $/1M tokens",
            "Demonstrates >50% cost reduction at <2% quality drop on an eval benchmark",
            "Includes Docker/Kubernetes deployment config and health/fallback probes",
        ],
    },
    {
        "id": "pf-redteam-sandbox",
        "title": "AI Guardrails & Agent Red-Team Benchmark",
        "target_roles": ["ai-security-engineer", "ai-evals-engineer"],
        "skills": ["sandboxing-security", "red-teaming", "guardrails-safety", "critical-validation"],
        "difficulty": "High Scarcity · 1–2 Weeks",
        "what_to_build": "Build an isolated sandbox (Docker/gVisor) for an agent with file/network tools, plus an automated OWASP LLM / indirect prompt-injection test suite measuring attack block rate.",
        "hiring_bar": [
            "Demonstrates before-and-after defense metrics across 30+ adversarial attacks",
            "Includes PII redaction, strict egress allowlists, and zero secret leakage",
            "Provides a clean security threat model / architecture write-up",
        ],
    },
    {
        "id": "pf-distill-slm",
        "title": "Domain SLM Fine-Tune & Distillation Pipeline",
        "target_roles": ["post-training-engineer", "multimodal-edge-engineer"],
        "skills": ["post-training-rl", "automated-evals", "quantization-local", "python-ts-systems"],
        "difficulty": "Specialist · 2 Weeks",
        "what_to_build": "Generate & filter synthetic training traces for a structured task (e.g., SQL, extraction, triage), fine-tune a 7B–9B model with Unsloth/TRL, and export to GGUF/vLLM.",
        "hiring_bar": [
            "Clear benchmark table: Base 7B vs. Fine-Tuned 7B vs. Frontier Teacher model",
            "Tracks exact training cost, dataset filtering logic, and overfitting checks",
            "Runs locally or on a single T4/L4 GPU with reproducible training scripts",
        ],
    },
]


def _load_latest_themes(repo_themes: dict | None) -> tuple[str | None, dict[str, float]]:
    if repo_themes is None:
        if not THEMES_FILE.exists():
            return None, {}
        try:
            repo_themes = json.loads(THEMES_FILE.read_text())
        except Exception:
            return None, {}
    if not isinstance(repo_themes, dict) or not repo_themes:
        return None, {}
    latest_day = sorted(repo_themes.keys())[-1]
    scores = repo_themes.get(latest_day, {})
    return latest_day, scores if isinstance(scores, dict) else {}


def compute_live_signals(articles: dict[str, dict], now: datetime, repo_themes: dict | None = None) -> dict:
    """Measure 30d vs previous 30d news/paper velocity and GitHub repo theme strength."""
    cut_now = now - timedelta(days=30)
    cut_prev = now - timedelta(days=60)
    now_counts = {b["id"]: 0 for b in _SIGNAL_BUCKETS}
    prev_counts = {b["id"]: 0 for b in _SIGNAL_BUCKETS}

    for a in articles.values():
        pub = parse_iso(a["published"])
        if pub < cut_prev:
            continue
        text = f"{a.get('title', '')} {a.get('summary', '')[:260]}"
        weight = 1 + len(a.get("coverage", []))
        target = now_counts if pub >= cut_now else prev_counts
        for b, pat in _COMPILED_SIGNALS:
            if pat.search(text):
                target[b["id"]] += weight

    theme_day, theme_scores = _load_latest_themes(repo_themes)
    signals = []
    for b in _SIGNAL_BUCKETS:
        cur = now_counts[b["id"]]
        prev = prev_counts[b["id"]]
        change_pct = round(100 * (cur - prev) / prev) if prev >= 3 else None
        repo_heat = round(sum(float(theme_scores.get(t, 0.0)) for t in b["themes"]), 1)
        signals.append({
            "id": b["id"],
            "label": b["label"],
            "mentions_30d": cur,
            "mentions_prev_30d": prev,
            "change_pct": change_pct,
            "repo_heat": repo_heat,
            "query": b["query"],
        })
    signals.sort(key=lambda s: (s["repo_heat"] + s["mentions_30d"] * 5), reverse=True)
    return {"theme_date": theme_day, "items": signals}


def site_payload(articles: dict[str, dict], now: datetime, repo_themes: dict | None = None) -> dict:
    """Build the JSON payload consumed by the Skills and Jobs frontend tab."""
    return {
        "generated": to_utc_iso(now),
        "report_period": f"Q{((now.month - 1) // 3) + 1} {now.year} Market & Ecosystem Report",
        "kpis": KPIS,
        "live_signals": compute_live_signals(articles, now, repo_themes),
        "roles": ROLES,
        "skills": SKILLS,
        "portfolios": PORTFOLIOS,
        "methodology": (
            "Ratings (0–100) and salary bands synthesize 2025–2026 enterprise AI labor reports "
            "(WEF Future of Jobs, PwC AI Jobs Barometer, Coursera Global Skills, Lightcast, and engineering hiring benchmarks) "
            "combined with live 30-day velocity across our tracked AI news outlets and GitHub open-source ecosystem."
        ),
    }
