"""Model-facing MCP text field projection preserves distinct information."""

import json

import pytest
from mcp.types import CallToolResult, TextContent

from tools.mcp.handlers import _render_call_tool_result
from tools.mcp.schema import _MCP_HARD_RESULT_CAP_CHARS


def _reply(texts: list[str], structured: dict) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=text) for text in texts],
        structuredContent=structured,
        _meta={"vendor.example/revision": "r1"},
    )


def test_model_gets_one_page_and_the_plugin_keeps_the_typed_field():
    body = "A line of Markdown.\n" * 500
    data = {"page": "Example", "revision": "r1", "text": body}
    reply = _reply([body, "[revision r1]"], data)

    rendered = _render_call_tool_result(reply, "example", for_model=True)
    payload = json.loads(rendered)
    assert payload["result"] == body + "\n[revision r1]"
    assert rendered.count(json.dumps(body)[1:-1]) == 1
    assert payload["structuredContent"]["page"] == "Example"
    assert payload["structuredContent"]["revision"] == "r1"
    assert "result" in payload["structuredContent"]["text"]
    assert payload["_meta"] == {"vendor.example/revision": "r1"}
    assert reply.structured_content == data
    assert reply.content[0].text == body
    plugin_payload = json.loads(_render_call_tool_result(reply, "example"))
    assert plugin_payload["structuredContent"] == data


@pytest.mark.parametrize(
    ("texts", "field"),
    [
        (["summary"], "full text"),
        (["same "], "same"),
        (["same\U000e0041"], "same\U000e0041"),
        (["same", "same"], "same"),
        (["same"], ["same"]),
        ([" ", "revision"], " "),
        (["summary contains same"], "same"),
    ],
)
def test_ambiguous_or_distinct_fields_remain_unchanged(texts, field):
    data = {"text": field, "metadata": {"text": "other"}}
    result = json.loads(_render_call_tool_result(_reply(texts, data), "example", for_model=True))
    assert result["structuredContent"] == data


def test_middle_text_removed_by_the_render_cap_still_has_structured_copy():
    body = "only complete page copy"
    pad = "x" * _MCP_HARD_RESULT_CAP_CHARS
    reply = _reply([pad, body, pad], {"text": body, "revision": "r1"})
    result = json.loads(_render_call_tool_result(reply, "example", for_model=True))
    assert body not in result["result"]
    assert result["structuredContent"]["text"] == body


def test_unmodified_nested_text_and_existing_sdk_wrapper_projection():
    nested = {"metadata": {"text": "same"}, "page": "example"}
    result = json.loads(_render_call_tool_result(_reply(["same"], nested), "example", for_model=True))
    assert result["structuredContent"] == nested
    result = json.loads(_render_call_tool_result(_reply(["same"], {"result": "same"}), "example", for_model=True))
    assert result["result"] == "same"
    assert "structuredContent" not in result
