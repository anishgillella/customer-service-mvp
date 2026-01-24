"""
OpenRouter API client for LLM access.

Provides a unified interface to various LLM models through OpenRouter.
"""

import json
import logging
from typing import Any
from dataclasses import dataclass, field

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ToolCall:
    """Represents a tool call from the LLM."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMMessage:
    """A message in the conversation."""

    role: str  # "system", "user", "assistant", "tool"
    content: str | None = None
    tool_calls: list[ToolCall] | None = None
    tool_call_id: str | None = None  # For tool response messages
    name: str | None = None  # Tool name for tool response messages


@dataclass
class LLMResponse:
    """Response from the LLM."""

    content: str | None
    tool_calls: list[ToolCall]
    finish_reason: str
    model: str
    usage: dict[str, int]
    raw_response: dict[str, Any] = field(default_factory=dict)

    @property
    def has_tool_calls(self) -> bool:
        """Check if response contains tool calls."""
        return len(self.tool_calls) > 0

    @property
    def is_complete(self) -> bool:
        """Check if the response is complete (no more tool calls needed)."""
        return self.finish_reason == "stop" and not self.has_tool_calls


class OpenRouterError(Exception):
    """OpenRouter API error."""

    def __init__(self, message: str, status_code: int | None = None, response: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class OpenRouterClient:
    """
    Client for OpenRouter API.

    Supports:
    - Chat completions with tool calling
    - Multiple models (Gemini Flash, Claude, etc.)
    - Streaming (future)
    """

    BASE_URL = "https://openrouter.ai/api/v1"

    # Default models for different use cases
    MODELS = {
        "reasoning": "google/gemini-3-flash-preview",  # High reasoning & agentic workflows
        "fast": "google/gemini-2.5-flash",  # Low reasoning tasks & quick classification
        "embedding": "openai/text-embedding-3-small",
    }

    def __init__(self, api_key: str | None = None):
        """
        Initialize OpenRouter client.

        Args:
            api_key: OpenRouter API key. If not provided, uses settings.
        """
        self.api_key = api_key or settings.openrouter_api_key
        if not self.api_key:
            logger.warning("OpenRouter API key not configured")

        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "HTTP-Referer": "https://humoniq.ai",
                    "X-Title": "Humoniq AI Contact Center",
                    "Content-Type": "application/json",
                },
                timeout=60.0,
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def chat(
        self,
        messages: list[LLMMessage],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        tool_choice: str | dict | None = None,
    ) -> LLMResponse:
        """
        Send a chat completion request.

        Args:
            messages: List of messages in the conversation
            model: Model to use (defaults to reasoning model)
            tools: List of tool definitions
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
            tool_choice: Tool choice strategy ("auto", "none", or specific tool)

        Returns:
            LLMResponse with content and/or tool calls
        """
        client = await self._get_client()

        # Prepare request
        request_body: dict[str, Any] = {
            "model": model or self.MODELS["reasoning"],
            "messages": self._format_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if tools:
            request_body["tools"] = tools
            if tool_choice:
                request_body["tool_choice"] = tool_choice

        try:
            response = await client.post("/chat/completions", json=request_body)
            response.raise_for_status()
            data = response.json()

            return self._parse_response(data)

        except httpx.HTTPStatusError as e:
            error_body = e.response.json() if e.response.content else {}
            raise OpenRouterError(
                f"OpenRouter API error: {e.response.status_code}",
                status_code=e.response.status_code,
                response=error_body,
            ) from e
        except httpx.RequestError as e:
            raise OpenRouterError(f"Request failed: {str(e)}") from e

    def _format_messages(self, messages: list[LLMMessage]) -> list[dict[str, Any]]:
        """Format messages for the API."""
        formatted = []
        for msg in messages:
            m: dict[str, Any] = {"role": msg.role}

            if msg.content is not None:
                m["content"] = msg.content

            if msg.tool_calls:
                m["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments),
                        },
                    }
                    for tc in msg.tool_calls
                ]

            if msg.tool_call_id:
                m["tool_call_id"] = msg.tool_call_id

            if msg.name:
                m["name"] = msg.name

            formatted.append(m)

        return formatted

    def _parse_response(self, data: dict[str, Any]) -> LLMResponse:
        """Parse API response into LLMResponse."""
        choice = data["choices"][0]
        message = choice["message"]

        # Parse tool calls if present
        tool_calls = []
        if raw_tool_calls := message.get("tool_calls"):
            for tc in raw_tool_calls:
                try:
                    arguments = json.loads(tc["function"]["arguments"])
                except json.JSONDecodeError:
                    arguments = {}

                tool_calls.append(ToolCall(
                    id=tc["id"],
                    name=tc["function"]["name"],
                    arguments=arguments,
                ))

        return LLMResponse(
            content=message.get("content"),
            tool_calls=tool_calls,
            finish_reason=choice.get("finish_reason", "stop"),
            model=data.get("model", "unknown"),
            usage=data.get("usage", {}),
            raw_response=data,
        )

    async def quick_classify(
        self,
        text: str,
        categories: list[str],
        model: str | None = None,
    ) -> str:
        """
        Quick classification of text into categories.

        Args:
            text: Text to classify
            categories: List of possible categories
            model: Model to use (defaults to fast model)

        Returns:
            The selected category
        """
        system_prompt = f"""You are a classifier. Classify the following text into exactly one of these categories: {', '.join(categories)}.
