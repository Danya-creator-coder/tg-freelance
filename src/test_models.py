import asyncio

from openai import AsyncOpenAI

from src.config import settings


async def main():
    c = AsyncOpenAI(api_key=settings.groq_api_key, base_url="https://api.groq.com/openai/v1")
    models = await c.models.list()
    for m in sorted(models.data, key=lambda x: x.id):
        print(m.id)


asyncio.run(main())