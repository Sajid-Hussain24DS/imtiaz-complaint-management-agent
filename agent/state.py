from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    messages: Annotated[list[Any], add_messages]
    order_id: str | None
    complaint_raw_text: str | None
    last_tool_status: str | None
