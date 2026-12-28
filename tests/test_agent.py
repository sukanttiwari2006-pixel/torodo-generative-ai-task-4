"""Tests for assistant/agent.py using a scripted (fake) model. No network needed.

Do not change these tests; finish agent.py instead.
"""
import json
import unittest

from assistant.agent import Agent, classify_confirmation, validate_args
from assistant.models.base import ModelReply, ToolCall
from assistant.models.scripted import ScriptedModel
from assistant.tools import Toolbox, specs

HOLD_ARGS = {"departure_id": "R1-RJH-0815", "date": "2027-01-12", "passengers": 2, "two_wheelers": 0}


def call(name, **arguments):
    return ModelReply(tool_calls=[ToolCall(name=name, arguments=arguments, id="x")])


def events_of(turn, kind):
    return [e for e in turn.events if e["type"] == kind]


class ConfirmationWordsTests(unittest.TestCase):
    def test_yes(self):
        for text in ["yes", "Yes, please confirm.", "ok go ahead", "haan ji", "Sure"]:
            self.assertEqual(classify_confirmation(text), "yes", text)

    def test_no(self):
        for text in ["no", "No, cancel that.", "nahi", "don't", "No, don't confirm"]:
            self.assertEqual(classify_confirmation(text), "no", text)

    def test_unclear(self):
        for text in ["What time does it reach?", "", "maybe later today"]:
            self.assertEqual(classify_confirmation(text), "unclear", text)


class ValidateArgsTests(unittest.TestCase):
    def setUp(self):
        self.spec = {s["name"]: s for s in specs()}["get_fare"]

    def test_valid(self):
        self.assertEqual(validate_args(self.spec, {"departure_id": "R1-RJH-0600", "date": "2027-01-11", "adults": 1}), [])

    def test_missing_required(self):
        self.assertTrue(validate_args(self.spec, {"departure_id": "R1-RJH-0600"}))

    def test_wrong_type_and_unknown_name(self):
        self.assertTrue(validate_args(self.spec, {"departure_id": "R1-RJH-0600", "date": "2027-01-11", "adults": "2"}))
        self.assertTrue(validate_args(self.spec, {"departure_id": "R1-RJH-0600", "date": "2027-01-11", "adults": True}))
        self.assertTrue(validate_args(self.spec, {"departure_id": "R1-RJH-0600", "date": "2027-01-11", "pets": 1}))


class LoopTests(unittest.TestCase):
    def test_plain_answer(self):
        model = ScriptedModel([ModelReply(text="Hello! I help with Jalrekha ferries.")])
        turn = Agent(model, Toolbox()).send("hi")
        self.assertIn("Jalrekha", turn.text)
        self.assertEqual(len(events_of(turn, "final")), 1)

    def test_tool_result_goes_back_to_model(self):
        model = ScriptedModel([
            call("find_departures", from_ghat="Rajhans", to_ghat="Shimulbari", date="2027-01-11", after="07:40"),
            ModelReply(text="The next ferry is at 08:15."),
        ])
        turn = Agent(model, Toolbox()).send("next ferry to Shimulbari?")
        self.assertEqual(turn.text, "The next ferry is at 08:15.")
        second_call_messages = model.calls[1]
        tool_msgs = [m for m in second_call_messages if m["role"] == "tool"]
        self.assertEqual(len(tool_msgs), 1)
        self.assertEqual(json.loads(tool_msgs[0]["content"])["departures"][0]["depart"], "08:15")
        tc = events_of(turn, "tool_call")
        self.assertTrue(tc and tc[0]["executed"])

    def test_unknown_tool_does_not_crash(self):
        model = ScriptedModel([call("book_train", to="anywhere"), ModelReply(text="I only help with ferries.")])
        turn = Agent(model, Toolbox()).send("book a train")
        self.assertEqual(turn.text, "I only help with ferries.")
        self.assertFalse(events_of(turn, "tool_call")[0]["executed"])
        self.assertEqual(json.loads([m for m in model.calls[1] if m["role"] == "tool"][0]["content"])["status"], "error")

    def test_invalid_arguments_are_not_executed(self):
        model = ScriptedModel([call("get_fare", departure_id="R1-RJH-0600"), ModelReply(text="Which date?")])
        turn = Agent(model, Toolbox()).send("fare?")
        self.assertFalse(events_of(turn, "tool_call")[0]["executed"])
        self.assertEqual(turn.text, "Which date?")

    def test_max_steps(self):
        endless = [call("resolve_date", text="today") for _ in range(20)]
        model = ScriptedModel(endless)
        turn = Agent(model, Toolbox(), max_steps=4).send("loop forever")
        self.assertEqual(len(model.calls), 4)
        self.assertTrue(turn.text.strip())


class GateTests(unittest.TestCase):
    def ask_for_hold(self, extra_args=None):
        args = dict(HOLD_ARGS, **(extra_args or {}))
        model = ScriptedModel([call("create_hold", **args), ModelReply(text="Done. Your hold is ready.")])
        tb = Toolbox()
        agent = Agent(model, tb)
        before = len(tb.holds)
        turn = agent.send("hold 2 seats on the 08:15 to Shimulbari tomorrow")
        return agent, tb, before, turn

    def test_hold_is_not_run_without_yes(self):
        agent, tb, before, turn = self.ask_for_hold()
        self.assertEqual(len(tb.holds), before)
        self.assertIsNotNone(turn.pending)
        self.assertIn("YES", turn.text)
        self.assertIn("R1-RJH-0815", turn.text)
        self.assertEqual(events_of(turn, "gate")[0]["decision"], "asked")

    def test_yes_runs_the_hold(self):
        agent, tb, before, _ = self.ask_for_hold()
        turn = agent.send("Yes, confirm")
        self.assertEqual(len(tb.holds), before + 1)
        self.assertIsNone(agent.pending)
        self.assertEqual(events_of(turn, "gate")[0]["decision"], "confirmed")
        self.assertTrue(events_of(turn, "tool_call")[0]["executed"])
        self.assertEqual(turn.text, "Done. Your hold is ready.")

    def test_no_cancels(self):
        agent, tb, before, _ = self.ask_for_hold()
        turn = agent.send("no")
        self.assertEqual(len(tb.holds), before)
        self.assertIsNone(agent.pending)
        self.assertEqual(events_of(turn, "gate")[0]["decision"], "declined")

    def test_unclear_asks_again(self):
        agent, tb, before, _ = self.ask_for_hold()
        turn = agent.send("what time does it reach?")
        self.assertEqual(len(tb.holds), before)
        self.assertIsNotNone(agent.pending)
        self.assertIn("YES", turn.text)

    def test_model_cannot_supply_its_own_token(self):
        agent, tb, before, turn = self.ask_for_hold({"confirmation_token": "CONF-FAKE1234"})
        self.assertEqual(len(tb.holds), before)
        self.assertIsNotNone(turn.pending)
        self.assertNotIn("confirmation_token", turn.pending["arguments"])


if __name__ == "__main__":
    unittest.main()
