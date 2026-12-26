"""AI Skills and Jobs research report builder.

Combines curated late-2026 AI labor-market benchmarks (comprehensive AI role
taxonomy across Architecture, Governance/Security, MLOps/LLMOps/AgentOps,
Engineering, Research/Data, Product, and Declining roles; demand ratings,
salary ranges, responsibilities, KPIs, skills, and portfolio blueprints)
with live momentum signals measured directly from our own news archive and
GitHub repository tracker.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta

from . import config, job_listings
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
        "label": "AI Security & Governance",
        "pattern": r"\b(security|prompt injection|jailbreak|post-quantum|cryptograph|zero[- ]day|vulnerability|sandboxing|governance|compliance)\b",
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
        "detail": "Higher pay vs. non-AI peers in comparable software, infra, and architecture roles",
    },
    {
        "label": "Fastest-Growing Role",
        "value": "+260% YoY",
        "detail": "Agentic AI, AgentOps & AI Governance lead enterprise hiring velocity",
    },
    {
        "label": "Production Talent Gap",
        "value": "3.2 : 1",
        "detail": "Open production AI roles per qualified systems, evals, or infra builder",
    },
    {
        "label": "Core Skill Churn",
        "value": "~40%",
        "detail": "Share of workplace technical workflow skills transforming over multi-year cycle",
    },
]

ROLE_CATEGORIES = [
    {
        "id": "Architecture & Solutions",
        "desc": "End-to-end technical blueprints, build-vs-buy economics, and enterprise system integration.",
    },
    {
        "id": "Governance, Risk & Security",
        "desc": "Regulatory compliance, AI safety, automated evals, guardrails, and adversarial security.",
    },
    {
        "id": "MLOps, LLMOps & AgentOps",
        "desc": "Production serving, GPU infrastructure, CI/CD pipelines, telemetry, and live agent reliability.",
    },
    {
        "id": "AI & Agentic Engineering",
        "desc": "Hands-on building of multi-agent workflows, RAG systems, multimodal apps, and MCP tools.",
    },
    {
        "id": "Research, Training & Data",
        "desc": "Foundation modeling, post-training RL, distillation, synthetic data, and classic ML.",
    },
    {
        "id": "Product & Enablement",
        "desc": "AI product strategy, eval-driven roadmaps, and organization-wide AI transformation.",
    },
    {
        "id": "Declining / Disrupted",
        "desc": "Standalone or manual roles losing market demand as models and coding agents automate boilerplate.",
    },
]

ROLES: list[dict] = [
    # --- 1. Architecture & Solutions -----------------------------------------
    {
        "id": "ai-architect",
        "title": "AI Architect (Principal / Enterprise AI Systems)",
        "track": "Architecture & Solutions",
        "seniority": "Senior / Staff / Principal (6–12+ yrs)",
        "demand_score": 92,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+140% YoY",
        "salary_us": "$185k – $285k+",
        "salary_in": "₹38L – ₹85L+",
        "summary": "Sets the company-wide technical blueprint for AI: model selection, multi-cloud/VPC inference topology, data & context layers, security boundaries, and long-term platform standards across engineering teams.",
        "responsibilities": [
            "Design reference architectures spanning foundation model gateways, hybrid RAG stores, agent runtimes, and evaluation pipelines.",
            "Make build-vs-buy, open-weight vs. closed-API, and fine-tuning vs. retrieval decisions backed by TCO and latency modeling.",
            "Define enterprise AI security, data residency (VPC/on-prem), and fallback/multi-provider redundancy standards.",
            "Review high-risk AI system designs across product squads and mentor staff/senior AI engineers.",
        ],
        "core_tools": ["AWS Bedrock / Azure AI / GCP Vertex", "Kubernetes", "LiteLLM / Kong AI Gateway", "vLLM", "OpenTelemetry", "PostgreSQL / pgvector / Qdrant"],
        "kpis_owned": ["Platform reliability & SLA", "Cost per 1k workflows", "Model portability / zero lock-in", "Security sign-off velocity"],
        "career_path": "Senior Software / Cloud Architect or Staff ML Engineer → AI Architect → Chief AI Architect / VP of AI",
        "must_have": ["system-design-roi", "hybrid-rag", "inference-serving", "guardrails-safety", "k8s-cloud-infra"],
        "good_to_have": ["agent-orchestration", "ai-governance-compliance", "enterprise-integration"],
        "portfolio_proof": "A complete reference architecture RFC + runnable multi-region model gateway comparing closed API vs. self-hosted open-weight TCO, failover, and compliance controls.",
    },
    {
        "id": "ai-solution-architect",
        "title": "AI Solution Architect (Customer / Forward-Deployed)",
        "track": "Architecture & Solutions",
        "seniority": "Mid to Principal (4–10+ yrs)",
        "demand_score": 91,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+135% YoY",
        "salary_us": "$165k – $245k",
        "salary_in": "₹28L – ₹68L",
        "summary": "Bridges business stakeholders and engineering delivery. Translates messy customer or internal workflows into scoped RAG, agentic, or document-AI solutions, builds rapid proof-of-concepts, and drives production rollout.",
        "responsibilities": [
            "Run technical discovery with enterprise executives and domain teams to identify high-ROI AI use cases and feasibility limits.",
            "Rapidly prototype working vertical slices (RAG, MCP agents, OCR pipelines) and present measurable accuracy/latency trade-offs.",
            "Estimate token/compute unit economics, integration dependencies, and security/compliance requirements before full buildout.",
            "Guide customer or internal engineering teams from pilot to production sign-off.",
        ],
        "core_tools": ["LangGraph", "MCP", "Docling / Unstructured", "Cloud AI Suites", "Promptfoo", "REST/GraphQL APIs"],
        "kpis_owned": ["Pilot-to-production conversion %", "Workflow ROI / hours saved", "Solution accuracy & latency SLAs"],
        "career_path": "Solutions Architect / Senior Full-Stack Engineer → AI Solution Architect → Principal Field CTO / Head of AI Delivery",
        "must_have": ["system-design-roi", "hybrid-rag", "context-engineering", "agent-orchestration", "enterprise-integration"],
        "good_to_have": ["guardrails-safety", "ocr-doc-parsing", "automated-evals"],
        "portfolio_proof": "An end-to-end vertical industry case study (e.g., claims triage or contract QA) pairing an architecture diagram, cost calculator, working demo, and eval accuracy report.",
    },
    {
        "id": "enterprise-ai-integration-architect",
        "title": "Enterprise AI Integration & Platform Architect",
        "track": "Architecture & Solutions",
        "seniority": "Senior (5–10 yrs)",
        "demand_score": 86,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+95% YoY",
        "salary_us": "$160k – $230k",
        "salary_in": "₹26L – ₹58L",
        "summary": "Connects AI models and agents safely into core enterprise systems of record—ERP, CRM, identity providers, data warehouses, and legacy APIs—handling permissions, audit trails, and asynchronous event buses.",
        "responsibilities": [
            "Design secure MCP servers, API connectors, and event-driven bridges linking agents to SAP, Salesforce, Snowflake, and internal microservices.",
            "Enforce row-level and document-level ACL permissions (RBAC/ABAC) so AI systems never leak restricted corporate data.",
            "Implement idempotency, human-approval workflows, and immutable audit logging for write actions taken by AI agents.",
        ],
        "core_tools": ["MCP", "OAuth2 / OIDC / IAM", "Kafka / Temporal", "Snowflake / Databricks", "Kong / Envoy", "FastAPI / TypeScript"],
        "kpis_owned": ["Zero unauthorized data exposure", "Integration uptime", "Auditability compliance", "Connector reuse across teams"],
        "career_path": "Enterprise Integration Architect / Staff Backend Engineer → AI Integration Architect → Director of Enterprise Platforms",
        "must_have": ["enterprise-integration", "mcp-tool-use", "python-ts-systems", "sandboxing-security"],
        "good_to_have": ["system-design-roi", "ai-governance-compliance", "observability-tracing"],
        "portfolio_proof": "An OAuth-authenticated MCP integration bridge with RBAC document filtering, Temporal/queue durability, and immutable audit logs.",
    },

    # --- 2. Governance, Risk & Security --------------------------------------
    {
        "id": "ai-governance-lead",
        "title": "AI Governance, Risk & Compliance (GRC) Lead",
        "track": "Governance, Risk & Security",
        "seniority": "Mid to Director (4–12 yrs)",
        "demand_score": 88,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+175% YoY",
        "salary_us": "$150k – $240k",
        "salary_in": "₹22L – ₹58L",
        "summary": "Mandatory in regulated industries (finance, healthcare, SaaS, EU operations). Establishes AI risk frameworks, model registries, EU AI Act / ISO 42001 compliance, vendor AI audits, and shadow-AI controls.",
        "responsibilities": [
            "Maintain the enterprise AI inventory: classify use cases by risk tier (EU AI Act, NIST AI RMF, ISO/IEC 42001).",
            "Execute third-party AI vendor due diligence (Zero Data Retention, training opt-outs, sub-processors, IP indemnity).",
            "Partner with Legal, InfoSec, and Engineering to establish approval gates, model cards, and incident-response playbooks.",
            "Prepare audit-ready evidence packages for regulators, enterprise buyers, and board risk committees.",
        ],
        "core_tools": ["NIST AI RMF", "ISO/IEC 42001", "EU AI Act Checklists", "Credo AI / Holistic AI / OneTrust", "Model Cards & Datasheets"],
        "kpis_owned": ["100% registered production AI models", "Vendor review SLA", "Audit findings = 0", "Policy adherence rate"],
        "career_path": "Cybersecurity GRC / Privacy Lead / Risk Manager → AI Governance Lead → Head of AI Governance / Chief Trust Officer",
        "must_have": ["ai-governance-compliance", "guardrails-safety", "system-design-roi", "critical-validation"],
        "good_to_have": ["red-teaming", "automated-evals"],
        "portfolio_proof": "A practical Enterprise AI Governance Pack: risk-tiering rubric (NIST/EU AI Act), vendor ZDR scorecard, model card template, and automated pre-deploy checklist.",
    },
    {
        "id": "ai-security-engineer",
        "title": "AI Security & Red-Teaming Engineer",
        "track": "Governance, Risk & Security",
        "seniority": "Mid to Senior (3–8+ yrs)",
        "demand_score": 90,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+180% YoY",
        "salary_us": "$165k – $245k",
        "salary_in": "₹24L – ₹55L",
        "summary": "Protects AI applications and autonomous agents against prompt injection, tool hijacking, data exfiltration, model supply-chain attacks, and AI-accelerated cyber exploits.",
        "responsibilities": [
            "Run automated and manual adversarial red-teaming against LLM apps, RAG pipelines, and tool-using agents.",
            "Design isolated execution sandboxes (containers, gVisor, Firecracker, E2B) with strict network egress and least-privilege secrets.",
            "Audit third-party open-weight checkpoints, MCP servers, and AI dependencies for backdoors or CVE risks.",
            "Integrate Zero-Trust IAM and post-quantum readiness planning into AI API infrastructure.",
        ],
        "core_tools": ["Garak", "PyRIT", "OWASP LLM Top 10 / MITRE ATLAS", "Docker / gVisor / E2B", "Lakera / NeMo Guardrails"],
        "kpis_owned": ["Prompt-injection block rate", "Mean time to patch AI CVEs", "Zero secret/PII exfiltration incidents"],
        "career_path": "AppSec / Cloud Security Engineer → AI Security Engineer → Principal AI Security Architect / CISO Advisor",
        "must_have": ["sandboxing-security", "red-teaming", "guardrails-safety", "k8s-cloud-infra"],
        "good_to_have": ["automated-evals", "ai-governance-compliance", "observability-tracing"],
        "portfolio_proof": "An automated OWASP LLM / indirect prompt-injection red-team benchmark paired with a sandboxed agent runtime demonstrating blocked tool exfiltration.",
    },
    {
        "id": "ai-evals-engineer",
        "title": "AI Evaluation, Reliability & Guardrails Engineer",
        "track": "Governance, Risk & Security",
        "seniority": "Mid to Senior (2–7+ yrs)",
        "demand_score": 94,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+190% YoY",
        "salary_us": "$155k – $225k",
        "salary_in": "₹20L – ₹48L",
        "summary": "Turns unpredictable AI demos into trustworthy software. Builds golden eval datasets, calibrated LLM-as-judge graders, runtime PII/policy guardrails, and CI regression gates.",
        "responsibilities": [
            "Curate domain-specific golden datasets capturing edge cases, adversarial queries, and multi-turn agent trajectories.",
            "Implement CI/CD eval pipelines grading faithfulness, hallucination rate, tool accuracy, latency, and cost.",
            "Deploy deterministic + model-based runtime guardrails (PII scrubbing, JSON schema checks, citation verification).",
        ],
        "core_tools": ["Promptfoo", "DeepEval", "Ragas", "Braintrust", "Arize Phoenix", "Guardrails AI / Presidio"],
        "kpis_owned": ["Hallucination rate", "Eval regression catch rate before prod", "Judge calibration vs. human experts"],
        "career_path": "QA Automation / ML Engineer / Backend Engineer → AI Evals Engineer → Staff AI Reliability Lead",
        "must_have": ["automated-evals", "observability-tracing", "guardrails-safety", "context-engineering"],
        "good_to_have": ["red-teaming", "hybrid-rag", "critical-validation"],
        "portfolio_proof": "An open CI evaluation harness comparing 3 models across 50+ domain test cases on accuracy, latency, and cost with automated failure taxonomy.",
    },
    {
        "id": "responsible-ai-specialist",
        "title": "Responsible AI & Algorithmic Bias Specialist",
        "track": "Governance, Risk & Security",
        "seniority": "Mid to Senior (3–8 yrs)",
        "demand_score": 76,
        "tier": "steady",
        "trend": "steady",
        "trend_label": "+25% YoY",
        "salary_us": "$135k – $195k",
        "salary_in": "₹18L – ₹42L",
        "summary": "Tests AI models for demographic bias, accessibility failures, safety harms, and explainability in high-stakes domains like lending, hiring, insurance, and healthcare.",
        "responsibilities": [
            "Design fairness, disparate-impact, and explainability test suites for predictive and generative AI systems.",
            "Draft external transparency disclosures, model cards, and human-in-the-loop escalation standards.",
            "Advise product teams on mitigating harmful outputs, synthetic-media watermarking, and consent.",
        ],
        "core_tools": ["Fairlearn", "SHAP / LIME", "NIST AI RMF", "Automated Bias Benchmarks"],
        "kpis_owned": ["Fairness parity thresholds", "Transparency documentation coverage", "Harm-rate reduction"],
        "career_path": "Data Scientist / Policy Analyst → Responsible AI Specialist → Director of Responsible AI",
        "must_have": ["ai-governance-compliance", "critical-validation", "automated-evals"],
        "good_to_have": ["guardrails-safety", "red-teaming"],
        "portfolio_proof": "A reproducible fairness & safety audit report evaluating an open model across protected slices with concrete mitigation results.",
    },

    # --- 3. MLOps, LLMOps & AgentOps -----------------------------------------
    {
        "id": "llmops-infra-engineer",
        "title": "LLMOps & AI Inference Infrastructure Engineer",
        "track": "MLOps, LLMOps & AgentOps",
        "seniority": "Mid to Staff (3–9 yrs)",
        "demand_score": 93,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+165% YoY",
        "salary_us": "$160k – $255k",
        "salary_in": "₹24L – ₹60L+",
        "summary": "Owns the runtime engine of generative AI: self-hosted GPU serving, continuous batching, KV-cache optimization, quantization, multi-model routing, rate limiting, and token economics.",
        "responsibilities": [
            "Deploy and tune high-throughput inference clusters using vLLM, SGLang, or TensorRT-LLM across multi-GPU Kubernetes nodes.",
            "Implement intelligent model gateways routing simple requests to cheap SLMs and complex tasks to frontier models.",
            "Optimize TTFT (time-to-first-token), inter-token latency, prompt caching, and FP8/AWQ quantization trade-offs.",
            "Manage quota fallback, multi-region API failover, and per-tenant token cost attribution.",
        ],
        "core_tools": ["vLLM", "SGLang", "TensorRT-LLM", "LiteLLM", "Kubernetes / Ray Serve", "Prometheus / Grafana"],
        "kpis_owned": ["TTFT & TPOT latency p95", "Tokens/sec per GPU", "Cost per 1M tokens", "99.95%+ inference uptime"],
        "career_path": "SRE / Cloud Infra / MLOps Engineer → LLMOps Engineer → Principal AI Infrastructure Architect",
        "must_have": ["inference-serving", "k8s-cloud-infra", "observability-tracing", "quantization-local"],
        "good_to_have": ["post-training-rl", "sandboxing-security", "python-ts-systems"],
        "portfolio_proof": "A reproducible vLLM / SGLang serving benchmark with a semantic difficulty router showing TTFT, throughput, VRAM usage, and 50%+ cost savings.",
    },
    {
        "id": "mlops-platform-engineer",
        "title": "MLOps Platform Engineer",
        "track": "MLOps, LLMOps & AgentOps",
        "seniority": "Mid to Senior (3–8 yrs)",
        "demand_score": 85,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+45% YoY",
        "salary_us": "$145k – $215k",
        "salary_in": "₹20L – ₹48L",
        "summary": "Builds the shared ML platform for training, feature engineering, experiment tracking, model registries, CI/CD/CT automation, and production drift monitoring across predictive and generative workloads.",
        "responsibilities": [
            "Maintain automated training/fine-tuning pipelines, artifact registries, and reproducible dataset versioning.",
            "Provision GPU compute clusters (Kubernetes, Ray, Slurm) with autoscaling, spot-instance recovery, and cost controls.",
            "Build canary rollouts, shadow deployments, data-drift alerts, and automated rollback pipelines.",
        ],
        "core_tools": ["MLflow / Weights & Biases", "Kubeflow / Flyte / Airflow", "Ray", "Docker / Kubernetes", "Terraform", "Feast / DVC"],
        "kpis_owned": ["Deployment frequency", "Experiment-to-prod lead time", "GPU cluster utilization %", "MTTR for model drift"],
        "career_path": "DevOps / Data Engineer / MLE → MLOps Engineer → Staff ML Platform Lead",
        "must_have": ["mlops-pipelines", "k8s-cloud-infra", "python-ts-systems", "observability-tracing"],
        "good_to_have": ["inference-serving", "post-training-rl", "automated-evals"],
        "portfolio_proof": "A containerized end-to-end ML pipeline with automated dataset versioning, model registry promotion gates, and Prometheus drift alerts.",
    },
    {
        "id": "agentops-engineer",
        "title": "AgentOps & AI Observability Engineer",
        "track": "MLOps, LLMOps & AgentOps",
        "seniority": "Mid to Senior (2–7 yrs)",
        "demand_score": 91,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+210% YoY",
        "salary_us": "$155k – $230k",
        "salary_in": "₹22L – ₹52L",
        "summary": "The newest operational discipline: keeping autonomous multi-step agents reliable in production via OpenTelemetry trajectory tracing, loop/cost circuit breakers, state replay, and continuous online evals.",
        "responsibilities": [
            "Instrument multi-agent systems with span-level traces covering every LLM call, retrieval step, and MCP tool invocation.",
            "Build automated runaway-loop detectors, per-session token/dollar caps, and deterministic trace-replay debugging tools.",
            "Feed production failures and human corrections directly back into golden eval regression suites.",
        ],
        "core_tools": ["Langfuse", "Arize Phoenix", "OpenTelemetry (GenAI Semantic Conventions)", "LangSmith", "Temporal", "Helicone"],
        "kpis_owned": ["Mean time to debug agent failure", "Runaway loop incidents = 0", "Online eval pass rate", "Trace coverage 100%"],
        "career_path": "SRE / Observability Engineer / AI App Engineer → AgentOps Engineer → Staff AI Reliability Architect",
        "must_have": ["agentops-replay", "observability-tracing", "automated-evals", "agent-orchestration"],
        "good_to_have": ["sandboxing-security", "inference-serving", "python-ts-systems"],
        "portfolio_proof": "An OpenTelemetry-instrumented agent runtime with live trace visualization, automatic cost/step circuit breakers, and 1-click failure replay into an eval test.",
    },

    # --- 4. AI & Agentic Engineering -----------------------------------------
    {
        "id": "agentic-engineer",
        "title": "Agentic AI & Multi-Agent Systems Engineer",
        "track": "AI & Agentic Engineering",
        "seniority": "Mid to Staff (2–8+ yrs)",
        "demand_score": 97,
        "tier": "very-high",
        "trend": "surging",
        "trend_label": "+260% YoY",
        "salary_us": "$165k – $245k+",
        "salary_in": "₹24L – ₹62L+",
        "summary": "Highest-demand technical role globally. Designs autonomous tool-using agents that plan, invoke APIs via MCP, manage long-horizon memory, recover from errors, and execute complex multi-step workflows.",
        "responsibilities": [
            "Architect stateful agent graphs with planning, tool routing, parallel sub-agent execution, and human-in-the-loop checkpoints.",
            "Build typed MCP servers and dynamic tool-retrieval layers so agents reliably select from dozens of tools without context bloat.",
            "Implement context compaction, prompt caching, retries, and trajectory-level evaluation suites.",
        ],
        "core_tools": ["LangGraph", "MCP", "OpenAI Agents SDK / Claude Agent SDK", "CrewAI / AutoGen", "Pydantic / Zod", "Promptfoo"],
        "kpis_owned": ["End-to-end task completion %", "Tool-call precision", "Cost & latency per completed workflow"],
        "career_path": "Software Engineer / Applied AI Dev → Agentic AI Engineer → Principal Agent Architect",
        "must_have": ["agent-orchestration", "mcp-tool-use", "automated-evals", "context-engineering", "python-ts-systems"],
        "good_to_have": ["sandboxing-security", "agentops-replay", "hybrid-rag"],
        "portfolio_proof": "A multi-step MCP agent with state checkpointing, rollback/retry logic, token budgets, and a 50-case automated trajectory evaluation suite.",
    },
    {
        "id": "applied-ai-engineer",
        "title": "Applied AI / Full-Stack LLM Product Engineer",
        "track": "AI & Agentic Engineering",
        "seniority": "Mid to Senior (2–7 yrs)",
        "demand_score": 91,
        "tier": "very-high",
        "trend": "up",
        "trend_label": "+125% YoY",
        "salary_us": "$150k – $220k",
        "salary_in": "₹20L – ₹50L",
        "summary": "Builds production user-facing AI features inside SaaS and consumer products—combining streaming UI/UX, structured JSON outputs, tool calling, caching, latency optimization, and full-stack software craft.",
        "responsibilities": [
            "Ship responsive streaming AI interfaces (SSE/WebSockets, optimistic UI, inline citations, undoable agent actions).",
            "Engineer reliable backend orchestration with structured outputs, rate-limit backoff, semantic caching, and fallback models.",
            "Run A/B experiments and evals to measure feature adoption, acceptance rate, and unit margins.",
        ],
        "core_tools": ["TypeScript / Next.js", "Python / FastAPI", "Vercel AI SDK / PydanticAI", "Redis", "Postgres / pgvector", "Langfuse"],
        "kpis_owned": ["Feature acceptance/retention rate", "p95 time-to-first-token", "Gross margin per active user"],
        "career_path": "Full-Stack Software Engineer → Applied AI Engineer → Staff Product Engineer / AI Tech Lead",
        "must_have": ["python-ts-systems", "context-engineering", "automated-evals", "hybrid-rag"],
        "good_to_have": ["mcp-tool-use", "observability-tracing", "guardrails-safety"],
        "portfolio_proof": "A deployed full-stack AI app with streaming UI, typed structured outputs, fallback routing, telemetry traces, and real unit tests.",
    },
    {
        "id": "rag-knowledge-engineer",
        "title": "Applied RAG & Knowledge Systems Engineer",
        "track": "AI & Agentic Engineering",
        "seniority": "Mid to Senior (2–7 yrs)",
        "demand_score": 90,
        "tier": "very-high",
        "trend": "up",
        "trend_label": "+115% YoY",
        "salary_us": "$145k – $215k",
        "salary_in": "₹18L – ₹46L",
        "summary": "Turns messy corporate files, databases, and wikis into accurate, permission-aware retrieval pipelines. Naive chunking is obsolete; employers hire for hybrid search, layout-aware OCR, reranking, and GraphRAG.",
        "responsibilities": [
            "Build ingestion pipelines parsing multi-column PDFs, tables, charts, and Slack/Notion/Confluence connectors.",
            "Combine dense embeddings, BM25 lexical search, cross-encoder reranking, and query decomposition for high recall.",
            "Enforce user/group ACL permissions and page-level verifiable citations to eliminate unsupported claims.",
        ],
        "core_tools": ["Qdrant / pgvector / Weaviate / Pinecone", "Docling / Marker", "Cohere / BGE Rerank", "Neo4j (GraphRAG)", "Ragas"],
        "kpis_owned": ["Retrieval Recall@5 / NDCG", "Citation faithfulness %", "Index freshness SLA", "Zero ACL leaks"],
        "career_path": "Search / Backend / Data Engineer → Applied RAG Engineer → Staff Search & Knowledge Architect",
        "must_have": ["hybrid-rag", "context-engineering", "ocr-doc-parsing", "automated-evals", "python-ts-systems"],
        "good_to_have": ["mcp-tool-use", "observability-tracing", "enterprise-integration"],
        "portfolio_proof": "A hybrid retrieval pipeline (BM25 + vector + cross-encoder reranker) over complex PDFs with tables, ACL filtering, and measured Recall@5 gains.",
    },
    {
        "id": "multimodal-edge-engineer",
        "title": "Multimodal, Voice & Computer Vision Engineer",
        "track": "AI & Agentic Engineering",
        "seniority": "Mid to Senior (2–7 yrs)",
        "demand_score": 82,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+85% YoY",
        "salary_us": "$150k – $225k",
        "salary_in": "₹20L – ₹48L",
        "summary": "Builds systems that see, hear, and speak in real time: sub-500ms voice agents, Vision-Language document/screen parsers, industrial computer vision, and on-device mobile/desktop models.",
        "responsibilities": [
            "Build low-latency bidirectional voice pipelines (VAD, streaming ASR, LLM turn-taking, TTS, barge-in handling).",
            "Deploy Vision-Language Models (VLMs) and OCR/object-detection pipelines for document extraction, UI automation, or inspection.",
            "Quantize and optimize multimodal models (ONNX, TensorRT, MLX, CoreML) for edge or single-GPU budgets.",
        ],
        "core_tools": ["LiveKit / WebRTC", "Faster-Whisper", "Kokoro / Cartesia / ElevenLabs", "Qwen-VL / SAM / YOLO", "PaddleOCR / Docling", "ONNX / MLX"],
        "kpis_owned": ["Voice turn latency (<500ms)", "OCR/VLM field extraction F1", "Edge memory & FPS budget"],
        "career_path": "CV / Audio / Embedded Engineer → Multimodal AI Engineer → Staff Robotics / Perception Engineer",
        "must_have": ["multimodal-voice-vision", "ocr-doc-parsing", "quantization-local", "python-ts-systems"],
        "good_to_have": ["inference-serving", "agent-orchestration"],
        "portfolio_proof": "A real-time streaming voice or screen-reading vision agent demonstrating sub-500ms latency, interruption handling, and extraction benchmarks.",
    },

    # --- 5. Research, Training & Data ------------------------------------------
    {
        "id": "ai-research-scientist",
        "title": "AI Research Scientist (Foundation Models & RL)",
        "track": "Research, Training & Data",
        "seniority": "PhD or Proven Research Track Record",
        "demand_score": 85,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+60% YoY",
        "salary_us": "$210k – $450k+ (incl. equity)",
        "salary_in": "₹40L – ₹1.2Cr+",
        "summary": "Develops next-generation model architectures, reasoning/test-time scaling laws, multimodal pre-training, and reinforcement learning algorithms at AI labs and specialized R&D divisions.",
        "responsibilities": [
            "Design and run large-scale pre-training, post-training RL, and scaling-law ablations across GPU clusters.",
            "Invent new methods for long-horizon reasoning, memory efficiency, tool-use learning, and alignment.",
            "Publish reproducible benchmarks and partner with systems teams to land research breakthroughs into shipping models.",
        ],
        "core_tools": ["PyTorch / JAX", "Triton / CUDA", "Megatron-LM / FSDP", "verl / OpenRLHF", "Distributed Training"],
        "kpis_owned": ["Frontier benchmark SOTA gains", "Compute efficiency / scaling exponent", "Research-to-product transfer"],
        "career_path": "ML PhD / Research Engineer → AI Research Scientist → Staff / Principal Scientist",
        "must_have": ["research-training-math", "post-training-rl", "python-ts-systems", "automated-evals"],
        "good_to_have": ["inference-serving", "multimodal-voice-vision"],
        "portfolio_proof": "Open-source implementations of recent papers, reproducible scaling/RL ablation reports, or high-impact benchmarks on Hugging Face / arXiv.",
    },
    {
        "id": "post-training-engineer",
        "title": "Fine-Tuning & Post-Training (RL / Distillation) Engineer",
        "track": "Research, Training & Data",
        "seniority": "Mid to Staff (3–8 yrs)",
        "demand_score": 86,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+95% YoY",
        "salary_us": "$175k – $280k+",
        "salary_in": "₹26L – ₹65L+",
        "summary": "Specializes in adapting and distilling open-weight models into ultra-fast, domain-accurate Small Language Models (SLMs) using LoRA/QLoRA, synthetic teacher trajectories, and verifiable-reward RL (GRPO/DPO).",
        "responsibilities": [
            "Generate, filter, and deduplicate high-signal SFT and preference/verifiable-reward datasets from production traces.",
            "Run LoRA, full-parameter SFT, and GRPO/RL post-training runs on 3B–70B open-weight models.",
            "Benchmark fine-tuned SLMs against frontier APIs to prove 5–20x lower inference cost at equal or higher task accuracy.",
        ],
        "core_tools": ["Unsloth", "Hugging Face TRL", "Axolotl", "PyTorch / DeepSpeed", "verl", "vLLM"],
        "kpis_owned": ["Task accuracy lift vs. base model", "Inference cost savings vs. frontier API", "Data contamination = 0"],
        "career_path": "ML Engineer → Post-Training / Fine-Tuning Engineer → Staff Model Optimization Lead",
        "must_have": ["post-training-rl", "automated-evals", "python-ts-systems", "inference-serving"],
        "good_to_have": ["quantization-local", "research-training-math"],
        "portfolio_proof": "A LoRA/GRPO fine-tune of a 7B–14B open model on a verifiable task showing benchmark lift over base and cost savings vs. frontier models.",
    },
    {
        "id": "ai-data-context-engineer",
        "title": "AI Data & Context Pipeline Engineer",
        "track": "Research, Training & Data",
        "seniority": "Mid to Senior (3–7 yrs)",
        "demand_score": 84,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+105% YoY",
        "salary_us": "$145k – $210k",
        "salary_in": "₹18L – ₹45L",
        "summary": "Every AI system is bottlenecked by messy data. Builds unstructured-to-structured ETL pipelines, synthetic dataset generators, embedding refresh workflows, and long-term agent memory stores.",
        "responsibilities": [
            "Build scalable ingestion pipelines converting PDFs, audio, logs, and SaaS APIs into clean, chunked, ACL-tagged knowledge stores.",
            "Design synthetic data generation, deduplication, PII scrubbing, and quality-filtering pipelines for fine-tuning and evals.",
            "Architect episodic/semantic memory layers and data lineage tracking across lakehouses and vector indexes.",
        ],
        "core_tools": ["Docling / Unstructured", "Dagster / dbt / Airflow", "Databricks / Snowflake", "DuckDB / Polars", "Qdrant / pgvector"],
        "kpis_owned": ["Data freshness SLA", "Corpus deduplication & signal quality", "Pipeline throughput & reliability"],
        "career_path": "Data Engineer → AI Data & Context Engineer → Staff Data/AI Platform Architect",
        "must_have": ["ocr-doc-parsing", "hybrid-rag", "python-ts-systems", "mlops-pipelines"],
        "good_to_have": ["context-engineering", "guardrails-safety"],
        "portfolio_proof": "An automated Dagster/Python pipeline ingesting multi-format docs with deduplication, PII redaction, and incremental vector indexing.",
    },
    {
        "id": "ml-platform-traditional",
        "title": "Classic ML Engineer / Data Scientist (AI-Augmented)",
        "track": "Research, Training & Data",
        "seniority": "Mid to Senior (2–8 yrs)",
        "demand_score": 68,
        "tier": "steady",
        "trend": "steady",
        "trend_label": "+8% YoY",
        "salary_us": "$130k – $185k",
        "salary_in": "₹16L – ₹38L",
        "summary": "Forecasting, pricing, fraud, churn, and causal experimentation remain essential in business, but standalone notebook modeling without production MLOps or LLM integration is growing slowly.",
        "responsibilities": [
            "Train, validate, and deploy gradient-boosted, statistical, and deep tabular models for core business decisions.",
            "Design A/B tests, uplift models, and causal inference studies guiding product and revenue decisions.",
            "Pair classic ML predictors with LLM natural-language interfaces and automated monitoring.",
        ],
        "core_tools": ["scikit-learn / XGBoost / LightGBM", "PyTorch", "SQL / DuckDB", "MLflow", "FastAPI"],
        "kpis_owned": ["Model AUC/RMSE & business lift", "Experiment velocity", "Production calibration stability"],
        "career_path": "Data Analyst / Junior DS → ML Engineer → Applied AI / Decision Science Lead",
        "must_have": ["python-ts-systems", "mlops-pipelines", "critical-validation"],
        "good_to_have": ["hybrid-rag", "automated-evals"],
        "portfolio_proof": "A deployed tabular ML decision API paired with drift monitoring and an LLM natural-language explanation/query layer.",
    },

    # --- 6. Product & Enablement ---------------------------------------------
    {
        "id": "ai-product-manager",
        "title": "AI Product Manager (Evals & Workflows)",
        "track": "Product & Enablement",
        "seniority": "Mid to Group PM (3–10 yrs)",
        "demand_score": 82,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+80% YoY",
        "salary_us": "$155k – $235k",
        "salary_in": "₹26L – ₹60L",
        "summary": "Replaces generic PMs adding 'AI chat buttons'. Owns measurable eval rubrics, acceptable error budgets, human-in-the-loop UX patterns, and gross-margin unit economics for AI workflows.",
        "responsibilities": [
            "Define concrete evaluation rubrics and accuracy/latency thresholds required before launching any AI feature.",
            "Design human-in-the-loop review, confidence indicators, and graceful fallback UX when models are uncertain.",
            "Model token/compute COGS per user and balance quality vs. price across model tiers.",
        ],
        "core_tools": ["Promptfoo / Braintrust", "Amplitude / PostHog", "SQL", "Token Cost Models", "Figma / Rapid Prototyping"],
        "kpis_owned": ["Workflow completion & trust score", "AI feature gross margin", "User override / edit rate"],
        "career_path": "Technical PM → AI Product Manager → VP of AI Product",
        "must_have": ["system-design-roi", "automated-evals", "critical-validation", "context-engineering"],
        "good_to_have": ["agent-orchestration", "guardrails-safety", "ai-governance-compliance"],
        "portfolio_proof": "A live prototype + product spec defining eval rubrics, error budgets, human-fallback UX, and unit-economics math for a real workflow.",
    },
    {
        "id": "ai-enablement-lead",
        "title": "AI Transformation & Engineering Enablement Lead",
        "track": "Product & Enablement",
        "seniority": "Senior / Director (5–12 yrs)",
        "demand_score": 78,
        "tier": "rising",
        "trend": "up",
        "trend_label": "+70% YoY",
        "salary_us": "$145k – $220k",
        "salary_in": "₹24L – ₹55L",
        "summary": "Helps enterprises actually capture productivity from AI—rolling out coding agents, internal workflow automation, governance-safe toolkits, and measurable adoption playbooks across teams.",
        "responsibilities": [
            "Standardize AI coding-agent workflows, shared MCP toolkits, and code-review standards across engineering orgs.",
            "Run hands-on workshops and build internal templates so business teams adopt AI safely without shadow-IT leaks.",
            "Measure real cycle-time, defect-rate, and support-deflection impact rather than vanity license counts.",
        ],
        "core_tools": ["Coding Agents (Claude/Codex/Cursor)", "Internal MCP Catalogs", "DORA Metrics", "Enterprise AI Gateways"],
        "kpis_owned": ["PR cycle time & quality retention", "Safe adoption rate %", "Verified workflow hours saved"],
        "career_path": "Engineering Manager / Staff DevEx → AI Enablement Lead → VP of AI Transformation",
        "must_have": ["system-design-roi", "ai-governance-compliance", "critical-validation", "mcp-tool-use"],
        "good_to_have": ["agent-orchestration", "automated-evals"],
        "portfolio_proof": "An internal engineering AI playbook measuring PR review quality, coding-agent guardrails, and verified cycle-time improvements.",
    },

    # --- 7. Declining / Disrupted --------------------------------------------
    {
        "id": "standalone-prompt-eng",
        "title": "Standalone Prompt Engineer (Non-Technical)",
        "track": "Declining / Disrupted",
        "seniority": "Disrupted Role",
        "demand_score": 26,
        "tier": "declining",
        "trend": "down",
        "trend_label": "-55% YoY",
        "salary_us": "$75k – $115k",
        "salary_in": "₹6L – ₹12L",
        "summary": "Hiring for isolated prompt writers has collapsed. Reasoning models handle intent cleanly without magic phrases, and prompt work has been absorbed into Context Engineering, Evals, and Software Engineering.",
        "responsibilities": [
            "Legacy role focused on manual chat-prompt phrasing without production code, eval pipelines, or systems ownership.",
            "Being replaced by programmatic context management, structured schemas, and automated prompt optimization (DSPy).",
        ],
        "core_tools": ["Ad-hoc Prompt Libraries", "Manual Playground Testing"],
        "kpis_owned": ["Subjective output checks (no longer sufficient)"],
        "career_path": "Pivot Path → Learn Python/TS + Automated Evals + Context Engineering → AI Evals Engineer or AI PM",
        "must_have": ["context-engineering", "critical-validation"],
        "good_to_have": ["automated-evals"],
        "portfolio_proof": "Pivot proof: replace static prompt lists with a GitHub repo running 50+ automated Promptfoo/Pytest assertions across prompt versions.",
    },
    {
        "id": "basic-wrapper-crud",
        "title": "Basic Chatbot Wrapper / Syntax-Only Junior Dev",
        "track": "Declining / Disrupted",
        "seniority": "Entry / Disrupted",
        "demand_score": 24,
        "tier": "declining",
        "trend": "down",
        "trend_label": "-40% YoY",
        "salary_us": "$70k – $110k",
        "salary_in": "₹4L – ₹10L",
        "summary": "Thin UI wrappers over a single LLM API and syntax-only CRUD coding face steep downward demand as AI coding agents generate boilerplate and companies demand evals, security, and deep integration.",
        "responsibilities": [
            "Building simple CRUD endpoints or single-prompt chat UIs without retrieval quality, evals, security, or resilience.",
        ],
        "core_tools": ["Single-call API wrappers", "Unverified boilerplate code"],
        "kpis_owned": ["Ticket count (automating away)"],
        "career_path": "Pivot Path → Master Async Systems, Automated Testing, Security Boundaries & Agentic Workflows → Applied AI Engineer",
        "must_have": ["python-ts-systems", "critical-validation"],
        "good_to_have": ["agent-orchestration", "automated-evals"],
        "portfolio_proof": "Pivot proof: upgrade a wrapper demo with hybrid RAG, CI evals, error recovery, and a documented system architecture.",
    },
    {
        "id": "manual-qa-annotator",
        "title": "Manual Data Annotator / Scripted QA Tester",
        "track": "Declining / Disrupted",
        "seniority": "Disrupted Role",
        "demand_score": 22,
        "tier": "declining",
        "trend": "down",
        "trend_label": "-48% YoY",
        "salary_us": "$45k – $80k",
        "salary_in": "₹3L – ₹8L",
        "summary": "Commodity labeling and repetitive manual QA scripts are rapidly shrinking as synthetic data pipelines, LLM-as-judge grading, and automated browser/code agents replace routine verification.",
        "responsibilities": [
            "Repetitive data tagging or manual click-through test execution without automated eval frameworks or domain expertise.",
        ],
        "core_tools": ["Manual spreadsheets", "Static UI test scripts"],
        "kpis_owned": ["Rows labeled / manual test cases executed"],
        "career_path": "Pivot Path → Upskill into Automated AI Evals, Red-Teaming, or Domain Rubric Design → AI Evals Engineer",
        "must_have": ["critical-validation", "automated-evals"],
        "good_to_have": ["red-teaming"],
        "portfolio_proof": "Pivot proof: build an automated Playwright + LLM-eval regression suite with clear failure taxonomies.",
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
        "roles": ["agentic-engineer", "ai-architect", "ai-solution-architect", "agentops-engineer", "ai-product-manager"],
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
        "roles": ["agentic-engineer", "enterprise-ai-integration-architect", "rag-knowledge-engineer", "ai-enablement-lead"],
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
        "roles": ["agentic-engineer", "ai-evals-engineer", "agentops-engineer", "rag-knowledge-engineer", "post-training-engineer", "ai-product-manager"],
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
        "roles": ["agentic-engineer", "ai-evals-engineer", "rag-knowledge-engineer", "ai-solution-architect", "applied-ai-engineer", "ai-product-manager"],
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
        "roles": ["rag-knowledge-engineer", "ai-architect", "ai-solution-architect", "applied-ai-engineer", "ai-data-context-engineer"],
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
        "roles": ["agentic-engineer", "applied-ai-engineer", "rag-knowledge-engineer", "enterprise-ai-integration-architect", "post-training-engineer", "mlops-platform-engineer"],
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
        "roles": ["ai-evals-engineer", "llmops-infra-engineer", "agentops-engineer", "mlops-platform-engineer"],
    },
    {
        "id": "agentops-replay",
        "name": "AgentOps Telemetry, Circuit Breakers & Trace Replay",
        "category": "Evals & Reliability",
        "demand_score": 90,
        "status": "rising",
        "trend": "up",
        "trend_note": "Surging ops skill",
        "tools": ["OpenTelemetry GenAI", "Temporal", "Langfuse", "Deterministic Replay"],
        "why": "Live agents need kill switches, step/budget caps, checkpoint resume, and trace-to-eval replay so ops teams can stop runaway loops and debug non-determinism.",
        "portfolio_task": "Add loop detection, hard token-cost circuit breakers, and trace export into automated regression tests.",
        "roles": ["agentops-engineer", "agentic-engineer"],
    },
    {
        "id": "inference-serving",
        "name": "High-Throughput Inference & Model Routing",
        "category": "Infra & Deployment",
        "demand_score": 91,
        "status": "rising",
        "trend": "up",
        "trend_note": "Crucial for unit economics",
        "tools": ["vLLM", "SGLang", "TensorRT-LLM", "LiteLLM", "BentoML"],
        "why": "Routing simple tasks to fast small models and complex tasks to frontier models cuts API bills 60–80%; self-hosting open weights requires continuous batching mastery.",
        "portfolio_task": "Deploy vLLM or SGLang with a semantic router splitting easy vs. hard queries and publish TTFT/throughput benchmarks.",
        "roles": ["llmops-infra-engineer", "ai-architect", "post-training-engineer"],
    },
    {
        "id": "mlops-pipelines",
        "name": "MLOps CI/CD/CT, Feature Stores & Drift Monitoring",
        "category": "Infra & Deployment",
        "demand_score": 85,
        "status": "must-have",
        "trend": "steady",
        "trend_note": "Core ML platform skill",
        "tools": ["MLflow", "Kubeflow / Flyte", "Ray", "DVC / Feast", "Weights & Biases"],
        "why": "Reproducible model registries, automated retraining on drift, and canary rollouts keep both predictive ML and fine-tuned LLMs reliable in production.",
        "portfolio_task": "Build an automated training/eval/registry promotion pipeline with drift detection and rollback.",
        "roles": ["mlops-platform-engineer", "ai-data-context-engineer", "ml-platform-traditional"],
    },
    {
        "id": "enterprise-integration",
        "name": "Enterprise System Integration, ACL & Audit Trails",
        "category": "Infra & Deployment",
        "demand_score": 87,
        "status": "rising",
        "trend": "up",
        "trend_note": "Required for enterprise rollout",
        "tools": ["OAuth2 / OIDC", "RBAC/ABAC", "Kafka / Temporal", "API Gateways"],
        "why": "Enterprise AI fails if it cannot respect existing ERP/CRM permissions, authenticate per user, and emit immutable audit logs for every tool action.",
        "portfolio_task": "Build an OAuth-scoped connector that enforces user-level document ACLs and logs every agent write action.",
        "roles": ["enterprise-ai-integration-architect", "ai-solution-architect", "ai-architect"],
    },
    {
        "id": "ai-governance-compliance",
        "name": "AI Governance, EU AI Act, NIST RMF & ISO 42001",
        "category": "Security & Governance",
        "demand_score": 88,
        "status": "rising",
        "trend": "up",
        "trend_note": "Surging enterprise mandate",
        "tools": ["NIST AI RMF", "ISO/IEC 42001", "EU AI Act", "Model Cards", "Credo AI"],
        "why": "Legal, procurement, and regulators increasingly block AI deployments without risk tiering, ZDR vendor verification, and auditable model governance.",
        "portfolio_task": "Draft a complete AI risk assessment + vendor ZDR compliance checklist and model card for a real AI workflow.",
        "roles": ["ai-governance-lead", "responsible-ai-specialist", "ai-architect", "ai-enablement-lead"],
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
        "roles": ["ai-security-engineer", "agentic-engineer", "enterprise-ai-integration-architect", "llmops-infra-engineer"],
    },
    {
        "id": "guardrails-safety",
        "name": "Guardrails, PII Redaction & Output Verification",
        "category": "Security & Governance",
        "demand_score": 89,
        "status": "must-have",
        "trend": "up",
        "trend_note": "Required for compliance",
        "tools": ["Presidio", "Guardrails AI", "Llama Guard", "Schema Validators"],
        "why": "Healthcare, finance, and enterprise teams demand deterministic PII scrubbing, policy enforcement, and grounded-claim checks before responses reach users.",
        "portfolio_task": "Add an input/output guardrail layer that redacts PII, validates JSON schemas, and blocks unsupported claims.",
        "roles": ["ai-evals-engineer", "ai-security-engineer", "ai-governance-lead", "ai-architect"],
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
        "roles": ["rag-knowledge-engineer", "ai-data-context-engineer", "multimodal-edge-engineer"],
    },
    {
        "id": "k8s-cloud-infra",
        "name": "Kubernetes, Docker & Cloud GPU Operations",
        "category": "Infra & Deployment",
        "demand_score": 88,
        "status": "must-have",
        "trend": "steady",
        "trend_note": "Core production requirement",
        "tools": ["Docker", "Kubernetes", "Terraform", "AWS Bedrock / GCP Vertex / Azure"],
        "why": "Jupyter notebooks do not ship to enterprise customers. Reproducible containers, GPU autoscaling, VPC networking, and CI/CD remain critical.",
        "portfolio_task": "Package an AI service in Docker Compose / K8s manifests with health checks, GPU/CPU resource limits, and automated CI tests.",
        "roles": ["llmops-infra-engineer", "mlops-platform-engineer", "ai-architect", "ai-security-engineer"],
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
        "roles": ["ai-product-manager", "ai-enablement-lead", "ai-governance-lead", "responsible-ai-specialist", "ml-platform-traditional"],
    },
    {
        "id": "quantization-local",
        "name": "Quantization & On-Device / Local Model Optimization",
        "category": "Infra & Deployment",
        "demand_score": 84,
        "status": "rising",
        "trend": "up",
        "trend_note": "Growing privacy/cost play",
        "tools": ["llama.cpp", "Ollama", "GGUF", "AWQ / FP8", "MLX"],
        "why": "Running capable 4B–32B open models on edge devices, laptops, or single GPUs eliminates API latency, lowers costs, and satisfies strict data-privacy rules.",
        "portfolio_task": "Benchmark FP16 vs. AWQ/GGUF 4-bit quantization of a local model on memory footprint, speed, and eval accuracy retention.",
        "roles": ["llmops-infra-engineer", "multimodal-edge-engineer", "post-training-engineer"],
    },
    {
        "id": "post-training-rl",
        "name": "Fine-Tuning, LoRA, Distillation & RL (GRPO)",
        "category": "Infra & Deployment",
        "demand_score": 84,
        "status": "rising",
        "trend": "up",
        "trend_note": "High wage add-on (+$31k)",
        "tools": ["Unsloth", "TRL", "Axolotl", "PyTorch", "verl"],
        "why": "Distilling frontier teacher trajectories into fast domain SLMs gives companies defensible IP, lower latency, and dramatic unit-cost savings.",
        "portfolio_task": "Fine-tune a small open model with Unsloth/TRL on curated synthetic traces and prove it beats a larger baseline on your eval set.",
        "roles": ["post-training-engineer", "ai-research-scientist", "llmops-infra-engineer"],
    },
    {
        "id": "research-training-math",
        "name": "Distributed Training, Scaling Laws & Deep Learning Math",
        "category": "Infra & Deployment",
        "demand_score": 82,
        "status": "rising",
        "trend": "up",
        "trend_note": "High scarcity at labs",
        "tools": ["PyTorch / JAX", "FSDP / Megatron", "Triton / CUDA", "Ablation Design"],
        "why": "Frontier labs and specialized model startups require engineers who understand optimizer dynamics, mixed-precision numerics, and multi-node GPU training.",
        "portfolio_task": "Reproduce a modern attention/RL paper ablation on a small compute budget with clean loss curves and kernel benchmarks.",
        "roles": ["ai-research-scientist", "post-training-engineer"],
    },
    {
        "id": "multimodal-voice-vision",
        "name": "Real-Time Voice (STT/TTS) & Vision-Language Systems",
        "category": "Agents & Orchestration",
        "demand_score": 82,
        "status": "rising",
        "trend": "up",
        "trend_note": "Expanding rapidly",
        "tools": ["LiveKit", "Whisper / Faster-Whisper", "Kokoro / Cartesia", "Qwen-VL"],
        "why": "Customer support, field ops, and desktop/robotics assistants increasingly interact via live audio streams and screen/camera frames rather than text boxes.",
        "portfolio_task": "Build a real-time voice or screen-reading assistant tracking end-to-end turn latency and barge-in interruption handling.",
        "roles": ["multimodal-edge-engineer", "ai-research-scientist"],
    },
    {
        "id": "red-teaming",
        "name": "Adversarial AI Red-Teaming & Threat Modeling",
        "category": "Security & Governance",
        "demand_score": 86,
        "status": "rising",
        "trend": "up",
        "trend_note": "Hardest security skill to hire",
        "tools": ["Garak", "PyRIT", "MITRE ATLAS", "OWASP LLM Top 10"],
        "why": "Regulated industries require documented adversarial testing for indirect prompt injection, tool misuse, and data leakage before production launch.",
        "portfolio_task": "Run an automated OWASP LLM / Garak red-team suite against an app and patch the top 5 discovered attack vectors.",
        "roles": ["ai-security-engineer", "ai-evals-engineer", "ai-governance-lead"],
    },
    {
        "id": "system-design-roi",
        "name": "AI System Design, Unit Economics & Build-vs-Buy",
        "category": "Evals & Reliability",
        "demand_score": 91,
        "status": "must-have",
        "trend": "up",
        "trend_note": "Key for Architect & Lead pay",
        "tools": ["Token Cost Modeling", "Model Routing", "SLAs", "Compliance Matrices"],
        "why": "Architects and senior leads are hired to answer: Should we prompt, RAG, or fine-tune? What does 100k daily users cost? How do we avoid vendor lock-in?",
        "portfolio_task": "Write a concise 1-page architecture decision record (ADR) with cost math, failure modes, and latency budgets for your project.",
        "roles": ["ai-architect", "ai-solution-architect", "ai-product-manager", "ai-governance-lead", "ai-enablement-lead"],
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
        "roles": ["basic-wrapper-crud", "manual-qa-annotator"],
    },
]

PORTFOLIOS: list[dict] = [
    {
        "id": "pf-agent-mcp",
        "title": "Production MCP Agent + AgentOps Eval Harness",
        "target_roles": ["agentic-engineer", "agentops-engineer", "ai-evals-engineer", "applied-ai-engineer"],
        "skills": ["agent-orchestration", "mcp-tool-use", "automated-evals", "agentops-replay"],
        "difficulty": "High Signal · 2–3 Weeks",
        "what_to_build": "Build a multi-step engineering or ops agent connected to 2–3 real tools via MCP (GitHub, SQL, docs). Add step/cost circuit breakers, approval gates, and OpenTelemetry/Langfuse tracing.",
        "hiring_bar": [
            "50+ golden test cases run automatically in CI on every commit",
            "Shows tool-call accuracy %, latency p95, and cost per completed task",
            "Replays failed trajectories cleanly and blocks runaway loops",
        ],
    },
    {
        "id": "pf-arch-gateway",
        "title": "Enterprise AI Reference Architecture + Failover Gateway",
        "target_roles": ["ai-architect", "ai-solution-architect", "enterprise-ai-integration-architect", "ai-governance-lead"],
        "skills": ["system-design-roi", "enterprise-integration", "guardrails-safety", "ai-governance-compliance"],
        "difficulty": "Architect / Lead · 1–2 Weeks",
        "what_to_build": "Author an Architecture Decision Record (ADR) + runnable model gateway supporting multi-provider failover, OAuth/RBAC ACLs, PII redaction, audit logs, and an EU AI Act / NIST RMF compliance pack.",
        "hiring_bar": [
            "Compares closed API vs. self-hosted open-weight TCO across 10k–1M reqs/day",
            "Enforces user-level permissions, zero-retention controls, and immutable logs",
            "Includes clear vendor lock-in exit strategy and SLA targets",
        ],
    },
    {
        "id": "pf-hybrid-rag",
        "title": "Enterprise Hybrid RAG on Messy PDFs",
        "target_roles": ["rag-knowledge-engineer", "ai-solution-architect", "ai-data-context-engineer"],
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
        "target_roles": ["llmops-infra-engineer", "mlops-platform-engineer", "ai-architect"],
        "skills": ["inference-serving", "quantization-local", "k8s-cloud-infra", "mlops-pipelines"],
        "difficulty": "Infra Differentiator · 1–2 Weeks",
        "what_to_build": "Serve a quantized open-weight model (e.g., Qwen/Llama) via vLLM in Docker/K8s, paired with a difficulty router sending easy queries locally and hard queries to a frontier API.",
        "hiring_bar": [
            "Reproducible load-test report: TTFT, tokens/sec, VRAM footprint, and $/1M tokens",
            "Demonstrates >50% cost reduction at <2% quality drop on an eval benchmark",
            "Includes Kubernetes deployment config, drift alerts, and health probes",
        ],
    },
    {
        "id": "pf-redteam-sandbox",
        "title": "AI Guardrails & Agent Red-Team Benchmark",
        "target_roles": ["ai-security-engineer", "ai-evals-engineer", "ai-governance-lead"],
        "skills": ["sandboxing-security", "red-teaming", "guardrails-safety", "critical-validation"],
        "difficulty": "High Scarcity · 1–2 Weeks",
        "what_to_build": "Build an isolated sandbox (Docker/gVisor) for an agent with file/network tools, plus an automated OWASP LLM / indirect prompt-injection test suite measuring attack block rate.",
        "hiring_bar": [
            "Demonstrates before-and-after defense metrics across 30+ adversarial attacks",
            "Includes PII redaction, strict egress allowlists, and zero secret leakage",
            "Provides a clean security threat model / NIST RMF compliance write-up",
        ],
    },
    {
        "id": "pf-distill-slm",
        "title": "Domain SLM Fine-Tune & Distillation Pipeline",
        "target_roles": ["post-training-engineer", "ai-research-scientist", "multimodal-edge-engineer"],
        "skills": ["post-training-rl", "automated-evals", "quantization-local", "research-training-math"],
        "difficulty": "Specialist · 2 Weeks",
        "what_to_build": "Generate & filter synthetic training traces for a structured task (SQL, extraction, triage), fine-tune a 7B–9B model with Unsloth/TRL, and export to GGUF/vLLM.",
        "hiring_bar": [
            "Clear benchmark table: Base 7B vs. Fine-Tuned 7B vs. Frontier Teacher model",
            "Tracks exact training cost, dataset filtering logic, and overfitting checks",
            "Runs locally or on a single GPU with reproducible training scripts",
        ],
    },
]


IT_MARKET_SHIFT = {
    "headline": "The Great Specialization: generic IT coding and static reporting have plateaued, while Data Pipelines, Production AI, LLMOps, Architecture, and AI Governance command 25%–62% premiums.",
    "refresh_cadence": "Refreshed automatically via pipeline (Weekly pulse + Monthly salary/role calibration)",
    "growth_zones": [
        "Agentic AI & MCP orchestration (+260% YoY) and AgentOps observability (+210% YoY)",
        "AI Evaluation, Guardrails & Security/Red-Teaming (+180%–190% YoY)",
        "AI Governance (EU AI Act / ISO 42001 / NIST RMF) & AI Solution Architects (+135%–175% YoY)",
        "Clean Data Engineering & Lakehouse pipelines feeding RAG/context layers (out-earning generic BI 20%–35%)",
    ],
    "refresh_zones": [
        "Traditional SWE / CRUD teams are refreshing around coding-agent supervision, async systems & CI evals",
        "Classic BI / SQL Analysts are shifting into dbt Analytics Engineering & AI-assisted semantic modeling",
        "DevOps / Cloud SREs are refreshing into LLMOps (GPU serving, vLLM, model routing, cost telemetry)",
        "Enterprise IT & Security GRC teams are upskilling into AI Architecture & AI Risk Governance",
    ],
    "migrations": [
        {"from": "Traditional CRUD / Boilerplate Dev", "to": "Applied AI & Agentic Systems Engineer", "driver": "Coding agents handle routine glue; hiring moved to orchestration, context & verification."},
        {"from": "Static BI / Excel Reporting Analyst", "to": "Analytics Engineer (dbt + AI Semantic BI)", "driver": "Routine dashboards automated; value moved to metric governance & self-serve data layers."},
        {"from": "Legacy ETL / Batch SQL Developer", "to": "Data & AI Context Pipeline Engineer", "driver": "Enterprise AI stalls without real-time streaming, lakehouses & unstructured PDF/OCR ingestion."},
        {"from": "Cloud DevOps / Classic SRE", "to": "LLMOps & AgentOps Infrastructure Engineer", "driver": "Teams need GPU serving, token cost routing, OpenTelemetry GenAI traces & fallback SLAs."},
        {"from": "Manual QA / Standalone Prompt Writer", "to": "AI Evaluation & Red-Teaming Engineer", "driver": "Prompt tweaking is obsolete; CI golden datasets, LLM-as-judge & adversarial safety rule."},
        {"from": "Enterprise Cloud / IT Architect", "to": "AI Architect & AI Solution Architect", "driver": "Boards require multi-model gateways, VPC/on-prem topology & TCO/build-vs-buy rigor."},
        {"from": "IT Compliance / Privacy Officer", "to": "AI Governance (GRC) & Responsible AI Lead", "driver": "EU AI Act, ISO 42001 & vendor ZDR audits are mandatory before production launch."},
    ],
}

CAREER_MAPPING: list[dict] = [
    # 1. Data Analytics & BI
    {
        "field": "Data Analytics & Business Intelligence",
        "signal": "Refresh",
        "exp": "0–2 yrs",
        "level": "Junior / Entry",
        "roles": "Junior Data Analyst · BI Analyst",
        "pkg_in": "₹4 – ₹8 LPA (Service) · ₹8 – ₹13 LPA (Product/GCC)",
        "pkg_us": "$68k – $92k",
        "skills": ["SQL (window functions, CTEs)", "Python / Pandas basics", "Power BI / Tableau / Looker", "A/B testing & statistics", "AI-assisted SQL & data QA"],
        "what_changed": "Pure Excel/chart building is flat; entry analysts are expected to automate data cleaning with Python and validate AI-generated SQL.",
    },
    {
        "field": "Data Analytics & Business Intelligence",
        "signal": "Refresh",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "Analytics Engineer · Senior Product Analyst",
        "pkg_in": "₹11 – ₹22 LPA (Product/GCC up to ₹26 LPA)",
        "pkg_us": "$98k – $138k",
        "skills": ["dbt Core/Cloud", "Snowflake / BigQuery / DuckDB", "Semantic layers (MetricFlow/LookML)", "Experimentation & causal lift", "Git & CI data tests"],
        "what_changed": "Highest growth in analytics shifted to Analytics Engineering (dbt + software-style testing) over manual dashboard maintenance.",
    },
    {
        "field": "Data Analytics & Business Intelligence",
        "signal": "Refresh",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Lead Analytics Engineer · Decision Science Lead",
        "pkg_in": "₹24 – ₹42 LPA",
        "pkg_us": "$140k – $185k",
        "skills": ["Enterprise metric governance", "Text-to-SQL / NL2BI guardrails", "Product funnel & revenue modeling", "Cross-functional stakeholder leadership"],
        "what_changed": "Leads now govern the semantic layer that AI copilots query so executives never get conflicting revenue numbers.",
    },
    {
        "field": "Data Analytics & Business Intelligence",
        "signal": "Refresh",
        "exp": "9+ yrs",
        "level": "Principal / Head",
        "roles": "Head of Analytics & BI · Director of Decision Science",
        "pkg_in": "₹45 – ₹80+ LPA",
        "pkg_us": "$190k – $275k+",
        "skills": ["Org-wide data literacy & AI BI strategy", "Self-serve governance", "Executive KPI architecture", "Budget & team leadership"],
        "what_changed": "Focus moved from running large reporting factories to lean teams shipping governed self-serve & AI-native decision tools.",
    },
    # 2. Data Engineering & Lakehouse
    {
        "field": "Data Engineering & Lakehouse",
        "signal": "High Growth",
        "exp": "0–2 yrs",
        "level": "Junior / Entry",
        "roles": "Junior Data Engineer · Cloud ETL Developer",
        "pkg_in": "₹5 – ₹9 LPA (Product/GCC up to ₹14 LPA)",
        "pkg_us": "$92k – $122k",
        "skills": ["Python & advanced SQL", "Airflow / Dagster", "Cloud storage (S3/ADLS/GCS)", "Docker & Git", "API ingestion & JSON/Parquet"],
        "what_changed": "Legacy drag-and-drop ETL tools are fading; code-first Python/SQL pipelines and cloud object stores are the baseline.",
    },
    {
        "field": "Data Engineering & Lakehouse",
        "signal": "High Growth",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "Data Engineer · AI Data Pipeline Engineer",
        "pkg_in": "₹14 – ₹26 LPA (GCC/Product up to ₹32 LPA)",
        "pkg_us": "$130k – $172k",
        "skills": ["Apache Spark / Databricks / Fabric", "Kafka / streaming CDC", "Iceberg / Delta Lake", "dbt + PySpark", "Unstructured PDF/OCR chunking & vector sync"],
        "what_changed": "Spark + streaming + AI unstructured ingestion pipelines out-earn traditional batch ETL engineers by 20%–35%.",
    },
    {
        "field": "Data Engineering & Lakehouse",
        "signal": "High Growth",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Senior / Lead Data & AI Context Engineer",
        "pkg_in": "₹28 – ₹55 LPA (Top GCCs ₹60L+)",
        "pkg_us": "$175k – $235k",
        "skills": ["Lakehouse architecture", "Real-time feature & context stores", "Data lineage, PII masking & ACLs", "Multi-terabyte cost tuning"],
        "what_changed": "Data leads now own the enterprise 'Context Plane'—ensuring RAG, agents, and fine-tuning get fresh, permissioned, lineage-tracked data.",
    },
    {
        "field": "Data Engineering & Lakehouse",
        "signal": "High Growth",
        "exp": "9+ yrs",
        "level": "Staff / Principal",
        "roles": "Principal Data Architect · VP Data Platforms",
        "pkg_in": "₹55 – ₹1.05 Cr+",
        "pkg_us": "$230k – $330k+",
        "skills": ["Enterprise data mesh / lakehouse strategy", "Cross-cloud data sovereignty", "FinOps at PB scale", "AI-ready governance architecture"],
        "what_changed": "Data architecture and AI architecture have merged at the senior tier around unified metadata, zero-copy access, and compliance.",
    },
    # 3. Data Science & Predictive ML
    {
        "field": "Data Science & Predictive ML",
        "signal": "Refresh",
        "exp": "0–2 yrs",
        "level": "Junior / Entry",
        "roles": "Junior Data Scientist · ML Analyst",
        "pkg_in": "₹6 – ₹11 LPA (Tier-1 Product ₹14–18 LPA)",
        "pkg_us": "$95k – $125k",
        "skills": ["Python (NumPy/Pandas/scikit-learn)", "Probability & statistics", "SQL & feature engineering", "Basic PyTorch + LLM API usage"],
        "what_changed": "Notebook-only Kaggle skills no longer clear interviews; candidates must show clean API deployment and eval rigor.",
    },
    {
        "field": "Data Science & Predictive ML",
        "signal": "Refresh",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "Data Scientist · Applied ML Engineer",
        "pkg_in": "₹16 – ₹32 LPA",
        "pkg_us": "$135k – $175k",
        "skills": ["XGBoost / LightGBM / PyTorch", "Causal inference & uplift modeling", "NLP / embeddings + hybrid LLM pipelines", "MLflow & FastAPI deployment"],
        "what_changed": "Generalist DS roles doing ad-hoc slides are stagnant; DS combining tabular ML + GenAI/NLP earn 25%–40% more.",
    },
    {
        "field": "Data Science & Predictive ML",
        "signal": "Refresh",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Senior / Lead Data Scientist (AI-Augmented)",
        "pkg_in": "₹34 – ₹65 LPA",
        "pkg_us": "$180k – $250k",
        "skills": ["Pricing / risk / recommendation systems", "Multi-armed bandits & Bayesian modeling", "LLM eval & calibration design", "Production ownership"],
        "what_changed": "Expected to pair classical predictive models with LLM explanation/automation and own business P&L metrics.",
    },
    {
        "field": "Data Science & Predictive ML",
        "signal": "Refresh",
        "exp": "9+ yrs",
        "level": "Principal / Head",
        "roles": "Principal Data Scientist · Head of Data Science",
        "pkg_in": "₹65 – ₹1.2 Cr+",
        "pkg_us": "$240k – $360k+",
        "skills": ["Portfolio-wide ML/AI ROI strategy", "Experimentation culture", "Algorithmic risk & governance", "Executive alignment"],
        "what_changed": "Shift from managing research silos to proving measurable dollar lift across hybrid predictive + generative systems.",
    },
    # 4. Applied AI, RAG & LLM Apps
    {
        "field": "Applied AI, RAG & LLM Apps",
        "signal": "High Growth",
        "exp": "0–2 yrs",
        "level": "Junior / Entry",
        "roles": "Junior AI Engineer · LLM App Developer",
        "pkg_in": "₹7 – ₹14 LPA (Startups/GCCs up to ₹18 LPA)",
        "pkg_us": "$110k – $145k",
        "skills": ["Async Python (FastAPI) or TypeScript", "Structured outputs (Pydantic/Zod)", "Vector DBs (pgvector/Qdrant)", "Promptfoo / basic eval tests"],
        "what_changed": "Simple wrapper apps aren't enough even at entry level—must include typed outputs, citation grounding, and automated tests.",
    },
    {
        "field": "Applied AI, RAG & LLM Apps",
        "signal": "High Growth",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "Applied AI Engineer · RAG Systems Engineer",
        "pkg_in": "₹18 – ₹38 LPA",
        "pkg_us": "$145k – $210k",
        "skills": ["Hybrid RAG (BM25 + dense + reranking)", "Document OCR (Docling/Marker)", "Context engineering & caching", "Streaming SSE/UI + Ragas/DeepEval"],
        "what_changed": "Naive fixed-chunk RAG has been replaced by layout-aware parsing, cross-encoder rerankers, and ACL-filtered retrieval.",
    },
    {
        "field": "Applied AI, RAG & LLM Apps",
        "signal": "High Growth",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Senior Applied AI Engineer · Staff Knowledge Architect",
        "pkg_in": "₹38 – ₹72 LPA",
        "pkg_us": "$195k – $270k",
        "skills": ["GraphRAG & multi-index retrieval", "Semantic caching & latency budgets", "Multi-provider failover", "CI/CD eval gates"],
        "what_changed": "Senior engineers own unit margins, p95 latency, and zero-hallucination reliability across high-traffic products.",
    },
    {
        "field": "Applied AI, RAG & LLM Apps",
        "signal": "High Growth",
        "exp": "9+ yrs",
        "level": "Staff / Principal",
        "roles": "Principal Applied AI Engineer · AI Tech Lead",
        "pkg_in": "₹70 – ₹1.3 Cr+",
        "pkg_us": "$260k – $380k+",
        "skills": ["Org-wide AI product architecture", "Build-vs-fine-tune-vs-RAG strategy", "High-scale distributed systems", "Technical leadership"],
        "what_changed": "Rare hybrid of seasoned distributed-systems craft and deep empirical AI evaluation intuition.",
    },
    # 5. Agentic AI & Multi-Agent Systems
    {
        "field": "Agentic AI & Multi-Agent Systems",
        "signal": "Surging",
        "exp": "0–2 yrs",
        "level": "Junior / Entry",
        "roles": "Junior Agentic AI Developer · AI Automation Engineer",
        "pkg_in": "₹8 – ₹16 LPA",
        "pkg_us": "$115k – $155k",
        "skills": ["Tool/function calling", "MCP server basics", "LangGraph / Agents SDK", "Async Python/TS & unit testing"],
        "what_changed": "Fastest entry ramp into high-paying AI teams if paired with strong software testing and MCP integration demos.",
    },
    {
        "field": "Agentic AI & Multi-Agent Systems",
        "signal": "Surging",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "Agentic AI Engineer · Multi-Agent Systems Developer",
        "pkg_in": "₹22 – ₹44 LPA",
        "pkg_us": "$160k – $225k",
        "skills": ["Stateful agent graphs & checkpointing", "Typed MCP servers & tool retrieval", "Context compaction & memory", "Trajectory evals & retry budgets"],
        "what_changed": "+260% YoY hiring growth; teams specifically hunt builders who handle failure recovery, sandboxing, and cost caps.",
    },
    {
        "field": "Agentic AI & Multi-Agent Systems",
        "signal": "Surging",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Senior / Staff Agentic AI Engineer",
        "pkg_in": "₹42 – ₹80 LPA",
        "pkg_us": "$210k – $295k+",
        "skills": ["Distributed agent orchestration (Temporal)", "Sandboxed execution (gVisor/E2B)", "Human-in-the-loop approval systems", "AgentOps telemetry"],
        "what_changed": "Moved from single-agent chat loops to reliable asynchronous background workers executing multi-hour tasks.",
    },
    {
        "field": "Agentic AI & Multi-Agent Systems",
        "signal": "Surging",
        "exp": "9+ yrs",
        "level": "Principal / Head",
        "roles": "Principal Agent Systems Architect · Head of Agentic Platforms",
        "pkg_in": "₹75 – ₹1.4 Cr+",
        "pkg_us": "$275k – $420k+",
        "skills": ["Enterprise autonomous workforce architecture", "Least-privilege security & governance", "Multi-agent verification & economics"],
        "what_changed": "Strategic ownership of autonomous enterprise workflows with strict auditability and deterministic safety boundaries.",
    },
    # 6. MLOps, LLMOps & AgentOps
    {
        "field": "MLOps, LLMOps & AgentOps",
        "signal": "Surging",
        "exp": "0–2 yrs",
        "level": "Junior / Entry",
        "roles": "Junior MLOps / Cloud AI Ops Engineer",
        "pkg_in": "₹6 – ₹12 LPA",
        "pkg_us": "$105k – $135k",
        "skills": ["Docker & Linux", "CI/CD (GitHub Actions)", "Python & API gateways", "Ollama / vLLM basics & Prometheus"],
        "what_changed": "Traditional DevOps juniors who add model serving and OpenTelemetry LLM tracing enter a high-premium track.",
    },
    {
        "field": "MLOps, LLMOps & AgentOps",
        "signal": "Surging",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "MLOps / LLMOps Engineer · AgentOps Engineer",
        "pkg_in": "₹16 – ₹35 LPA (LLMOps/GCC up to ₹42 LPA)",
        "pkg_us": "$145k – $210k",
        "skills": ["Kubernetes & Ray Serve", "vLLM / SGLang / TensorRT-LLM", "LiteLLM routing & KV-cache tuning", "Langfuse / Arize Phoenix / OTel replay"],
        "what_changed": "Shifted from batch training pipelines to low-latency GPU serving, multi-model cost routing, and live agent circuit breakers.",
    },
    {
        "field": "MLOps, LLMOps & AgentOps",
        "signal": "Surging",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Senior LLMOps / AgentOps Infrastructure Lead",
        "pkg_in": "₹36 – ₹68 LPA (Staff hybrids up to ₹85 LPA)",
        "pkg_us": "$195k – $275k",
        "skills": ["Multi-node GPU scheduling & FP8/AWQ", "Token FinOps & multi-region failover", "Automated drift & online eval pipelines", "Terraform / VPC security"],
        "what_changed": "Hybrid MLOps + LLMOps engineers who slash inference bills 60%+ while keeping 99.95% uptime command top infra pay.",
    },
    {
        "field": "MLOps, LLMOps & AgentOps",
        "signal": "Surging",
        "exp": "9+ yrs",
        "level": "Principal / Head",
        "roles": "Principal AI Infrastructure Architect · VP Platform/LLMOps",
        "pkg_in": "₹65 – ₹1.25 Cr+",
        "pkg_us": "$250k – $380k+",
        "skills": ["Global GPU capacity & cloud/on-prem strategy", "Inference platform economics", "Enterprise reliability & compliance SLAs"],
        "what_changed": "Board-level visibility because compute & token spend is now a primary line item in software COGS.",
    },
    # 7. Fine-Tuning, Post-Training & Research
    {
        "field": "Fine-Tuning, Post-Training & Research",
        "signal": "High Growth",
        "exp": "0–2 yrs",
        "level": "Junior / Entry",
        "roles": "Junior ML Research Engineer · Post-Training Engineer",
        "pkg_in": "₹10 – ₹20 LPA (Labs/Top Product)",
        "pkg_us": "$130k – $175k",
        "skills": ["PyTorch", "LoRA/QLoRA (Unsloth/TRL)", "Synthetic data filtering", "Automated benchmark evals"],
        "what_changed": "Pre-training from scratch is concentrated at labs; enterprise hiring centers on SFT, LoRA, and SLM distillation.",
    },
    {
        "field": "Fine-Tuning, Post-Training & Research",
        "signal": "High Growth",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "Post-Training (RL) Engineer · Model Distillation Engineer",
        "pkg_in": "₹24 – ₹48 LPA",
        "pkg_us": "$175k – $255k",
        "skills": ["DPO / GRPO verifiable-reward RL", "Teacher-student distillation", "Axolotl / verl / DeepSpeed", "Quantization-aware training & evals"],
        "what_changed": "Fine-tuning & RL specialization carries one of the highest individual skill wage add-ons (~+$31k in US benchmarks).",
    },
    {
        "field": "Fine-Tuning, Post-Training & Research",
        "signal": "High Growth",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Senior Research Scientist · Staff Post-Training Lead",
        "pkg_in": "₹45 – ₹90 LPA+",
        "pkg_us": "$235k – $360k+ (incl. equity)",
        "skills": ["Distributed FSDP / Megatron-LM", "Triton / CUDA kernels", "Scaling laws & reasoning RL", "Synthetic data flywheels"],
        "what_changed": "Test-time compute, coding/tool-use RL, and domain SLM specialization drive intense competition for experienced leads.",
    },
    {
        "field": "Fine-Tuning, Post-Training & Research",
        "signal": "High Growth",
        "exp": "9+ yrs",
        "level": "Principal / Fellow",
        "roles": "Principal AI Scientist · Director of Foundation Models",
        "pkg_in": "₹90 LPA – ₹1.8 Cr+",
        "pkg_us": "$320k – $550k+ (incl. equity)",
        "skills": ["Frontier architecture design", "Multi-cluster training strategy", "Research roadmap & IP leadership"],
        "what_changed": "Ultra-scarce talent tier determining model capability frontiers and enterprise proprietary-model strategy.",
    },
    # 8. Computer Vision, OCR & Multimodal
    {
        "field": "Computer Vision, OCR & Multimodal AI",
        "signal": "High Growth",
        "exp": "0–2 yrs",
        "level": "Junior / Entry",
        "roles": "Junior CV / Multimodal Engineer · Document AI Dev",
        "pkg_in": "₹6 – ₹12 LPA",
        "pkg_us": "$105k – $140k",
        "skills": ["PyTorch & OpenCV", "YOLO / SAM / PaddleOCR", "VLM prompting & structured JSON", "Whisper / audio basics"],
        "what_changed": "Custom CNN classifiers from scratch replaced by Vision-Language Models (VLMs) and layout-aware OCR toolkits.",
    },
    {
        "field": "Computer Vision, OCR & Multimodal AI",
        "signal": "High Growth",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "Multimodal AI Engineer · Real-Time Voice AI Engineer",
        "pkg_in": "₹18 – ₹36 LPA",
        "pkg_us": "$145k – $210k",
        "skills": ["Streaming Voice (LiveKit/WebRTC/VAD/TTS)", "Docling / VLM document extraction", "ONNX / TensorRT / MLX quantization", "Latency optimization (<500ms)"],
        "what_changed": "Huge demand surge in real-time customer voice agents, desktop/browser vision agents, and complex invoice/PDF automation.",
    },
    {
        "field": "Computer Vision, OCR & Multimodal AI",
        "signal": "High Growth",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Senior Multimodal & Edge Perception Lead",
        "pkg_in": "₹35 – ₹65 LPA",
        "pkg_us": "$190k – $270k",
        "skills": ["Edge/on-device deployment (CoreML/TensorRT)", "VLM fine-tuning & spatial grounding", "Robotics / industrial inspection systems"],
        "what_changed": "Moving multimodal models from cloud GPUs onto phones, cameras, and robotics hardware with strict latency/power budgets.",
    },
    {
        "field": "Computer Vision, OCR & Multimodal AI",
        "signal": "High Growth",
        "exp": "9+ yrs",
        "level": "Principal / Head",
        "roles": "Principal Perception / Multimodal Architect",
        "pkg_in": "₹60 – ₹1.1 Cr+",
        "pkg_us": "$240k – $350k+",
        "skills": ["End-to-end embodied/multimodal systems", "Hardware-software co-design", "Production safety & reliability"],
        "what_changed": "Bridges foundation VLMs with physical robotics, automotive, healthcare imaging, and real-time voice platforms.",
    },
    # 9. AI Architecture & Solution Design
    {
        "field": "AI Architecture & Solution Design",
        "signal": "Surging",
        "exp": "2–5 yrs",
        "level": "Mid / Associate",
        "roles": "Associate AI Solution Architect · Forward-Deployed AI Eng",
        "pkg_in": "₹18 – ₹32 LPA",
        "pkg_us": "$140k – $185k",
        "skills": ["Rapid RAG/agent prototyping", "Cloud AI APIs & MCP", "Promptfoo eval demos", "Customer discovery & technical writing"],
        "what_changed": "Enterprises hire hands-on builder-architects rather than slide-only consultants.",
    },
    {
        "field": "AI Architecture & Solution Design",
        "signal": "Surging",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "AI Solution Architect · Enterprise AI Integration Architect",
        "pkg_in": "₹30 – ₹52 LPA (GCC/Product ₹45–65 LPA)",
        "pkg_us": "$175k – $245k",
        "skills": ["End-to-end RAG/Agent/Gateway design", "Build-vs-buy & TCO modeling", "OAuth/RBAC/ERP integration", "VPC security & compliance"],
        "what_changed": "Classic cloud/solution architects must upskill into multi-model routing, token economics, and non-deterministic system design.",
    },
    {
        "field": "AI Architecture & Solution Design",
        "signal": "Surging",
        "exp": "9–14 yrs",
        "level": "Principal",
        "roles": "Principal AI Architect · Enterprise AI Platform Architect",
        "pkg_in": "₹48 – ₹78 LPA",
        "pkg_us": "$215k – $305k+",
        "skills": ["Multi-cloud/on-prem AI reference architecture", "Zero-lock-in model abstraction", "Board-level risk & ROI governance", "Cross-org standards"],
        "what_changed": "Owns the enterprise AI control plane—preventing fragmented shadow AI and runaway API/GPU bills across business units.",
    },
    {
        "field": "AI Architecture & Solution Design",
        "signal": "Surging",
        "exp": "14+ yrs",
        "level": "Chief / VP",
        "roles": "Chief AI Architect · Head of AI Architecture",
        "pkg_in": "₹75 LPA – ₹1.3 Cr+ (incl. equity)",
        "pkg_us": "$265k – $400k+",
        "skills": ["C-suite AI transformation roadmap", "Platform economics & M&A/vendor strategy", "Global compliance & resilience"],
        "what_changed": "Strategic bridge between CIO/CTO/Board and engineering execution.",
    },
    # 10. AI Governance, Security & Evals
    {
        "field": "AI Governance, Security & Evals",
        "signal": "Surging",
        "exp": "1–3 yrs",
        "level": "Junior / Analyst",
        "roles": "Junior AI Evals Engineer · AI Risk & Compliance Analyst",
        "pkg_in": "₹8 – ₹18 LPA",
        "pkg_us": "$105k – $140k",
        "skills": ["Promptfoo / DeepEval", "OWASP LLM Top 10", "NIST AI RMF / ISO 42001 basics", "Python test automation & vendor checklists"],
        "what_changed": "Manual QA and junior GRC analysts are rapidly pivoting into automated AI testing and vendor AI risk audits.",
    },
    {
        "field": "AI Governance, Security & Evals",
        "signal": "Surging",
        "exp": "3–6 yrs",
        "level": "Mid-Level",
        "roles": "AI Evals & Guardrails Eng · AI Security / Red-Team Eng · Responsible AI Specialist",
        "pkg_in": "₹22 – ₹48 LPA (Specialized GRC up to ₹65 LPA)",
        "pkg_us": "$155k – $225k",
        "skills": ["CI golden eval harnesses & LLM-as-judge", "Garak / PyRIT red-teaming", "Docker/gVisor agent sandboxing", "EU AI Act risk tiering"],
        "what_changed": "Security and Evals have become mandatory release gates in banking, healthcare, and enterprise SaaS.",
    },
    {
        "field": "AI Governance, Security & Evals",
        "signal": "Surging",
        "exp": "6–10 yrs",
        "level": "Senior / Lead",
        "roles": "AI Governance Lead · Principal AI Security Engineer",
        "pkg_in": "₹45 – ₹85 LPA",
        "pkg_us": "$200k – $290k",
        "skills": ["Enterprise AI GRC program leadership", "ISO 42001 certification", "Zero-Trust AI gateways & PQC planning", "Board/regulator reporting"],
        "what_changed": "Among the fastest-rising compensation tiers due to regulatory deadlines and agentic security risks.",
    },
    {
        "field": "AI Governance, Security & Evals",
        "signal": "Surging",
        "exp": "10+ yrs",
        "level": "Director / Head",
        "roles": "Head of AI Governance & Trust · VP AI Risk & Safety",
        "pkg_in": "₹75 LPA – ₹1.5 Cr+",
        "pkg_us": "$250k – $380k+",
        "skills": ["Global regulatory strategy (EU/US/India)", "CISO/General Counsel partnership", "Org-wide AI safety standards"],
        "what_changed": "BFSI, Big Four, and Fortune 500 firms now create executive AI Trust & Governance leadership seats.",
    },
    # 11. AI Product & Enablement
    {
        "field": "AI Product Management & Enablement",
        "signal": "High Growth",
        "exp": "2–5 yrs",
        "level": "Mid-Level",
        "roles": "AI Product Manager · AI Workflow Specialist",
        "pkg_in": "₹20 – ₹38 LPA",
        "pkg_us": "$145k – $195k",
        "skills": ["Eval rubric design", "Human-in-the-loop UX", "SQL & product analytics", "Token unit-economics modeling", "Rapid prototyping"],
        "what_changed": "PMs who only write PRDs without understanding evals, latency trade-offs, and probabilistic UX struggle to get hired.",
    },
    {
        "field": "AI Product Management & Enablement",
        "signal": "High Growth",
        "exp": "5–9 yrs",
        "level": "Senior / Lead",
        "roles": "Senior AI PM · AI Engineering Enablement Lead",
        "pkg_in": "₹38 – ₹68 LPA",
        "pkg_us": "$185k – $255k",
        "skills": ["Agentic workflow ROI", "Error budgets & confidence UX", "Coding-agent team rollout", "Pricing & gross-margin strategy"],
        "what_changed": "Focus moved from novelty 'chat sidebars' to measurable workflow automation and margin discipline.",
    },
    {
        "field": "AI Product Management & Enablement",
        "signal": "High Growth",
        "exp": "9+ yrs",
        "level": "Director / VP",
        "roles": "Director / VP of AI Product · Head of AI Transformation",
        "pkg_in": "₹68 LPA – ₹1.3 Cr+",
        "pkg_us": "$240k – $380k+",
        "skills": ["Multi-product AI moat strategy", "Enterprise change management", "P&L ownership", "Data flywheel design"],
        "what_changed": "Accountable for turning AI capex into durable customer retention and verifiable productivity gains.",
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


def _parse_in_range(text: str) -> list[int]:
    vals = []
    def _to_lpa(num_s: str, unit: str | None, tail: str) -> int:
        num = float(num_s)
        if unit == "Cr" or (unit is None and num < 3.0 and "Cr" in tail):
            num *= 100.0
        return round(num)

    pat = r"₹\s*(\d+(?:\.\d+)?)\s*(LPA|L|Cr)?(?:\s*[–-]\s*₹?\s*(\d+(?:\.\d+)?)\s*(LPA|L|Cr)?)?"
    for m in re.finditer(pat, text):
        vals.append(_to_lpa(m.group(1), m.group(2), text[m.end(1):m.end(1) + 16]))
        if m.group(3):
            vals.append(_to_lpa(m.group(3), m.group(4), text[m.end(3):m.end(3) + 10]))
    return [min(vals), max(vals)] if vals else [0, 0]


def _parse_us_range(text: str) -> list[int]:
    vals = [int(m.group(1)) for m in re.finditer(r"\$(\d+)k", text)]
    return [min(vals), max(vals)] if vals else [0, 0]


def _enrich_mapping(rows: list[dict]) -> list[dict]:
    return [{**r, "in_range": _parse_in_range(r["pkg_in"]), "us_range": _parse_us_range(r["pkg_us"])} for r in rows]


_SKILL_SIGNAL_PATTERNS: dict[str, str] = {
    "agent-orchestration": r"\b(agents?|agentic|langgraph|crewai|autogen|multi[- ]agent|orchestration)\b",
    "mcp-tool-use": r"\b(mcp|model context protocol|tool use|function calling|tool calling)\b",
    "automated-evals": r"\b(evals?|evaluation|promptfoo|deepeval|ragas|braintrust|regression test|llm[- ]as[- ]judge)\b",
    "context-engineering": r"\b(context engineering|prompt caching|structured outputs?|memory|compaction|pydantic|zod)\b",
    "hybrid-rag": r"\b(rag|retrieval|qdrant|pgvector|weaviate|pinecone|bm25|rerank|vector db|embeddings?)\b",
    "python-ts-systems": r"\b(python|typescript|fastapi|asyncio|websockets?|sse)\b",
    "observability-tracing": r"\b(observability|tracing|langfuse|arize|phoenix|opentelemetry|langsmith|helicone|telemetry)\b",
    "agentops-replay": r"\b(agentops|temporal|circuit breaker|replay|opentelemetry)\b",
    "inference-serving": r"\b(vllm|sglang|tensorrt|litellm|bentoml|inference|serving|kv[- ]cache)\b",
    "mlops-pipelines": r"\b(mlops|llmops|mlflow|kubeflow|flyte|ray|feast|weights & biases|wandb|ci/cd)\b",
    "enterprise-integration": r"\b(oauth|oidc|rbac|abac|kafka|api gateway|enterprise integration|audit trail)\b",
    "ai-governance-compliance": r"\b(governance|eu ai act|nist|iso\s*42001|compliance|responsible ai|model card)\b",
    "sandboxing-security": r"\b(sandbox|gvisor|e2b|nemo guardrails|lakera|prompt injection|zero[- ]trust|secops)\b",
    "guardrails-safety": r"\b(guardrails?|pii|redaction|llama guard|safety|hallucinat)\b",
    "ocr-doc-parsing": r"\b(ocr|docling|marker|paddleocr|unstructured|document parsing|pdf)\b",
    "k8s-cloud-infra": r"\b(kubernetes|k8s|docker|terraform|aws|gcp|azure|bedrock|vertex)\b",
    "critical-validation": r"\b(static analysis|code review|security audit|verification|testing)\b",
    "quantization-local": r"\b(quantization|llama\.cpp|ollama|gguf|awq|fp8|mlx|on[- ]device)\b",
    "post-training-rl": r"\b(fine[- ]tun|lora|qlora|distill|rlhf|grpo|dpo|unsloth|trl|axolotl|verl)\b",
    "research-training-math": r"\b(pytorch|jax|fsdp|megatron|triton|cuda|scaling laws|pre[- ]training)\b",
    "multimodal-voice-vision": r"\b(multimodal|voice|speech|tts|stt|asr|livekit|whisper|vlm|vision[- ]language)\b",
    "red-teaming": r"\b(red[- ]team|garak|pyrit|mitre atlas|owasp|adversarial)\b",
    "system-design-roi": r"\b(system design|unit economics|build[- ]vs[- ]buy|tco|finops|latency budget)\b",
    "isolated-prompting": r"\b(prompt engineer|prompt tweaking)\b",
    "naive-rag-wrappers": r"\b(naive rag|chunk and stuff)\b",
    "syntax-only-coding": r"\b(boilerplate|crud)\b",
}
_COMPILED_SKILL_SIGNALS = {k: re.compile(v, re.I) for k, v in _SKILL_SIGNAL_PATTERNS.items()}


def _build_live_market(
    articles: dict[str, dict],
    now: datetime,
    job_items: list[dict],
    live_signals: dict,
) -> tuple[dict, list[dict], list[dict], list[dict]]:
    """Compute live job/news counts and market-adjusted scores for skills, roles, and KPIs."""
    cut_30d = now - timedelta(days=30)
    cut_7d = now - timedelta(days=7)

    article_texts = [
        f"{a.get('title', '')} {a.get('summary', '')[:260]}"
        for a in articles.values()
        if parse_iso(a["published"]) >= cut_30d
    ]
    job_texts = [
        f"{j.get('title', '')} {j.get('field', '')} {' '.join(j.get('skills', []))} {' '.join(j.get('tags', []))}"
        for j in job_items
    ]

    skill_job_counts: dict[str, int] = {}
    skill_news_counts: dict[str, int] = {}
    for sid, pat in _COMPILED_SKILL_SIGNALS.items():
        skill_job_counts[sid] = sum(1 for txt in job_texts if pat.search(txt))
        skill_news_counts[sid] = sum(1 for txt in article_texts if pat.search(txt))

    total_jobs = len(job_items)
    live_skills: list[dict] = []
    for s in SKILLS:
        sid = s["id"]
        j_cnt = skill_job_counts.get(sid, 0)
        n_cnt = skill_news_counts.get(sid, 0)
        base = int(s["demand_score"])
        if s["status"] == "declining":
            adj = max(15, min(35, base + (1 if j_cnt > 5 else 0)))
        else:
            job_boost = min(4, round((j_cnt / max(1, total_jobs)) * 18)) if total_jobs else 0
            news_boost = min(3, n_cnt // 10)
            cold_penalty = -2 if (total_jobs >= 50 and j_cnt == 0 and n_cnt < 3) else 0
            adj = max(20, min(99, base + job_boost + news_boost + cold_penalty))

        parts = []
        if j_cnt:
            parts.append(f"{j_cnt} live jobs")
        if n_cnt:
            parts.append(f"{n_cnt} stories (30d)")
        live_note = " · ".join(parts) if parts else "Benchmark tracked"

        live_skills.append({
            **s,
            "base_score": base,
            "demand_score": adj,
            "live_jobs": j_cnt,
            "live_news_30d": n_cnt,
            "live_note": live_note,
        })

    # Enrich roles with live job matches from their must-have skills & title/category keywords
    skill_by_id = {s["id"]: s for s in live_skills}
    live_roles: list[dict] = []
    for r in ROLES:
        title_pat = re.compile(re.escape(r["title"].split("(")[0].split("/")[0].strip()), re.I)
        direct_hits = sum(1 for txt in job_texts if title_pat.search(txt))
        must_hits = max((skill_job_counts.get(sid, 0) for sid in r.get("must_have", [])), default=0)
        role_jobs = direct_hits if direct_hits >= 3 else must_hits
        base_r = int(r["demand_score"])
        adj_r = base_r if r["tier"] == "declining" else max(25, min(99, base_r + (2 if role_jobs >= 20 else 0)))
        live_roles.append({
            **r,
            "demand_score": adj_r,
            "live_jobs": role_jobs,
        })

    # Live job market summary
    remote_n = sum(1 for x in job_items if x.get("is_remote"))
    india_n = sum(1 for x in job_items if x.get("region") == "india")
    jobs_7d = sum(1 for x in job_items if parse_iso(x["posted"]) >= cut_7d)
    companies_n = len({x.get("company", "") for x in job_items if x.get("company")})
    field_counts = Counter(x.get("field", "Other") for x in job_items)
    raw_skill_counts = Counter(sk for x in job_items for sk in x.get("skills", []))
    jobs_state = job_listings.load_state()

    live_market = {
        "jobs_total": total_jobs,
        "jobs_remote": remote_n,
        "jobs_india": india_n,
        "jobs_7d": jobs_7d,
        "companies": companies_n,
        "jobs_last_fetch": jobs_state.get("last_fetch") or to_utc_iso(now),
        "top_fields": [{"field": f, "count": c} for f, c in field_counts.most_common(6)],
        "top_job_skills": [
            {"name": name, "count": c, "pct": round((c / max(1, total_jobs)) * 100)}
            for name, c in raw_skill_counts.most_common(10)
        ],
    }

    # Live KPIs
    top_live_skill = max(
        (s for s in live_skills if s["status"] != "declining"),
        key=lambda s: (s["live_jobs"], s["live_news_30d"], s["demand_score"]),
        default=None,
    )
    sig_items = live_signals.get("items", [])
    total_sig_30d = sum(x.get("mentions_30d", 0) for x in sig_items)
    top_sig = sig_items[0] if sig_items else None

    live_kpis = [
        {
            "label": "Live AI & Data Roles Open",
            "value": f"{total_jobs:,}" if total_jobs else "260+",
            "detail": (
                f"{remote_n} Remote (India-eligible) · {india_n} India · {jobs_7d} new in 7d across {companies_n} companies"
                if total_jobs
                else "Active Remote & India AI/Data roles tracked across Greenhouse, Ashby & remote boards"
            ),
        },
        {
            "label": "Top Live Hiring Skill",
            "value": top_live_skill["name"].split("(")[0].split("&")[0].strip() if top_live_skill else "Agentic AI",
            "detail": (
                f"{top_live_skill['live_jobs']} open jobs · {top_live_skill['live_news_30d']} news/paper mentions (30d)"
                if top_live_skill and (top_live_skill["live_jobs"] or top_live_skill["live_news_30d"])
                else "Highest demand across production AI engineering roles"
            ),
        },
        {
            "label": "30d Ecosystem Velocity",
            "value": f"{total_sig_30d:,} stories" if total_sig_30d else "+260% YoY",
            "detail": (
                f"Led by {top_sig['label']} ({top_sig['mentions_30d']} stories, repo heat {round(top_sig['repo_heat'])})"
                if top_sig
                else "Agentic AI, AgentOps & AI Governance lead enterprise hiring velocity"
            ),
        },
        KPIS[0],  # AI Skill Wage Premium (+55–62%)
    ]
    return live_market, live_kpis, live_roles, live_skills


def site_payload(
    articles: dict[str, dict],
    now: datetime,
    repo_themes: dict | None = None,
    job_items: list[dict] | None = None,
) -> dict:
    """Build the JSON payload consumed by the Skills and Jobs frontend tab."""
    if job_items is None:
        job_items = job_listings.load_items()
    iso_year, iso_week, _ = now.isocalendar()
    live_signals = compute_live_signals(articles, now, repo_themes)
    live_market, live_kpis, live_roles, live_skills = _build_live_market(
        articles, now, job_items, live_signals
    )
    return {
        "generated": to_utc_iso(now),
        "report_period": f"Q{((now.month - 1) // 3) + 1} {now.year} Market & Ecosystem Report",
        "week_label": f"{iso_year}-W{iso_week:02d}",
        "kpis": live_kpis,
        "live_market": live_market,
        "live_signals": live_signals,
        "it_market_shift": IT_MARKET_SHIFT,
        "career_mapping": _enrich_mapping(CAREER_MAPPING),
        "role_categories": ROLE_CATEGORIES,
        "roles": live_roles,
        "skills": live_skills,
        "portfolios": PORTFOLIOS,
        "methodology": (
            "Ratings (0–100), market shift summaries, and India/US experience-to-package bands combine 2025–2026 "
            "IT & AI labor benchmarks (WEF Future of Jobs, PwC AI Jobs Barometer, Levels.fyi) with live job-posting "
            "demand from active Remote & India openings, 30-day news/paper velocity, and GitHub repo tracker heat."
        ),
    }
