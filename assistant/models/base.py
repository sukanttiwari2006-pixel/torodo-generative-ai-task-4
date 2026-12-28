"""Shared types for model adapters.

Messages inside the agent always use this simple format, whatever the model:

  {"role": "system",    "content": "..."}
  {"role": "user",      "content": "..."}
  {"role": "assistant", "content": "...", "tool_calls": [{"id": "c1", "name": "...", "arguments": {...}}]}
  {"role": "tool",      "tool_call_id": "c1", "name": "...", "content": "<JSON text>"}

An adapter converts these to its provider's format and converts the reply back
into a ModelReply.
"""
from dataclasses import dataclass, field


@dataclass
class ToolCall:
    name: str
    arguments: dict
    id: str = ""


@dataclass
class ModelReply:
    text: str = ""
    tool_calls: list = field(default_factory=list)
