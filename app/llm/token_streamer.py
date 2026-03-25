"""
Stream tokens from OpenAI.
"""

from openai import AsyncOpenAI

client = AsyncOpenAI()


async def stream_response(prompt):

    stream = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        stream=True
    )

    async for chunk in stream:
        yield chunk.choices[0].delta.content