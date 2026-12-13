from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass

from openai import AsyncOpenAI
from opentelemetry.trace import Tracer

from ..cache.semantic_cache import DIMENSIONS
from .tools import get_operations_status


PROMPT_VERSION = "v1"
SYSTEM_PROMPT = "You are an operations assistant. State uncertainty and do not invent facts."


@dataclass(frozen=True)
class Generation:
    text: str
    input_tokens: int
    output_tokens: int


class DemoEmbedder:
    async def embed(self, text: str) -> tuple[list[float], int]:
        vector = [0.0] * DIMENSIONS
        for token in re.findall(r"\w+", text.lower()):
            index = int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], "little") % DIMENSIONS
            vector[index] += 1.0
        if not any(vector):
            raise ValueError("Message must contain at least one word")
        norm = math.sqrt(sum(x * x for x in vector))
        return [x / norm for x in vector], 0


class OpenAIEmbedder:
    def __init__(self, client: AsyncOpenAI, model: str):
        self.client = client
        self.model = model

    async def embed(self, text: str) -> tuple[list[float], int]:
        result = await self.client.embeddings.create(model=self.model, input=text, dimensions=DIMENSIONS)
        return result.data[0].embedding, result.usage.total_tokens


class AgentBackend:
    def __init__(
        self, client: AsyncOpenAI | None, model: str, tracer: Tracer,
        input_price: float, output_price: float,
    ):
        self.client = client
        self.model = model
        self.tracer = tracer
        self.input_price = input_price
        self.output_price = output_price

    async def generate(self, message: str, use_tools: bool, temperature: float) -> Generation:
        tool_result = ""
        if use_tools:
            with self.tracer.start_as_current_span("tool.execution") as span:
                span.set_attribute("tool.name", "get_operations_status")
                tool_result = get_operations_status()
        with self.tracer.start_as_current_span("llm.generation") as span:
            span.set_attribute("gen_ai.request.model", self.model)
            if self.client is None:
                result = Generation(
                    text=tool_result or f"Demo response: {message}",
                    input_tokens=0, output_tokens=0,
                )
            else:
                messages = [{"role": "system", "content": SYSTEM_PROMPT}]
                if tool_result:
                    messages.append({"role": "system", "content": f"Tool result: {tool_result}"})
                messages.append({"role": "user", "content": message})
                completion = await self.client.chat.completions.create(
                    model=self.model, messages=messages, temperature=temperature,
                )
                text = completion.choices[0].message.content
                if not text or completion.usage is None:
                    raise ValueError("Model did not return an answer with token usage")
                result = Generation(text, completion.usage.prompt_tokens, completion.usage.completion_tokens)
            span.set_attribute("gen_ai.usage.input_tokens", result.input_tokens)
            span.set_attribute("gen_ai.usage.output_tokens", result.output_tokens)
            span.set_attribute("cost.generation_usd", (
                result.input_tokens * self.input_price + result.output_tokens * self.output_price
            ) / 1_000_000)
            return result
