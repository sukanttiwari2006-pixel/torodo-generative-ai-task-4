"""Adapter for the Gemini API free tier (use this if your laptop cannot run Ollama).

YOU WRITE THIS FILE if you choose Gemini. Read the official guide first:
https://ai.google.dev/gemini-api/docs/function-calling

Rules:
  * Get a free API key in Google AI Studio. Put it in an environment variable
    called GEMINI_API_KEY. NEVER write the key in code, in a notebook or in a
    commit. .gitignore already ignores .env files.
  * Send the key in the "x-goog-api-key" request header, not in the URL.
  * Use only the standard library (urllib), like ollama_model.py, or add the
    official SDK to requirements.txt and say so in your design note.

What chat() must do:
  1. Put the system message into "systemInstruction".
  2. Map user -> role "user" with a text part; assistant -> role "model" with a
     text part and/or "functionCall" parts; tool -> role "user" with a
     "functionResponse" part (name + the parsed JSON result).
  3. Send tools as [{"functionDeclarations": [<name, description, parameters>]}].
  4. Read candidates[0].content.parts: collect "text" parts into ModelReply.text
     and "functionCall" parts into ToolCall(name, args).
  5. Handle HTTP 429 (rate limit) by waiting and retrying a few times.
"""
import os

from .base import ModelReply, ToolCall  # noqa: F401


class GeminiModel:
    def __init__(self, model="gemini-2.5-flash", temperature=0.0, timeout=120):
        self.model = model
        self.name = f"gemini:{model}"
        self.temperature = temperature
        self.timeout = timeout
        self.api_key = os.environ.get("GEMINI_API_KEY", "")

    def chat(self, messages, tools):
        if not self.api_key:
            raise RuntimeError("Set the GEMINI_API_KEY environment variable first.")
        raise NotImplementedError("TODO: write the Gemini adapter (see the steps at the top of this file).")
