"""
Core Sales Agent — single LLM-powered agent using OpenAI SDK.
Handles reasoning, tool calling, conversation memory, and state management.
"""

import json
from typing import Optional, List, Dict, Any
from openai import AsyncOpenAI
from agent.prompts import SYSTEM_PROMPT
from agent.tools import TOOL_DEFINITIONS, execute_tool
from models.schemas import CallState, IntentLevel, QualificationStatus, BookingStatus
from config import settings
from utils.logger import get_logger

logger = get_logger("sales_agent")


class SalesAgent:
    """
    Single centralized AI sales agent for Thunder Road Off-Road Trucks.
    Manages one conversation at a time per instance.
    """

    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key or "demo-key",
            base_url=settings.openai_base_url,
        )
        self.model = settings.openai_model
        # Active call sessions: call_id -> CallState
        self._sessions: Dict[str, CallState] = {}

    # ─── Session Management ───

    def create_session(self, call_id: str, caller_id: Optional[str] = None) -> CallState:
        """Create a new call session with initial state."""
        state = CallState(
            call_id=call_id,
            caller_id=caller_id,
            conversation_history=[
                {"role": "system", "content": SYSTEM_PROMPT}
            ],
        )
        self._sessions[call_id] = state
        logger.info(f"Session created: {call_id}", extra={"call_id": call_id})
        return state

    def get_session(self, call_id: str) -> Optional[CallState]:
        """Get an existing call session."""
        return self._sessions.get(call_id)

    def end_session(self, call_id: str) -> Optional[CallState]:
        """End and remove a call session."""
        state = self._sessions.pop(call_id, None)
        if state:
            logger.info(f"Session ended: {call_id}", extra={"call_id": call_id})
        return state

    # ─── Core Agent Processing ───

    async def process_message(
        self,
        call_id: str,
        user_message: str,
        caller_id: Optional[str] = None,
    ) -> str:
        """
        Process an inbound customer message and return the agent's response.
        Handles multi-turn tool calling transparently.

        Args:
            call_id: Unique call identifier
            user_message: Transcribed customer speech
            caller_id: Customer's phone number (optional)

        Returns:
            Agent's text response to be spoken to the customer
        """
        # Get or create session
        state = self.get_session(call_id)
        if not state:
            state = self.create_session(call_id, caller_id)

        # Update caller_id if provided
        if caller_id and not state.caller_id:
            state.caller_id = caller_id

        # Inject current state context as a system message
        state_context = {
            "role": "system",
            "content": f"[CURRENT CALL STATE]\n{state.to_context_string()}"
        }

        # Add user message to history
        state.conversation_history.append({"role": "user", "content": user_message})

        # Build messages: system prompt + state + conversation
        messages = [state.conversation_history[0]]  # system prompt
        messages.append(state_context)
        messages.extend(state.conversation_history[1:])  # conversation turns

        # ── Agent Loop (handles multi-step tool calls) ──
        max_iterations = 10
        iteration = 0

        while iteration < max_iterations:
            iteration += 1

            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=TOOL_DEFINITIONS,
                    tool_choice="auto",
                    temperature=0.7,
                    max_tokens=500,
                )
            except Exception as e:
                logger.error(f"LLM API error: {e}", extra={"call_id": call_id})
                return "I apologize, I'm having a brief technical difficulty. Could you repeat that?"

            choice = response.choices[0]
            message = choice.message

            # If no tool calls, we have the final response
            if not message.tool_calls:
                assistant_content = message.content or ""
                state.conversation_history.append({
                    "role": "assistant",
                    "content": assistant_content,
                })
                logger.info(
                    f"Agent response (iter {iteration}): {assistant_content[:100]}...",
                    extra={"call_id": call_id}
                )
                return assistant_content

            # ── Process tool calls ──
            # Add the assistant message with tool calls to history
            tool_call_message = {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in message.tool_calls
                ],
            }
            messages.append(tool_call_message)
            state.conversation_history.append(tool_call_message)

            # Execute each tool call
            for tool_call in message.tool_calls:
                func_name = tool_call.function.name
                try:
                    func_args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    func_args = {}

                # Inject caller_id into args if relevant
                if "caller_id" in func_args or func_name in ("qualify_lead", "book_test_drive"):
                    func_args.setdefault("caller_id", state.caller_id or "unknown")

                logger.info(
                    f"Tool call: {func_name}({json.dumps(func_args)[:200]})",
                    extra={"call_id": call_id}
                )

                # Execute the tool
                result = await execute_tool(func_name, func_args)

                # Update state based on tool results
                self._update_state_from_tool(state, func_name, func_args, result)

                # Add tool result to messages
                tool_result_message = {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                }
                messages.append(tool_result_message)
                state.conversation_history.append(tool_result_message)

        # Exceeded max iterations
        logger.warning(f"Max iterations reached for call {call_id}")
        return "Let me get that information together for you. Could you hold on just a moment?"

    # ─── State Updater ───

    def _update_state_from_tool(
        self, state: CallState, tool_name: str, args: dict, result_str: str
    ):
        """Update CallState based on tool execution results."""
        try:
            result = json.loads(result_str) if isinstance(result_str, str) else result_str
        except json.JSONDecodeError:
            return

        if tool_name == "fetch_vehicle_details":
            if "name" in result:
                state.vehicle_name = result.get("name")
                state.vehicle_id = result.get("id")

        elif tool_name == "qualify_lead":
            state.customer_name = args.get("customer_name", state.customer_name)
            intent_str = args.get("intent", "low")
            try:
                state.intent = IntentLevel(intent_str)
            except ValueError:
                pass
            qual = result.get("qualification", "qualifying")
            try:
                state.qualification_status = QualificationStatus(qual)
            except ValueError:
                pass

        elif tool_name == "check_calendar_availability":
            state.availability_checked = True

        elif tool_name == "book_test_drive":
            if result.get("status") == "booked":
                state.booking_status = BookingStatus.BOOKED
            else:
                state.booking_status = BookingStatus.PENDING

        elif tool_name == "notify_sales_team":
            if args.get("message_type") == "escalation":
                state.escalation_flag = True

    # ─── Utility ───

    async def get_greeting(self, call_id: str, caller_id: Optional[str] = None) -> str:
        """Generate the initial greeting for a new call."""
        state = self.create_session(call_id, caller_id)
        return await self.process_message(
            call_id=call_id,
            user_message="[SYSTEM: A new customer has called. Greet them warmly and ask how you can help.]",
            caller_id=caller_id,
        )


# ── Singleton instance ──
_agent_instance: Optional[SalesAgent] = None


def get_agent() -> SalesAgent:
    """Get or create the singleton SalesAgent instance."""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = SalesAgent()
    return _agent_instance
