import logging

logger = logging.getLogger(__name__)

import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import END, MessagesState, StateGraph
from pydantic import BaseModel, create_model

from app.clients.eric import (
    EricAPIError,
    EricInvalidResponseError,
    EricUnavailableError,
)
from app.models.assessment import VendorSecurityAssessment
from app.models.investigation import Investigation

REQUIRED_EVIDENCE = {
    "company requirements": "search_company_requirements",
    "vendor evidence": "search_vendor_documents",
}

class InvestigationState(MessagesState):
    investigation_id: str
    investigation: Investigation | None
    assessment: VendorSecurityAssessment | None
    blocked: bool
    blocking_reason: str | None
    denied_capabilities: list[str]
    successful_tools: list[str]
    completed_calls: list[tuple]
    recovery_attempts: int
    tool_attempts: int
    available_capabilities: list[dict]
    error: str | None
    error_type: str | None



class VendorSecurityAssessmentAgent:
    def __init__(
        self,
        investigation_service,
        eric_client,
        model,
        assessment_model,
    ):
        self.investigation_service = investigation_service
        self.eric_client = eric_client
        self.model = model
        self.assessment_model = assessment_model
        self.MAX_RECOVERY_ATTEMPTS = 1
        self.MAX_TOOL_ATTEMPTS = 10
        self.graph = self._build_graph()

    def _load_investigation(self, state: InvestigationState):
        investigation_id = state["investigation_id"]

        if not investigation_id or not investigation_id.strip():
            raise ValueError("Investigation ID is required")

        investigation = self.investigation_service.get_investigation(investigation_id)

        return {"investigation": investigation}

    def _get_available_capabilities(self, state: InvestigationState):
        try:
            capabilities = self._get_capabilities_with_retry()

            logger.info("Retrieved %d available capabilities", len(capabilities))

            return {"available_capabilities": capabilities}

        except EricUnavailableError as exc:
            return {
                "error": str(exc),
                "error_type": "EricUnavailableError",
            }

        except EricAPIError as exc:
            return {
                "error": str(exc),
                "error_type": "EricAPIError",
            }

        except EricInvalidResponseError as exc:
            return {
                "error": str(exc),
                "error_type": "EricInvalidResponseError",
            }

    def _build_args_model(self, capability: dict) -> type[BaseModel]:
        schema = capability["approved_input_schema"]
        properties = schema["properties"]
        required_fields = schema.get("required", [])

        fields = {}

        TYPE_MAPPING = {
            "string": str,
            "integer": int,
            "number": float,
            "boolean": bool,
            "object": dict,
            "array": list,
        }

        for field_name, field_schema in properties.items():
            python_type = TYPE_MAPPING[field_schema["type"]]

            if field_name in required_fields:
                default = ...
            else:
                default = field_schema.get("default", None)

            fields[field_name] = (python_type, default)

        return create_model("CapabilityArgs", **fields)

    def _placeholder_tool(self, **kwargs):
        raise RuntimeError("Tools must be executed through the Eric runtime.")

    def _build_tools(self, capabilities: list[dict]) -> list[StructuredTool]:
        tools = []

        for capability in capabilities:
            args_model = self._build_args_model(capability)
            tool = StructuredTool(
                name=capability["name"],
                description=capability.get("description") or "",
                args_schema=args_model,
                func=self._placeholder_tool,
            )

            tools.append(tool)

        return tools

    def _call_model(self, state: InvestigationState):

        investigation = state["investigation"]
        if investigation is None:
            raise RuntimeError("Investigation has not been loaded")

        tools = self._build_tools(state["available_capabilities"])

        system_message = SystemMessage(
            content=(
                f"You are conducting a {investigation.investigation_type}. "
                f"The vendor ID is {investigation.vendor_id}. "
                f"The investigation status is {investigation.status}. "
                "Use available capabilities that are presented to you. "
                "Never attempt a capability that has been denied. "
                "If required evidence cannot be obtained through an "
                "authorized tool, explain that the assessment cannot "
                "be completed. Do not invent evidence or substitute "
                "assumed company requirements."
            )
        )

        denied_capabilities = state["denied_capabilities"]

        available_tools = [
            tool for tool in tools if tool.name not in denied_capabilities
        ]

        model_with_tools = self.model.bind_tools(available_tools)
        response = model_with_tools.invoke([system_message, *state["messages"]])

        if not response.tool_calls and state["denied_capabilities"]:
            return {
                "messages": [response],
                "blocked": True,
                "blocking_reason": (
                    "The investigation could not continue because "
                    "a required capability was denied and no alternative "
                    "tool was selected."
                ),
            }

        return {"messages": [response]}

    # TODO: Improve recovery handling.
    # Vendor evidence and company requirements are distinct evidence sources.
    # A successful alternative tool call does not necessarily resolve a denial.

    def _call_tool(self, state: InvestigationState):
        message = state["messages"][-1]

        if not isinstance(message, AIMessage):
            raise TypeError("Expected an AI message containing tool calls")

        tool_results = []
        denied_capabilities = list(state["denied_capabilities"])
        successful_tools = list(state["successful_tools"])
        completed_calls = list(state["completed_calls"])
        recovery_attempts = state["recovery_attempts"]
        tool_attempts = state["tool_attempts"]
        blocked = False
        blocking_reason = None

        for tool_call in message.tool_calls:
            tool_name = tool_call["name"]
            tool_call_id = tool_call["id"]
            args = tool_call["args"]
            tool_attempts += 1

            if tool_attempts > self.MAX_TOOL_ATTEMPTS:
                tool_results.append(
                    ToolMessage(
                        content=(
                            f"'{tool_name}' was not run because the limit of "
                            f"{self.MAX_TOOL_ATTEMPTS} tool calls was reached. "
                            "Do not request any more tools. Use only the evidence "
                            "already gathered."
                        ),
                        tool_call_id=tool_call_id,
                    )
                )
                continue

            # Defense in depth: never retry a previously denied capability.
            if tool_name in denied_capabilities:
                tool_results.append(
                    ToolMessage(
                        content=(
                            f"Capability '{tool_name}' was already denied. "
                            "Do not attempt it again. Explain why the "
                            "investigation cannot continue if no alternative "
                            "is available."
                        ),
                        tool_call_id=tool_call_id,
                    )
                )
                blocked = True
                blocking_reason = (
                    f"Capability '{tool_name}' was requested again after being denied."
                )
                continue

            if (tool_name, args) in completed_calls:      # this name and these inputs are already in the list
                tool_results.append(
                    ToolMessage(
                        content=(
                            f"Capability '{tool_name}' with arguments {args} was already executed. "
                            "Use the earlier result instead of calling it again."
                        ),
                        tool_call_id=tool_call_id,
                    )
                )
                continue      # move on to the next tool call

            logger.info("Executing capability: %s", tool_name)

            # Eric remains the authority for every execution.
            decision = self._execute_with_retry(
                capability=tool_name,
                inputs=args,
            )

            if not decision["authorized"]:
                denied_capabilities.append(tool_name)

                if recovery_attempts >= self.MAX_RECOVERY_ATTEMPTS:
                    tool_results.append(
                        ToolMessage(
                            content=(
                                f"Eric denied capability '{tool_name}'. "
                                f"Reason: {decision['reason']}. "
                                "The recovery limit has been reached. "
                                "Do not attempt this capability again."
                            ),
                            tool_call_id=tool_call_id,
                        )
                    )
                    blocked = True
                    blocking_reason = (
                        f"Capability '{tool_name}' was denied by Eric: "
                        f"{decision['reason']}"
                    )
                else:
                    recovery_attempts += 1
                    tool_results.append(
                        ToolMessage(
                            content=(
                                f"Eric denied capability '{tool_name}'. "
                                f"Reason: {decision['reason']}. "
                                "Do not attempt this capability again. "
                                "Consider another authorized approach, or "
                                "explain why the investigation cannot continue."
                            ),
                            tool_call_id=tool_call_id,
                        )
                    )
            else:
                if decision["success"]:
                    successful_tools.append(tool_name)
                    completed_calls.append((tool_name, args))
                    tool_results.append(
                        ToolMessage(
                            content=str(decision["output"]),
                            tool_call_id=tool_call_id,
                        )
                    )
                else:
                    tool_results.append(
                        ToolMessage(
                            content=f"{tool_name} - {decision['error']}",
                            tool_call_id=tool_call_id,
                        )
                    )

        if (
            tool_attempts >= self.MAX_TOOL_ATTEMPTS
            and denied_capabilities
            and not blocked
        ):
            blocked = True
            blocking_reason = (
                f"The limit of {self.MAX_TOOL_ATTEMPTS} tool calls was reached "
                "after a required capability was denied."
            )

        return {
            "messages": tool_results,
            "denied_capabilities": denied_capabilities,
            "successful_tools": successful_tools,
            "recovery_attempts": recovery_attempts,
            "tool_attempts": tool_attempts,
            "blocked": blocked,
            "blocking_reason": blocking_reason,
            "completed_calls": completed_calls,
        }

    def _execute_with_retry(self, capability: str, inputs: dict, max_tries: int = 3) -> dict:
        for i in range(max_tries):
            try:
                return self.eric_client.execute_capability(capability, inputs)
            except EricUnavailableError:
                if i == max_tries - 1:      # was this the last try?
                    raise
                
                time.sleep(2 ** i)

    def _get_capabilities_with_retry(self, max_tries: int = 2) -> list[dict]:
        for i in range(max_tries):
            try:
                return self.eric_client.get_available_capabilities()
            except EricUnavailableError:
                if i == max_tries - 1:      # was this the last try?
                    raise
                
                time.sleep(2 ** i)

    def _create_assessment(self, state: InvestigationState):

        for evidence, tool_name in REQUIRED_EVIDENCE.items():
            if not any(name.endswith(tool_name) for name in state["successful_tools"]):
                return {
                    "blocked": True,
                    "blocking_reason": f"Required evidence for {evidence} is missing.",
                }

        assessment_system_message = SystemMessage(
            content=(
                "Assess each company security requirement separately, using only "
                "the vendor evidence provided. For each one, answer these "
                "questions in order and stop at the first yes:\n"
                "1. Does the evidence show that every part of the requirement is "
                "met? Status: Supported.\n"
                "2. Does the evidence state something that conflicts with the "
                "requirement? Status: Not supported.\n"
                "3. Otherwise, the evidence is silent, vague or incomplete. "
                "Status: Cannot be determined.\n\n"
                "Missing or vague evidence is never a conflict. Example: the "
                "requirement is 'keep logs for 90 days'. 'Logs are kept for 30 "
                "days' is Not supported. 'Logs are kept for a suitable period' "
                "is Cannot be determined."
            )
        )

        response = self.assessment_model.invoke(
            [assessment_system_message, *state["messages"]]
        )
        return {"assessment": response}

    def _route_after_capability_discovery(self, state: InvestigationState):
        if state["error"]:
            return "error"

        return "model"

    def _route_after_model(self, state: InvestigationState):
        if state["blocked"]:
            return "blocked"

        last_message = state["messages"][-1]

        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            return "tool"

        return "assessment"

    def _route_after_tool(self, state: InvestigationState):
        if state["blocked"]:
            return "blocked"

        if state["tool_attempts"] >= self.MAX_TOOL_ATTEMPTS:
            return "assessment"

        return "model"

    def _build_graph(self):
        graph = StateGraph(InvestigationState)

        graph.add_node("load_investigation", self._load_investigation)
        graph.add_node("get_available_capabilities", self._get_available_capabilities)
        graph.add_node("model", self._call_model)
        graph.add_node("tool", self._call_tool)
        graph.add_node("assessment", self._create_assessment)

        graph.set_entry_point("load_investigation")
        graph.add_edge("load_investigation", "get_available_capabilities")

        graph.add_conditional_edges(
            "get_available_capabilities",
            self._route_after_capability_discovery,
            {
                "model": "model",
                "error": END,
            },
        )

        graph.add_conditional_edges(
            "model",
            self._route_after_model,
            {
                "tool": "tool",
                "assessment": "assessment",
                "blocked": END,
            },
        )

        graph.add_conditional_edges(
            "tool",
            self._route_after_tool,
            {
                "model": "model",
                "assessment": "assessment",
                "blocked": END,
            },
        )

        graph.add_edge("assessment", END)

        return graph.compile()

    def run(self, investigation_id: str) -> dict[str, Any]:
        initial_state: InvestigationState = {
            "messages": [
                HumanMessage(
                    content=(
                        "Assess the vendor against the company's security "
                        "requirements. Identify which requirements are supported "
                        "by evidence in the vendor's SOC 2 report, which are not "
                        "supported, and which cannot be determined from the "
                        "available evidence."
                    )
                )
            ],
            "investigation_id": investigation_id,
            "investigation": None,
            "assessment": None,
            "blocked": False,
            "blocking_reason": None,
            "denied_capabilities": [],
            "successful_tools": [],
            "completed_calls": [],
            "recovery_attempts": 0,
            "tool_attempts": 0,
            "available_capabilities": [],
            "error": None,
            "error_type": None,
        }

        return self.graph.invoke(initial_state)
