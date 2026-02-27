"""
File parser utilities for KNOT.
Extracts text from PDFs, Slack JSON exports, CSVs, and plain text files.
"""
import json
import csv
import io
from typing import Tuple


def parse_file(content: bytes, filename: str) -> Tuple[str, str]:
    """
    Parse a file and extract its text content.
    Returns: (text_content, file_type)
    """
    lower = filename.lower()

    if lower.endswith(".pdf"):
        return _parse_pdf(content), "pdf"
    elif lower.endswith(".json"):
        return _parse_json(content), "json"
    elif lower.endswith(".csv"):
        return _parse_csv(content), "csv"
    elif lower.endswith(".txt") or lower.endswith(".md"):
        return content.decode("utf-8", errors="replace"), "text"
    else:
        # Try to decode as text
        try:
            return content.decode("utf-8", errors="replace"), "text"
        except Exception:
            return f"[Unable to parse file: {filename}]", "unknown"


def _parse_pdf(content: bytes) -> str:
    """Extract text from PDF bytes using PyPDF2."""
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(io.BytesIO(content))
        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        return "\n\n".join(text_parts) if text_parts else "[No text could be extracted from this PDF]"
    except Exception as e:
        return f"[PDF parsing error: {str(e)}]"


def _parse_json(content: bytes) -> str:
    """Parse JSON, handling Slack exports specifically."""
    try:
        data = json.loads(content.decode("utf-8", errors="replace"))

        # Handle Slack export format (list of messages)
        if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
            # Check if it looks like Slack
            if "text" in data[0] or "user" in data[0]:
                return _parse_slack_messages(data)

        # Generic JSON: pretty-print
        return json.dumps(data, indent=2, default=str)
    except json.JSONDecodeError as e:
        return f"[JSON parsing error: {str(e)}]"


def _parse_slack_messages(messages: list) -> str:
    """Convert Slack message list to readable text."""
    lines = []
    for msg in messages:
        user = msg.get("user", msg.get("username", "Unknown"))
        text = msg.get("text", "")
        ts = msg.get("ts", "")
        if text:
            lines.append(f"[{ts}] {user}: {text}")
    return "\n".join(lines) if lines else "[No messages found in Slack export]"


def _parse_csv(content: bytes) -> str:
    """Parse CSV into readable text."""
    try:
        text = content.decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(text))
        rows = list(reader)
        if not rows:
            return "[Empty CSV file]"

        # Format as readable table
        header = rows[0]
        lines = [", ".join(header)]
        lines.append("-" * 40)
        for row in rows[1:]:
            entry_parts = []
            for i, val in enumerate(row):
                if i < len(header) and val.strip():
                    entry_parts.append(f"{header[i]}: {val}")
            if entry_parts:
                lines.append("; ".join(entry_parts))

        return "\n".join(lines)
    except Exception as e:
        return f"[CSV parsing error: {str(e)}]"
