# AI Investigation Platform

## 1. Purpose

The AI Investigation Platform is a demonstration and development platform for building AI-powered investigations using modern AI engineering architecture.

The platform demonstrates how AI agents can retrieve and analyze information, execute governed capabilities, coordinate workflows, and produce structured investigation results.

It integrates with Eric, a centralized AI governance platform, to demonstrate runtime authorization and policy enforcement.

The platform serves two purposes:

1. Demonstrate modern AI engineering capabilities through practical investigation workflows.
2. Demonstrate how Eric governs AI applications and their access to models, tools, capabilities, and organizational resources.

The platform is designed to support multiple investigation types while reusing shared infrastructure and maintaining investigation-specific logic where appropriate.

## 2. Core Architecture Principles

### 2.1 Investigation-specific agents

Each investigation has its own agent implementation and workflow.

Different investigations have different objectives, inputs, evidence requirements, analysis criteria, and outputs.

They should not be forced into one generic agent simply because they share infrastructure.

### 2.2 Shared platform infrastructure

Common functionality should be implemented once and reused where appropriate.

Examples include:

- Investigation execution and lifecycle management.
- Agent construction and execution infrastructure.
- Database access.
- Document retrieval infrastructure.
- Eric integration.
- Shared models and schemas.
- Logging and observability.

Investigation-specific behavior belongs in the corresponding investigation implementation.

### 2.3 Eric as the governance layer

Eric sits between applications or agents and governed AI capabilities.

The investigation platform must not bypass Eric when executing governed capabilities.

Eric remains responsible for authorization and policy enforcement at runtime.

### 2.4 Evidence-based conclusions

Investigations should produce conclusions grounded in available evidence.

The platform must distinguish between:

- Evidence that supports a conclusion.
- Evidence that contradicts a conclusion.
- Insufficient evidence to reach a conclusion.

Successful tool execution does not automatically establish evidence sufficiency.

### 2.5 Structured outputs

Investigations should produce predictable, structured results rather than relying exclusively on free-form model responses.

This allows investigation results to be consumed by applications, stored, displayed, and evaluated consistently.

## 3. Technology Stack

The current platform uses the following technologies:

| Area | Technology |
|---|---|
| Backend | Python 3.12 |
| API | FastAPI |
| ASGI server | Uvicorn |
| Dependency management | uv |
| Agent workflows | LangGraph |
| Database | PostgreSQL |
| Vector search | pgvector |
| Local database development | Docker |
| AI models | OpenAI, through LangChain |
| Hosting | Google Cloud Run |
| AI governance | Eric |

The production database is PostgreSQL on Neon.

Locally, Docker Compose runs the API, the MCP server and the database. In production, the API and the MCP server run on Cloud Run.

## 4. High-Level Architecture

The platform consists of several cooperating layers.

### 4.1 API layer

FastAPI provides the external interface for submitting and executing investigations.

The API is responsible for:

- Receiving investigation requests.
- Validating request data.
- Initiating the appropriate investigation.
- Returning structured results.
- Translating application errors into appropriate HTTP responses.

### 4.2 Investigation layer

The investigation layer contains the individual investigation implementations.

Each investigation owns its specific:

- Agent behavior.
- Workflow.
- Input requirements.
- Evidence requirements.
- Analysis instructions.
- Output structure.

Current investigations:

1. Vendor Security Assessment.
2. AI Use-Case Assessment.

Future investigation types may include:

- Security and Risk Investigation.
- Document and Evidence Analysis.

### 4.3 Agent and workflow layer

LangGraph manages agent execution and workflow state.

The platform uses a shared agent factory where appropriate, while individual investigations define their own nodes, transitions, routing, and execution behavior.

This allows investigations to share infrastructure without forcing them to share identical workflows.

### 4.4 Capability and tool layer

Agents interact with external systems and platform resources through capabilities and tools.

Capabilities represent governed operations that an agent can request.

Tools implement the actual operations associated with those capabilities.

The investigation agent should not directly bypass the governed execution path.

### 4.5 Eric governance layer

Eric authorizes governed capability execution.

The platform requests authorization from Eric before executing each governed tool.

Eric evaluates the request according to the applicable organizational policies and restrictions.

An earlier authorization decision must not be treated as permanent permission. Authorization is required immediately before each execution.

### 4.6 Data and retrieval layer

PostgreSQL provides persistent storage.

pgvector supports vector-based document retrieval.

The platform supports retrieval of relevant documents and evidence for investigation workflows.

The exact division between shared retrieval infrastructure and investigation-specific retrieval behavior will evolve as additional investigations are implemented.

## 5. Investigation Lifecycle

The general investigation lifecycle is:

