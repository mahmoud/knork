"""Imports nothing from litellm: not an importer."""
from app.llm import complete


def answer(question: str) -> str:
    return complete("gemini/flash", [{"role": "user", "content": question}]).choices[0].message.content
