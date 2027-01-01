# Vendor Security Assessment

## 1. Purpose

The Vendor Security Assessment evaluates a vendor's security posture against an organization's security requirements using available evidence.

The investigation uses an AI agent to retrieve relevant information, analyze the evidence, identify findings, and produce a structured assessment.

It is the first investigation implemented in the AI Investigation Platform and demonstrates the platform's ability to combine:

- Retrieval-augmented generation (RAG)
- Agent-based workflows
- Tool execution
- Structured AI output
- External AI governance and authorization through Eric

## 2. Investigation Scope

The investigation evaluates vendor security controls using two distinct evidence sources.

### Vendor security evidence

Documentation supplied by or about the vendor, including examples such as:

- SOC 2 reports
- Security policies
- Compliance documentation
- Other security-related documentation

### Company security requirements

The organization's own security policies and requirements that define the standards against which the vendor is evaluated.

These two sources are both necessary. Vendor evidence establishes what the vendor demonstrates or claims, while company requirements establish what the organization expects.

The investigation must not treat one source as a substitute for the other.

## 3. Architecture

The investigation uses a dedicated agent implementation:

`app/agents/vendor_security_assessment.py`

The `VendorSecurityAssessmentAgent` encapsulates the investigation-specific workflow and behavior.

The shared LangGraph agent factory is located in:

`app/agents/langgraph_agent.py`

The factory provides a common entry point for creating and executing investigation agents while allowing individual investigations to maintain their own workflows.

The investigation uses the platform's shared infrastructure where appropriate, while keeping its evidence retrieval, assessment logic, and workflow specific to vendor security.

## 4. Investigation Workflow

The current workflow consists of the following stages:

1. **Capability discovery:** Ask Eric which capabilities this department may use, and offer only those to the model.
2. **Model execution:** Ask the model to determine which evidence retrieval capabilities are needed.
3. **Tool authorization:** Authorize each requested capability through Eric immediately before execution.
4. **Evidence retrieval:** Retrieve vendor security documentation and company security requirements.
5. **Recovery handling:** If a capability is denied, allow the configured recovery opportunity where applicable.
6. **Evidence check:** Stop without a report unless both required searches succeeded.
7. **Assessment generation:** Analyze the available evidence and produce a structured assessment.

The workflow uses LangGraph to manage state, execution, routing, and conditional transitions.

## 5. Eric Integration

Eric acts as the governance and authorization layer between the investigation agent and its capabilities.

The investigation does not independently decide whether a capability is permitted.

Eric authorization is required for every tool execution, including attempts to use alternative capabilities during recovery.

The current required capabilities are:

- `search_vendor_documents`
- `search_company_requirements`

Eric checks permission again on every call, immediately before the tool runs. Access removed in the middle of a run is therefore caught.

A capability denial must not be bypassed by directly executing a tool or substituting an unauthorized alternative.

## 6. Assessment Output

The investigation produces a structured assessment containing:

- An overall summary
- Findings
- Evidence supporting each finding
- Finding status
- Risk explanations
- Recommendations

The current finding statuses include:

- **Supported:** Available evidence establishes the relevant requirement or control.
- **Not supported:** Available evidence contradicts the requirement or indicates that the control is absent.
- **Cannot be determined:** Available evidence is insufficient to establish whether the requirement is met.

The assessment instructions distinguish between evidence that supports a control, evidence that contradicts it, and insufficient evidence.

The model must not invent evidence or treat an absence of information as proof that a control is absent.

## 7. Recovery and Evidence Sufficiency

### Current implementation

The recovery loop permits one recovery attempt after an Eric capability denial.

The agent records denied capabilities and recovery attempts in its investigation state. It can provide the model with a denial response and an opportunity to consider another authorized approach.

The current implementation has a known limitation: a denial followed by a successful tool call can still result in the investigation being blocked.

This is an accepted limitation for the current implementation.

### Evidence requirements

The investigation requires two distinct evidence sources:

1. Vendor security evidence.
2. Company security requirements.

Successfully retrieving one source does not establish that the other source has been retrieved.

The code checks this, not the model: without one successful search of each source, the investigation ends as blocked and no report is written.

Even so, successful tool execution alone does not establish that the investigation has sufficient evidence to produce a defensible assessment.

### Future improvements

- Improve recovery handling so the agent can distinguish a resolved denial from an unresolved denial.
- Explore how to evaluate evidence relevance and sufficiency without relying solely on the model's judgment.
- Permit recovery only through genuinely suitable, Eric-authorized alternative capabilities.

### Architectural constraints

- Eric authorization must remain mandatory immediately before every tool execution.
- Alternative capabilities must be appropriate for the evidence requirement they are intended to satisfy.
- Successful tool execution must not be treated as proof of evidence sufficiency.
- Missing evidence must be represented honestly in the assessment rather than replaced with assumptions.

## 8. Limits and Failures

- The agent gets at most 10 tool calls per run.
- An exact repeat of a call that already succeeded is skipped.
- If Eric can't be reached, a tool call is tried up to three times, and capability discovery twice. Timeouts on a tool call are not retried, because the tool may already have run.
- The recovery and evidence-sufficiency limitations described above remain outstanding work.

## 9. Future Considerations

Potential future improvements include:

- More robust evidence-sufficiency evaluation.
- Better handling of partially successful recovery attempts.
- Reusable evidence validation mechanisms across investigations, where appropriate.
- Further separation of shared platform behavior from investigation-specific behavior.

These are future considerations, not requirements for the current implementation.