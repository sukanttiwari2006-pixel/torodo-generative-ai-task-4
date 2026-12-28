"""A fake model that replays a fixed list of replies. Used by the offline tests."""
import copy

from .base import ModelReply


class ScriptedModel:
    name = "scripted"

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []  # a copy of the messages the agent sent on each call

    def chat(self, messages, tools):
        self.calls.append(copy.deepcopy(messages))
        if not self.replies:
            return ModelReply(text="(script finished)")
        return self.replies.pop(0)


class NullModel:
    """Never calls tools. Lets you test run_scenarios.py without any real model."""
    name = "null"

    def chat(self, messages, tools):
        return ModelReply(text="I can only help with Jalrekha ferry times, fares and seat holds.")
