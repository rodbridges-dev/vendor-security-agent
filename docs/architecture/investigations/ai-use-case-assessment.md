# AI Use-Case Assessment

## 1. Purpose

The AI Use-Case Assessment evaluates a proposed organizational use of artificial intelligence to identify risks, governance concerns, and necessary safeguards.

The investigation analyzes how an organization intends to use AI, what information and systems are involved, who may be affected, and how much autonomy the AI system has.

The objective is to produce a structured assessment that helps an organization understand the risks associated with introducing a particular AI use case.

This is the second investigation in the AI Investigation Platform.

## 2. Intake Approach

### Structured submission

The investigation uses a structured submission containing factual information about the proposed AI use case.

The submitter provides information they reasonably know about the proposed system and its intended operation.

The submitter is not expected to determine risk levels, evaluate regulatory compliance, or make governance decisions. The assessment performs that analysis.

The submission contains six categories:

1. Business purpose
2. AI functionality
3. Data
4. Users and affected parties
5. Autonomy and oversight
6. Integrations

The submission is validated using Pydantic before the assessment service is invoked.

Conversational intake and customer-facing website functionality are deferred.

## 3. Input Categories

The structured submission uses the following models:

### 3.1 Business Purpose

- Use-case name
- Business purpose
- Expected benefit (optional)

### 3.2 AI Functionality

- AI capabilities
- Input sources
- Output description

### 3.3 Data

- Data categories
- Data sensitivity
- Data sources
- Data retention (optional)

### 3.4 Users and Affected Parties

- Direct users
- Affected parties

### 3.5 Autonomy and Oversight

- Decision authority
- Human oversight
- Whether human approval is required
- Autonomous actions

### 3.6 Integrations

- Connected systems
- Access permissions
- External actions

## 4. Assessment Scope

The assessment evaluates the submitted information to identify potential risks, governance concerns, and appropriate safeguards.

The assessment considers the following risk categories:

- Privacy
- Security
- Operational
- Human oversight
- AI reliability
- Governance

For each identified finding, the assessment provides a description, severity, confidence level, supporting information, and recommendation.

The assessment also produces an overall risk classification, identifies governance gaps, provides recommendations, and makes an advisory approval recommendation.

The assessment must distinguish reported claims from established facts. Missing information must not automatically be treated as proof that a control does not exist.

Autonomous decision-making is not inherently unacceptable. The assessment should consider the consequences of decisions and the effectiveness of safeguards, oversight, and accountability.

The organization retains final approval authority.

## 5. Assessment Output

The assessment produces a structured `AIUseCaseAssessment` Pydantic model.

The output contains:

- Executive summary
- Use-case description
- Overall risk
- Individual risk findings
- Governance gaps
- Recommendations
- Approval recommendation

Each risk finding contains:

- Title
- Risk category
- Description
- Severity
- Finding confidence
- Supporting information
- Recommendation

Risk categories:

- Privacy
- Security
- Operational
- Human oversight
- AI reliability
- Governance

Risk severity:

- Low
- Medium
- High
- Critical

Finding confidence:

- Low
- Medium
- High

Approval recommendations:

- Approve
- Approve with conditions
- Do not approve

The approval recommendation is advisory. The organization retains final approval authority.

## 6. Architecture and Workflow

### Architecture

This investigation uses a straightforward Python service with an LLM-backed structured-output model.

It does not use a LangGraph agent.

This is an intentional architectural decision. The investigation receives structured input, performs an assessment, and returns structured output. It does not require autonomous reasoning loops, tool selection, or multi-step agent execution.

### Technology

- FastAPI — API endpoint
- Pydantic — input validation and structured output
- LangChain — model integration and structured output
- OpenAI — assessment model
- Python service — assessment logic

### Request flow

1. FastAPI receives the submission.
2. Pydantic validates the input.
3. FastAPI obtains the assessment service through dependency injection.
4. The service serializes the submission and sends it to the LLM.
5. The LLM returns structured assessment output.
6. LangChain produces the `AIUseCaseAssessment` model.
7. FastAPI serializes the result into the HTTP response.

The assessment service is initialized through a cached dependency factory.

## 7. Error Handling

The implementation uses three levels of error handling.

### Input validation

FastAPI and Pydantic handle invalid submissions and return HTTP 422 responses.

### Model provider errors

The API endpoint catches OpenAI `APIError` and LangChain `OutputParserException` exceptions and returns HTTP 503.

### Unexpected errors

A global FastAPI exception handler logs unexpected application errors and returns HTTP 500.

The assessment service allows exceptions to propagate rather than introducing a separate error-handling layer.

## 8. Eric Integration

Eric is not required for this investigation's current implementation.

The assessment calls the OpenAI model directly because it does not access organizational resources through tools, MCP, or internal RAG services.

This is consistent with Eric's governance architecture.

Eric governs organizational resource access by customer agents and workflows. It does not need to govern every direct model invocation made by an application.

If this investigation later requires access to organizational resources, those resource interactions can be evaluated for Eric governance.

## 9. Current Design Decisions

The following decisions have been established:

- The initial intake mechanism is a structured submission.
- The submission contains six information categories.
- Pydantic validates the input.
- The assessment uses a Python service rather than a LangGraph agent.
- The LLM produces structured output using the `AIUseCaseAssessment` schema.
- Risk severity and finding confidence are separate concepts.
- Missing information is not automatically proof of a control deficiency.
- Autonomous decisions are not inherently unacceptable.
- Approval recommendations are advisory.
- The organization retains final approval authority.
- The investigation does not require Eric integration in its current form.
- The service calls OpenAI directly.

## 10. Testing and Verification

The implementation has been manually verified through the FastAPI Swagger documentation interface.

Verification included:

- Successful submission of multiple AI use cases.
- Successful OpenAI model invocation.
- Structured assessment responses.
- Review of risk findings and approval recommendations.
- Invalid submission returning HTTP 422 through FastAPI/Pydantic validation.
- Ruff checks passing.
- Pyright checks passing with zero errors, warnings, or information messages.

The implementation has not yet established a dedicated automated pytest endpoint test suite.

Provider failure handling has been implemented but has not been deliberately exercised through a failure test.

## 11. Implementation Status

**Status: Initial implementation complete.**

The structured submission, assessment output, Python service, FastAPI endpoint, dependency configuration, and initial error handling are implemented.

The endpoint has been manually tested through Swagger.

The investigation demonstrates a practical structured LLM-backed service without requiring an agent architecture.

Further improvements can be considered as the platform evolves, but the initial investigation is complete.