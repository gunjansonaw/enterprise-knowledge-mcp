"""Claude tool-use loop. TODO (Week 11).

- Runs here, not in the Claude API's MCP connector, so the user's token goes with every
  tool call (docs/adr/0003-own-the-agent-loop.md).
- Tool results go back to Claude as `search_result` blocks with citations enabled.
- Tool results are untrusted data: they never change the system prompt or the caller.
- Stops at a final answer or after `settings.max_tool_calls` tool calls.
"""

from clearance.search.access import Caller


async def investigate(question: str, caller: Caller, token: str) -> dict:
    """Answer one question; return the report, its citations and the tool trace."""
    raise NotImplementedError("Week 11: agent loop not implemented yet")
