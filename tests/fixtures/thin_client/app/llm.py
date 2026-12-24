"""The one place this app talks to chat models."""
import asyncio

import litellm


def is_transient(exc: Exception) -> bool:
    return isinstance(exc, (litellm.Timeout, litellm.APIConnectionError))


def complete(model: str, messages: list, **extra):
    limit = litellm.get_max_tokens(model)
    return litellm.completion(model=model, messages=messages, max_tokens=limit, **extra)


async def complete_in_thread(kwargs: dict):
    return await asyncio.to_thread(litellm.completion, **kwargs)


def known(model: str) -> bool:
    return bool(litellm.model_cost.get(model))
