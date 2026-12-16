"""Workbook helpers: a free stand-in for Claude and exercise checks. You do not need to edit this file."""
"""A stand-in for Claude, used by the milestone checkers.

It behaves like `anthropic.Anthropic()` for `client.messages.create(...)`:
same input names, same reply shape (content blocks, stop_reason, usage),
and the same rules about how a conversation must be put together.
It costs nothing, needs no internet, and gives the same reply every time.

You never import this in your own app.py. The checkers hand it to your
functions in place of the real client, which is why your functions take
`client` as their first input.
"""
import copy
import itertools

# Input names accepted by client.messages.create in the anthropic SDK 2.17.0.
REAL_INPUTS = set(['cache_control', 'container', 'diagnostics', 'extra_body', 'extra_headers', 'extra_query', 'inference_geo', 'max_tokens', 'messages', 'metadata', 'model', 'output_config', 'service_tier', 'speed', 'stop_sequences', 'stream', 'system', 'thinking', 'timeout', 'tool_choice', 'tools', 'user_profile_id', 'workspace_id'])
_ids = itertools.count(1)


class TextBlock:
    def __init__(self, text):
        self.type = "text"
        self.text = text

    def __repr__(self):
        return f"TextBlock(text={self.text!r})"


class ThinkingBlock:
    def __init__(self, thinking):
        self.type = "thinking"
        self.thinking = thinking
        self.signature = "sig"

    def __repr__(self):
        return f"ThinkingBlock(thinking={self.thinking!r})"


class ToolUseBlock:
    def __init__(self, name, input):
        self.type = "tool_use"
        self.id = f"toolu_{next(_ids):04d}"
        self.name = name
        self.input = input

    def __repr__(self):
        return f"ToolUseBlock(id={self.id!r}, name={self.name!r}, input={self.input!r})"


class Usage:
    def __init__(self, input_tokens, output_tokens):
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens

    def __repr__(self):
        return f"Usage(input_tokens={self.input_tokens}, output_tokens={self.output_tokens})"


class Message:
    def __init__(self, content, stop_reason, model="claude-haiku-5-5"):
        self.id = f"msg_{next(_ids):04d}"
        self.type = "message"
        self.role = "assistant"
        self.model = model
        self.content = content
        self.stop_reason = stop_reason
        self.usage = Usage(0, 0)

    def __repr__(self):
        return f"Message(stop_reason={self.stop_reason!r}, content={self.content!r})"


# ---- ready-made replies for checkers ----
def text(t):
    """A normal reply that ends by itself."""
    return lambda: Message([TextBlock(t)], "end_turn")


def think(thought, t):
    """A reply that starts with a thinking block, then the text."""
    return lambda: Message([ThinkingBlock(thought), TextBlock(t)], "end_turn")


def cut(t):
    """A reply that was cut off by max_tokens."""
    return lambda: Message([TextBlock(t)], "max_tokens")


def tool_use(*calls, say=None):
    """A reply that asks for one or more tools: tool_use(("name", {...}), ...)."""
    def make():
        blocks = [TextBlock(say)] if say else []
        blocks += [ToolUseBlock(name, inp) for name, inp in calls]
        return Message(blocks, "tool_use")
    return make


# ---- validation of what is sent, as the real API would ----
class BadRequest(Exception):
    """Raised where the real API would answer 400 Bad Request."""


def _block_dict(b):
    if isinstance(b, dict):
        return dict(b)
    d = {"type": getattr(b, "type", "?")}
    for k in ("text", "thinking", "id", "name", "input"):
        if hasattr(b, k):
            d[k] = getattr(b, k)
    return d


def _blocks(content):
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if isinstance(content, (list, tuple)):
        return [_block_dict(b) for b in content]
    raise BadRequest(f"message content must be a text or a list of blocks, not {type(content).__name__}")


def _check_request(kw):
    unknown = [k for k in kw if k not in REAL_INPUTS]
    if unknown:
        raise TypeError(f"Messages.create() got an unexpected keyword argument '{unknown[0]}'")
    for need in ("model", "max_tokens", "messages"):
        if need not in kw:
            raise TypeError(f"Missing required argument: '{need}'")
    if not isinstance(kw["max_tokens"], int) or kw["max_tokens"] < 1:
        raise BadRequest("max_tokens must be a whole number of at least 1")
    msgs = kw["messages"]
    if not isinstance(msgs, list) or not msgs:
        raise BadRequest("messages must be a non-empty list")
    if "system" in kw and not isinstance(kw["system"], (str, list)):
        raise BadRequest("system must be a text")
    prev_tool_ids = set()
    for i, m in enumerate(msgs):
        if not isinstance(m, dict) or "role" not in m or "content" not in m:
            raise BadRequest(f"messages[{i}] must be a dictionary with 'role' and 'content'")
        if m["role"] not in ("user", "assistant"):
            raise BadRequest(f"messages[{i}]: role must be 'user' or 'assistant', not {m['role']!r} "
                             "(the system prompt goes in system=..., not in the list)")
        if i == 0 and m["role"] != "user":
            raise BadRequest("the first message must have the role 'user'")
        blocks = _blocks(m["content"])
        if not blocks or (len(blocks) == 1 and blocks[0].get("type") == "text" and not str(blocks[0].get("text", "")).strip()):
            raise BadRequest(f"messages[{i}]: content must not be empty")
        results = {b.get("tool_use_id") for b in blocks if b.get("type") == "tool_result"}
        if results and m["role"] != "user":
            raise BadRequest(f"messages[{i}]: tool results must be sent in a 'user' message")
        for r in results:
            if r not in prev_tool_ids:
                raise BadRequest(f"messages[{i}]: tool_result with tool_use_id {r!r} does not answer any tool request "
                                 "in the assistant message just before it")
        if prev_tool_ids and m["role"] == "user":
            missing = prev_tool_ids - results
            if missing:
                raise BadRequest(f"messages[{i}]: every tool request needs a tool_result in the next user message; "
                                 f"missing an answer for {sorted(missing)}")
        prev_tool_ids = {b["id"] for b in blocks if b.get("type") == "tool_use"} if m["role"] == "assistant" else set()
    for t in kw.get("tools", []) or []:
        if not isinstance(t, dict) or "name" not in t or "input_schema" not in t:
            raise BadRequest("each tool must be a dictionary with at least 'name' and 'input_schema'")


