import litellm


def ask(question: str) -> str:
    response = litellm.completion(
        model="gemini/gemini-2.5-flash", messages=[{"role": "user", "content": question}], timeout=30,
    )
    return response.choices[0].message.content
