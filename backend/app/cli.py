import asyncio
from sqlalchemy import select

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models import Thought
from app.services.clustering import recompute_constellations
from app.services.embeddings import embedding_service


async def reembed_all() -> None:
    settings = get_settings()
    await embedding_service.ensure_loaded()
    async with AsyncSessionLocal() as db:
        thoughts = list((await db.execute(select(Thought))).scalars())
        for t in thoughts:
            t.embedding = await embedding_service.embed_thought(t.title, t.description)
            t.embedding_model = settings.embedding_model
        await db.commit()
        await recompute_constellations(db)
        print(f"Re-embedded {len(thoughts)} thoughts with {settings.embedding_model}")


if __name__ == "__main__":
    asyncio.run(reembed_all())