class _Messages:
    def __init__(self, owner):
        self._owner = owner

    def create(self, **kw):
        _check_request(kw)
        rec = copy.deepcopy({k: v for k, v in kw.items() if k != "messages"})
        rec["messages"] = [{"role": m["role"], "content": m["content"] if isinstance(m["content"], str) else _blocks(m["content"])} for m in kw["messages"]]
        rec["messages"] = copy.deepcopy(rec["messages"])
        self._owner.calls.append(rec)
        o = self._owner
        if o.responder is not None:
            reply = o.responder(rec)
            msg = reply() if callable(reply) else reply
        else:
            if o._next >= len(o.replies):
                raise RuntimeError(f"The stand-in for Claude was called {len(o.calls)} times, "
                                   f"but this check expected at most {len(o.replies)} calls.")
            r = o.replies[o._next]
            o._next += 1
            msg = r()
        if getattr(msg, "usage", None) is not None and msg.usage.input_tokens == 0:
            out = "".join(getattr(b, "text", "") or str(getattr(b, "input", "")) for b in msg.content)
            msg.usage = Usage(max(1, len(sent_text(rec)) // 4), max(1, len(out) // 4))   # rough: 4 characters per token
        return msg


class FakeClient:
    """Use FakeClient([text("..."), tool_use(...), ...]) or FakeClient(responder=fn)."""

    def __init__(self, replies=None, responder=None):
        self.replies = list(replies or [])
        self.responder = responder
        self.calls = []
        self._next = 0
        self.messages = _Messages(self)


def sent_text(call):
    """All text in one recorded call: system prompt plus every message, as one string."""
    parts = []
    sys_ = call.get("system")
    if isinstance(sys_, str):
        parts.append(sys_)
    elif isinstance(sys_, list):
        parts += [b.get("text", "") for b in sys_ if isinstance(b, dict)]
    for m in call["messages"]:
        if isinstance(m["content"], str):
            parts.append(m["content"])
        else:
            for b in m["content"]:
                for k in ("text", "content"):
                    if isinstance(b.get(k), str):
                        parts.append(b[k])
    return "\n".join(parts)


# ---------------------------------------------------------------- workbook checks
import sys as _sys
import traceback as _tb

try:
    _sys.stdout.reconfigure(errors="replace")
except Exception:
    pass

_RESULTS = {}


def check(name, test, hint=""):
    """Run one exercise check and print [PASS], [TODO], [FAIL] or [ERROR]."""
    try:
        test()
    except NotImplementedError:
        _RESULTS[name] = "TODO"
        print(f"[TODO]  {name}: not started yet (it still says raise NotImplementedError).")
        return
    except AssertionError as e:
        _RESULTS[name] = "FAIL"
        print(f"[FAIL]  {name}: {e}")
        if hint:
            print(f"        Hint: {hint}")
        return
    except Exception as e:
        _RESULTS[name] = "ERROR"
        frame = _tb.extract_tb(e.__traceback__)[-1]
        print(f"[ERROR] {name}: {type(e).__name__}: {e}  (line {frame.lineno})")
        if hint:
            print(f"        Hint: {hint}")
        return
    _RESULTS[name] = "PASS"
    print(f"[PASS]  {name}")


def need(condition, message):
    """Like assert, but with a plain-language message."""
    if not condition:
        raise AssertionError(message)


def summary():
    done = sum(1 for v in _RESULTS.values() if v == "PASS")
    print(f"\n{done} of {len(_RESULTS)} exercises pass.")
    for name, v in _RESULTS.items():
        if v != "PASS":
            print(f"  {v:5s} {name}")
    if _RESULTS and done == len(_RESULTS):
        print("All done. Mark the chapter as read in the book, and move on.")


def text_of(reply):
    """All the text in a reply, skipping thinking and tool blocks (you write this yourself in Workbook 5)."""
    return "".join(block.text for block in reply.content if block.type == "text")
