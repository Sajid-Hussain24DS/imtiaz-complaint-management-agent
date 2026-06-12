import logging
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


DB_PATH = Path(__file__).resolve().with_name("imtiaz_crm.db")
ORDER_ID_PATTERN = re.compile(r"\bPK[-\s]?\d+\b", re.IGNORECASE)
TAT_DAYS = 7

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger("complaint_agent")


def normalize_order_id(order_id: str | None) -> str | None:
    if not order_id:
        return None

    match = ORDER_ID_PATTERN.search(str(order_id))
    if not match:
        return None

    value = match.group(0).upper().replace(" ", "")
    if not value.startswith("PK-"):
        value = value.replace("PK", "PK-", 1)
    return value


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _customer_error(message: str, technical_message: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": "ERROR",
        "user_message": message,
    }
    if technical_message:
        result["technical_message"] = technical_message
    return result


def _parse_created_at(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return datetime.fromisoformat(value)


def search_processed_complaint(order_id: str) -> dict[str, Any]:
    normalized_order_id = normalize_order_id(order_id)
    if not normalized_order_id:
        return {
            "status": "INVALID_ORDER_ID",
            "user_message": "Please provide a valid order ID, for example PK-88421.",
        }

    logger.info("Searching processed complaint for order_id=%s", normalized_order_id)

    try:
        with _connect() as conn:
            row = conn.execute(
                """
                SELECT tickets, order_id, delivery_date, claim_date,
                       n_days_lapsed, decision, reason
                FROM user_complaint_processed
                WHERE UPPER(order_id) = UPPER(?)
                """,
                (normalized_order_id,),
            ).fetchone()

        if not row:
            return {
                "status": "NOT_FOUND",
                "order_id": normalized_order_id,
                "user_message": (
                    f"No processed complaint was found for {normalized_order_id}."
                ),
            }

        return {
            "status": "PROCESSED",
            "tickets": row["tickets"],
            "order_id": row["order_id"],
            "delivery_date": row["delivery_date"],
            "claim_date": row["claim_date"],
            "n_days_lapsed": row["n_days_lapsed"],
            "decision": row["decision"],
            "reason": row["reason"],
            "user_message": (
                f"Complaint {row['order_id']} was {row['decision']}. "
                f"Reason: {row['reason']}"
            ),
        }

    except sqlite3.Error as exc:
        logger.exception("Error while searching processed complaint")
        return _customer_error(
            "We are sorry, we are unable to check complaint status right now. Please try again later.",
            str(exc),
        )


def search_pending_complaint(order_id: str) -> dict[str, Any]:
    normalized_order_id = normalize_order_id(order_id)
    if not normalized_order_id:
        return {
            "status": "INVALID_ORDER_ID",
            "user_message": "Please provide a valid order ID, for example PK-88421.",
        }

    logger.info("Searching pending complaint for order_id=%s", normalized_order_id)

    try:
        with _connect() as conn:
            row = conn.execute(
                """
                SELECT order_id, complaint_raw_text, created_at
                FROM user_complaint_pending
                WHERE UPPER(order_id) = UPPER(?)
                """,
                (normalized_order_id,),
            ).fetchone()

        if not row:
            return {
                "status": "NOT_FOUND",
                "order_id": normalized_order_id,
            }

        created_dt = _parse_created_at(row["created_at"])
        due_date = created_dt + timedelta(days=TAT_DAYS)

        return {
            "status": "PENDING",
            "order_id": row["order_id"],
            "complaint_raw_text": row["complaint_raw_text"],
            "created_at": row["created_at"],
            "TAT_days": TAT_DAYS,
            "due_date": due_date.strftime("%Y-%m-%d %H:%M:%S"),
            "user_message": (
                f"A complaint for {row['order_id']} is already pending. "
                f"The expected review date is {due_date:%Y-%m-%d}."
            ),
        }

    except (sqlite3.Error, ValueError) as exc:
        logger.exception("Error while searching pending complaint")
        return _customer_error(
            "We are sorry, we are unable to check pending complaints right now. Please try again later.",
            str(exc),
        )


def insert_pending_complaint(order_id: str, complaint_raw_text: str) -> dict[str, Any]:
    normalized_order_id = normalize_order_id(order_id)
    clean_text = (complaint_raw_text or "").strip()

    if not normalized_order_id:
        return {
            "status": "INVALID_ORDER_ID",
            "user_message": "Please provide a valid order ID, for example PK-88421.",
        }

    if not clean_text:
        return {
            "status": "MISSING_COMPLAINT_TEXT",
            "order_id": normalized_order_id,
            "user_message": "Please share the complaint details before I register it.",
        }

    processed_result = search_processed_complaint(normalized_order_id)
    if processed_result["status"] == "PROCESSED":
        return {
            "status": "ALREADY_PROCESSED",
            "order_id": normalized_order_id,
            "existing_complaint": processed_result,
            "user_message": (
                f"A processed complaint already exists for {normalized_order_id}. "
                f"Decision: {processed_result['decision']}. Reason: {processed_result['reason']}"
            ),
        }

    if processed_result["status"] == "ERROR":
        return processed_result

    pending_result = search_pending_complaint(normalized_order_id)
    if pending_result["status"] == "PENDING":
        return {
            "status": "ALREADY_PENDING",
            "order_id": normalized_order_id,
            "existing_complaint": pending_result,
            "user_message": pending_result["user_message"],
        }

    if pending_result["status"] == "ERROR":
        return pending_result

    created_at = datetime.now()
    due_date = created_at + timedelta(days=TAT_DAYS)

    logger.info("Registering pending complaint for order_id=%s", normalized_order_id)

    try:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO user_complaint_pending (order_id, complaint_raw_text, created_at)
                VALUES (?, ?, ?)
                """,
                (
                    normalized_order_id,
                    clean_text,
                    created_at.strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()

        return {
            "status": "SUCCESS",
            "order_id": normalized_order_id,
            "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "TAT_days": TAT_DAYS,
            "due_date": due_date.strftime("%Y-%m-%d %H:%M:%S"),
            "user_message": (
                f"Complaint for {normalized_order_id} has been added to the pending queue. "
                f"The expected review date is {due_date:%Y-%m-%d}."
            ),
        }

    except sqlite3.Error as exc:
        logger.exception("Error inserting pending complaint")
        return _customer_error(
            "We are sorry, we are unable to register this complaint right now. Please try again later.",
            str(exc),
        )