Respond with ONLY the category name, nothing else."""

        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=text),
        ]

        response = await self.chat(
            messages=messages,
            model=model or self.MODELS["fast"],
            temperature=0.0,
            max_tokens=50,
        )

        result = (response.content or "").strip()

        # Validate the result is one of the categories
        for category in categories:
            if category.lower() in result.lower():
                return category

        # Default to first category if parsing fails
        return categories[0]

    async def generate_call_summary(
        self,
        transcript: str,
        customer_name: str | None = None,
        call_type: str = "customer service",
    ) -> dict[str, str]:
        """
        Generate a summary of a call transcript using Gemini 2.5 Flash.

        Args:
            transcript: The full call transcript
            customer_name: Optional customer name for context
            call_type: Type of call (e.g., "customer service", "sales")

        Returns:
            Dict with 'summary' (2-3 sentences) and 'outcome' (brief outcome)
        """
        if not transcript or len(transcript.strip()) < 20:
            return {
                "summary": "Call too short to summarize.",
                "outcome": "incomplete",
            }

        customer_context = f" with {customer_name}" if customer_name else ""

        system_prompt = f"""You are a {call_type} call analyst. Summarize the following call transcript concisely.

Provide your response in this exact format:
SUMMARY: [2-3 sentence summary of what happened in the call]
OUTCOME: [One of: resolved, escalated, callback_needed, information_provided, complaint_filed, booking_modified, no_resolution]
KEY_TOPICS: [comma-separated list of main topics discussed]

Focus on:
- What the customer wanted
- What was discussed/resolved
- Any follow-up actions needed"""

        user_prompt = f"""Call transcript{customer_context}:

{transcript}

Provide the summary, outcome, and key topics."""

        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt),
        ]

        try:
            response = await self.chat(
                messages=messages,
                model=self.MODELS["fast"],  # Gemini 2.5 Flash
                temperature=0.3,
                max_tokens=500,
            )

            content = response.content or ""

            # Parse the response
            summary = ""
            outcome = "unknown"
            key_topics = []

            for line in content.split("\n"):
                line = line.strip()
                if line.startswith("SUMMARY:"):
                    summary = line.replace("SUMMARY:", "").strip()
                elif line.startswith("OUTCOME:"):
                    outcome = line.replace("OUTCOME:", "").strip().lower()
                elif line.startswith("KEY_TOPICS:"):
                    topics_str = line.replace("KEY_TOPICS:", "").strip()
                    key_topics = [t.strip() for t in topics_str.split(",") if t.strip()]

            # Fallback if parsing failed
            if not summary:
                summary = content[:300] if content else "Unable to generate summary."

            return {
                "summary": summary,
                "outcome": outcome,
                "key_topics": key_topics,
            }

        except Exception as e:
            logger.error(f"Failed to generate call summary: {e}")
            return {
                "summary": "Failed to generate summary.",
                "outcome": "error",
                "key_topics": [],
            }


# Singleton instance
_client: OpenRouterClient | None = None


def get_openrouter_client() -> OpenRouterClient:
    """Get the singleton OpenRouter client instance."""
    global _client
    if _client is None:
        _client = OpenRouterClient()
    return _client
