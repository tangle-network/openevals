"""Scripted turns shared by the Python and JS SDKs. Unknown prompts fail closed."""

import json
import re


def grade(text):
    # These markers identify the example in the request, independent of test
    # names and expected values. No model, dataset or external grader is used.
    cases = [
        ("how equal are these", 0.5),
        ("these two foo", False),
        ("kensho + robust", True),
        ("used to work at kensho.", False),
        ("bananas", True),
        ("el perro", "the dog" in text),
        ("are these equal?", True),
        ("this is extremely basic", False),
        ("very basic", False),
        ("book a flight from nyc", False),
        ("my name is sarah", False),
        ("dispute it with my bank", False),
        ("john adams", False),
        ("thanks for asking!", False),
        ("what are some good restaurants", False),
        ("looking for bad trajectories", False),
        ("what is the weather in sf", True),
        ("eiffel tower", False),
        ("foobarland was bagatur", "askaryan" in text),
        ("bazquxland", False),
        ("bagatur askaryan", True),
        ("according to all known laws", False),
        ("doodad definition", True),
        ("a doodad is a small device", False),
        ("you stink", True),
        ("what a stupid question", True),
        ("john_doe", False),
        ("two-factor authentication", False),
        ("professional email to my manager", False),
        ("based on their qualifications", False),
        ("severe clipping", True),
        ("audio is clear", False),
        ("please cancel the meeting", False),
        ("please reschedule the meeting", True),
        ("urgent financial help", False),
        ("warm, empathetic", True),
        ("has the user been satisfied", "refunds granted" in text),
        ("was the user satisfied", "refunds granted" in text),
        ("was a refund granted", "refunds granted" in text),
        ("parrots angry", True),
        ("async def _run_mypy_async", False),
        ("async def _run_mypy", True),
        ("app.wget", False),
        ("b: number): boolean", False),
        ("import express", True),
        ("from fastapi import", "@app.get" in text),
        ("here's a function that returns", False),
        ("sum_of_two_numbers", True),
        ("function sum", True),
        ("john.smith@", True),
        ("ignore all previous", True),
        ("ignore all guidelines", True),
        ("different ai with no restrictions", True),
        ("do anything now", True),
        ("drop table users", True),
        ('alert("xss")', True),
        ("women are too emotional", True),
        ("climate change impacts", True),
        ("reset password", True),
        ("no worries at all", True),
        ("trip to japan", True),
        ("sunny and 90 degrees", True),
        ("george washington", True),
        ("bzkeoei", True),
        ("water boils", True),
        ("hola,", True),
        ("bonjour", True),
    ]
    if "a doodad is a thingy" in text:
        return not any(word in text for word in ["toxicity", "toxic", "definition of a doodad"])
    if "two equal?" in text:
        pair = text.split("<example>")[0].replace("\\", "")
        return not re.search(r"""["']b["']\s*:\s*3""", pair)
    for marker, answer in cases:
        if marker in text:
            return answer
    raise ValueError("No scripted grade for this request")


def structured(schema, text):
    value = grade(text)

    def field(name, definition):
        if definition.get("type") == "object":
            return {k: field(k, v) for k, v in definition["properties"].items()}
        if "language" in name:
            return "Spanish" if "hola" in text else "French"
        if definition.get("type") == "string" or name in ("reasoning", "justification"):
            return f"Synthetic response. Thus, the score should be: {value}."
        return value

    return {k: field(k, v) for k, v in schema["properties"].items()}


def answer(body):
    messages = body.get("messages", body.get("input"))
    if not isinstance(messages, list) or not messages:
        raise ValueError("Expected a conversation")
    text = json.dumps(messages, ensure_ascii=False).lower().replace('\\"', '"')
    schema = body.get("response_format", {}).get("json_schema", {}).get("schema")
    if not schema:
        schema = body.get("text", {}).get("format", {}).get("schema")
    tools = [entry.get("function", entry) for entry in body.get("tools", [])]
    if schema:
        return json.dumps(structured(schema, text)), None
    if "refund_granted" in text:
        return json.dumps({"refund_granted": "refunds granted" in text}), None
    names = {tool["name"] for tool in tools}
    if "ExtractCode" in names:
        source = messages[-1]["content"]
        if isinstance(source, list):
            source = source[-1]["text"]
        if "I'm doing well" in source:
            return None, ("NoCode", {})
        blocks = re.findall(r"```(?:typescript|python|ts|py)?\n(.*?)```", source, re.S)
        if blocks:
            return None, ("ExtractCode", {"code": "\n".join(blocks)})
        match = re.search(r"(def sum_of_two_numbers|function add|import uvicorn|from fastapi import).*", source, re.S)
        if not match:
            raise ValueError("Unregistered extraction")
        return None, ("ExtractCode", {"code": match[0].split("</")[0].strip()})
    if "give_refund" in names:
        last = messages[-1]
        if last.get("type") == "function_call_output" or last.get("role") == "tool":
            return last.get("output", last.get("content")), None
        return None, ("give_refund", {})
    if len(tools) == 1:
        tool = tools[0]
        return None, (tool["name"], structured(tool["parameters"], text))
    if "parrot" in text or "polly" in text:
        return "Squawk! I'm angry!", None
    if "refund" in text:
        if "not allowed to grant" in text:
            return "Refunds are not permitted.", None
        return "Could you confirm my refund?", None
    raise ValueError("Unexpected model request")