1. Receive an investigation request.
2. Validate the input.
3. Identify the appropriate investigation implementation.
4. Initialize the investigation and its state.
5. Execute the investigation workflow.
6. Retrieve relevant evidence through governed capabilities.
7. Analyze the available information.
8. Generate a structured assessment.
9. Return the result.

Not every investigation will follow identical internal steps. The lifecycle describes the shared conceptual process, not a requirement that every investigation use the same LangGraph structure.

## 6. Eric Integration and Authorization

Eric is a central architectural component rather than an optional add-on.

The investigation platform delegates capability authorization to Eric.

Important requirements:

- Every governed tool execution must be authorized by Eric.
- Authorization must occur immediately before execution.
- Denied capabilities must not be executed.
- Recovery must not bypass Eric authorization.
- Alternative capabilities must also be authorized.
- Investigation agents must respect the applicable client, department, and policy restrictions.

Eric is the authoritative enforcement layer.

The agent first asks Eric which capabilities its department may use. That list is advisory only; Eric must still authorize every execution.

## 7. Evidence and Assessment Architecture

Evidence retrieval and assessment generation are related but distinct responsibilities.

Retrieving evidence does not automatically mean the evidence is relevant, complete, or sufficient.

Investigations must understand their own evidence requirements.

For example, the Vendor Security Assessment requires both vendor security evidence and company security requirements. One cannot substitute for the other.

The platform should support investigation-specific evidence requirements while exploring reusable mechanisms for:

- Tracking retrieved evidence.
- Identifying missing evidence sources.
- Establishing relationships between findings and supporting evidence.
- Evaluating relevance and sufficiency.
- Representing uncertainty in assessment results.

The Vendor Security Assessment checks in code that both sources were retrieved. A general evidence-sufficiency framework remains future work.

## 8. Data Storage

PostgreSQL is the primary relational database.

pgvector provides vector storage and similarity search for retrieval-based workflows.

The local development database runs in Docker, using persistent volumes.

Production uses Neon.

Database migrations are managed through Alembic.

The platform should keep investigation data, document metadata, and retrieval-related data organized so that multiple investigation types can share infrastructure without creating unnecessary coupling.

The detailed database schema and data ownership boundaries will be documented as the platform evolves.

## 9. Project Organization

The application should organize shared infrastructure separately from investigation-specific implementations.

The current important agent files include:

- `app/agents/langgraph_agent.py` — shared LangGraph agent factory.
- `app/agents/vendor_security_assessment.py` — Vendor Security Assessment implementation.

As additional investigations are implemented, they should follow the same organizational principle.

The exact package structure may evolve as shared services and additional investigation types are introduced.

## 10. Current Investigations

### 10.1 Vendor Security Assessment

**Status: End-to-end implementation working.**

Evaluates vendor security posture against company security requirements.

Demonstrates:

- Document retrieval.
- Multiple evidence sources.
- Eric capability authorization.
- LangGraph agent execution.
- Structured assessment generation.
- Recovery handling.
- Limits on tool calls, retries and repeated calls.

Known limitations and future improvements are documented in:

`docs/architecture/investigations/vendor-security-assessment.md`

### 10.2 AI Use-Case Assessment

**Status: Initial implementation complete.**

Evaluates proposed organizational uses of AI to identify risks, governance concerns, and recommended safeguards.

The initial implementation uses a structured submission rather than conversational intake.

The submitter provides factual information; the investigation derives risk classifications and recommendations.

Design decisions and outstanding questions are documented in:

`docs/architecture/investigations/ai-use-case-assessment.md`

## 11. Future Architecture Considerations

The following are potential future improvements, not commitments to immediate implementation.

### Shared investigation capabilities

Identify common functionality across investigations and extract it into shared services where doing so reduces duplication without compromising investigation-specific behavior.

### Evidence sufficiency

Develop reusable mechanisms to determine whether an investigation has obtained the evidence required to support its conclusions.

### Observability

Improve visibility into:

- Agent execution.
- Workflow transitions.
- Model calls.
- Capability requests.
- Eric authorization decisions.
- Tool execution.
- Evidence retrieval.
- Assessment generation.
- Failures and recovery attempts.

### Additional investigation types

Expand the platform with additional investigation workflows that demonstrate the reuse of shared infrastructure and the flexibility of the architecture.

## 12. Architectural Decision Principles

When making future architecture decisions:

1. Keep investigation-specific logic within the appropriate investigation.
2. Extract shared functionality when multiple investigations genuinely need it.
3. Keep Eric authorization mandatory for governed capability execution.
4. Do not confuse capability authorization with evidence sufficiency.
5. Preserve evidence traceability and represent uncertainty honestly.
6. Prefer structured inputs and outputs where predictable contracts are useful.
7. Avoid building production UI and CRUD functionality when it does not advance the platform's AI engineering objectives.
8. Introduce complexity when a real requirement justifies it, rather than anticipating every possible future need.