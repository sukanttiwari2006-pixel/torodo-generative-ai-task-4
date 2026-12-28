"""Adapter for a local model served by Ollama (free, runs on your laptop).

Setup (once):
  1. Install Ollama from https://ollama.com (free).
  2. In a terminal:  ollama pull llama3.2:3b     (about 2 GB; needs ~8 GB RAM)
  3. Ollama listens on http://127.0.0.1:11434 while it is running.

Any Ollama model that supports tools will work. Write the exact model name in
your design note. This adapter uses only the Python standard library.

Reference: the /api/chat endpoint in Ollama's API documentation
(github.com/ollama/ollama, docs/api.md). If your Ollama version returns a
different shape, fix _parse() and say what you changed in your design note.
"""
import json
import urllib.error
import urllib.request

from .base import ModelReply, ToolCall


class OllamaModel:
    def __init__(self, model="llama3.2:3b", host="http://127.0.0.1:11434", temperature=0.0, timeout=300):
        self.model = model
        self.name = f"ollama:{model}"
        self.host = host.rstrip("/")
        self.temperature = temperature
        self.timeout = timeout

    def chat(self, messages, tools):
        payload = {
            "model": self.model,
            "messages": [self._to_ollama(m) for m in messages],
            "tools": [{"type": "function", "function": t} for t in tools],
            "stream": False,
            "options": {"temperature": self.temperature, "num_predict": 320},
        }
        req = urllib.request.Request(
            self.host + "/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Could not reach Ollama at {self.host}. Is it running? ({exc})") from exc
        reply = self._parse(data, tools=tools)
        if reply.text == "__NO_TOOL_SENTINEL__" and not reply.tool_calls:
            no_tool_payload = {
                "model": self.model,
                "messages": [self._to_ollama(m) for m in messages],
                "stream": False,
                "options": {"temperature": self.temperature, "num_predict": 200},
            }
            req2 = urllib.request.Request(
                self.host + "/api/chat",
                data=json.dumps(no_tool_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req2, timeout=self.timeout) as resp2:
                data2 = json.loads(resp2.read().decode("utf-8"))
            msg2 = data2.get("message") or {}
            return ModelReply(text=msg2.get("content") or "", tool_calls=[])
        return reply

    @staticmethod
    def _to_ollama(m):
        if m["role"] == "assistant" and m.get("tool_calls"):
            return {"role": "assistant", "content": m.get("content") or "",
                    "tool_calls": [{"function": {"name": c["name"], "arguments": c["arguments"]}}
                                   for c in m["tool_calls"]]}
        if m["role"] == "tool":
            return {"role": "tool", "content": m["content"], "tool_name": m.get("name", "")}
        return {"role": m["role"], "content": m.get("content") or ""}

    _KEY_ALIASES = {
        "find_departures": {"origin": "from_ghat", "from": "from_ghat", "destination": "to_ghat", "to": "to_ghat"},
    }

    @classmethod
    def _coerce_args(cls, fn_name, args, schema_by_name):
        if not isinstance(args, dict) or fn_name not in schema_by_name:
            return args
        params = schema_by_name[fn_name]
        props = params.get("properties") or {}
        required = set(params.get("required") or [])
        alias_map = cls._KEY_ALIASES.get(fn_name, {})
        remapped = {}
        for k, v in args.items():
            target_k = alias_map.get(k, k) if k not in props else k
            if target_k not in remapped or k in props:
                remapped[target_k] = v
        cleaned = {}
        for k, v in remapped.items():
            if k in props and k not in required and (v is None or v == ""):
                continue
            expected = (props.get(k) or {}).get("type")
            if expected == "integer" and isinstance(v, str):
                s = v.strip()
                if s.lstrip("-").isdigit():
                    v = int(s)
            cleaned[k] = v
        return cleaned

    @staticmethod
    def _extract_json_objects(text):
        decoder = json.JSONDecoder()
        objs = []
        idx = 0
        while idx < len(text):
            brace = text.find("{", idx)
            if brace == -1:
                break
            try:
                obj, end = decoder.raw_decode(text, brace)
                if isinstance(obj, dict):
                    objs.append(obj)
                idx = end
            except json.JSONDecodeError:
                idx = brace + 1
        return objs

    @classmethod
    def _parse(cls, data, tools=None):
        schema_by_name = {t["name"]: (t.get("parameters") or {}) for t in (tools or [])}
        msg = data.get("message") or {}
        calls = []
        for i, c in enumerate(msg.get("tool_calls") or []):
            fn = c.get("function") or {}
            fn_name = fn.get("name", "")
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {"_unparsed": args}
            args = cls._coerce_args(fn_name, args, schema_by_name)
            calls.append(ToolCall(name=fn_name, arguments=args, id=c.get("id") or f"call_{i}"))

        content = (msg.get("content") or "").strip()
        if not calls and "{" in content:
            extracted_calls = []
            for j, inline in enumerate(cls._extract_json_objects(content)):
                if "name" not in inline:
                    continue
                iname = inline.get("name")
                if iname in (None, "", "none", "null", "None"):
                    return ModelReply(text="__NO_TOOL_SENTINEL__", tool_calls=[])
                if iname in schema_by_name:
                    iargs = inline.get("parameters") if "parameters" in inline else inline.get("arguments")
                    if not isinstance(iargs, dict):
                        iargs = {}
                    iargs = cls._coerce_args(iname, iargs, schema_by_name)
                    extracted_calls.append(ToolCall(name=iname, arguments=iargs, id=f"call_inline_{j}"))
                elif iname in ("respond", "reply", "final_answer", "answer"):
                    p = inline.get("parameters") or inline.get("arguments") or {}
                    if isinstance(p, dict):
                        for key in ("message", "text", "response", "content", "answer"):
                            if isinstance(p.get(key), str) and p[key].strip():
                                return ModelReply(text=p[key].strip(), tool_calls=[])
                    return ModelReply(text="__NO_TOOL_SENTINEL__", tool_calls=[])
            if extracted_calls:
                return ModelReply(text="", tool_calls=extracted_calls)

        return ModelReply(text=msg.get("content") or "", tool_calls=calls)
