import json
from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from database.db_helper import (
    insert_pending_complaint,
    search_pending_complaint,
    search_processed_complaint,
)


class SearchComplaintInput(BaseModel):
    order_id: str = Field(
        ...,
        description="Customer order ID to search, for example PK-88421.",
    )


class RegisterPendingComplaintInput(BaseModel):
    order_id: str = Field(
        ...,
        description="Customer order ID, for example PK-99999.",
    )
    complaint_raw_text: str = Field(
        ...,
        description=(
            "The customer's complaint details in their own words. "
            "Do not invent details if the customer has not provided them."
        ),
    )


def _as_tool_json(result: dict[str, Any]) -> str:
    return json.dumps(result, ensure_ascii=True)


@tool(args_schema=SearchComplaintInput)
def search_complaint(order_id: str) -> str:
    """
    Search for an existing complaint by order ID.

    Use this when the customer asks about status, approval, rejection, refund,
    reason, or whether a complaint already exists. This tool checks processed
    complaints first and pending complaints second.
    """

    processed_result = search_processed_complaint(order_id)
    if processed_result["status"] != "NOT_FOUND":
        return _as_tool_json(processed_result)

    pending_result = search_pending_complaint(order_id)
    if pending_result["status"] != "NOT_FOUND":
        return _as_tool_json(pending_result)

    return _as_tool_json(
        {
            "status": "NOT_FOUND",
            "order_id": processed_result.get("order_id", order_id),
            "user_message": (
                "No existing complaint was found for this order ID. "
                "Ask the customer if they would like to register a new complaint."
            ),
        }
    )


@tool(args_schema=RegisterPendingComplaintInput)
def register_pending_complaint(order_id: str, complaint_raw_text: str) -> str:
    """
    Register a new customer complaint in the pending queue.

    Only use this when the customer has provided both a valid order ID and
    complaint details. If either value is missing, ask a follow-up question
    instead of calling this tool.
    """

    return _as_tool_json(insert_pending_complaint(order_id, complaint_raw_text))
