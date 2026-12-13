import os
import sqlite3
import json
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "comments.db"
DB_PATH.parent.mkdir(exist_ok=True)


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS comments (
                comment_id TEXT PRIMARY KEY,
                author TEXT,
                content TEXT,
                status TEXT,
                ai_reply TEXT,
                error TEXT,
                created_at TEXT
            )
        """)


@tool
def platform_information():
    """Return verified information about DELTA."""
    return (
        "DELTA Motorsport Intelligence provides "
        "Formula 1 race analytics, machine learning, "
        "computer vision and document question answering."
    )


@tool
def strategy_information():
    """Explain basic Formula 1 strategy concepts."""
    return {
        "undercut": "Pit earlier to gain time on fresh tyres.",
        "overcut": "Stay out longer to gain a strategic advantage.",
        "stint": "A continuous period using one set of tyres.",
        "degradation": "Reduction in tyre performance over time."
    }


def generate_reply(content):

    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash"),
        temperature=0.3
    )

    agent = create_agent(
        model=model,
        tools=[
            platform_information,
            strategy_information
        ],
        system_prompt=(
            "You are the DELTA Motorsport AI assistant. "
            "Answer professionally in the user's language. "
            "Use tools when relevant. "
            "Never invent race results or statistics."
        )
    )

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": content}
        ]
    })

    reply = result["messages"][-1].content

    if isinstance(reply, str):
        return reply

    return "\n".join(
        part.get("text", "")
        for part in reply
        if isinstance(part, dict)
    )


def save_comment(comment_id, author, content):
    init_db()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute("""
            INSERT OR IGNORE INTO comments
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            comment_id,
            author,
            content,
            "pending",
            None,
            None,
            datetime.now().isoformat()
        ))

        return cursor.rowcount > 0


def process_comment(comment_id, content):

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE comments SET status=? WHERE comment_id=?",
            ("processing", comment_id)
        )

    try:
        reply = generate_reply(content)

        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("""
                UPDATE comments
                SET status=?, ai_reply=?
                WHERE comment_id=?
            """, (
                "completed", reply, comment_id
            ))

    except Exception as e:

        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("""
                UPDATE comments
                SET status=?, error=?
                WHERE comment_id=?
            """, (
                "failed",
                type(e).__name__,
                comment_id
            ))


def get_comments():
    init_db()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT * FROM comments
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(row) for row in rows]