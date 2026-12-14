from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.database import get_db
from app.models import Constellation, ConstellationEdge, Thought, User, WhiteboardNote
from app.services.clustering import recompute_constellations
from app.services.embeddings import embedding_service

router = APIRouter(prefix="/api", tags=["board"])


class ThoughtCreate(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=4000)


class ThoughtUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    pos_x: float | None = None
    pos_y: float | None = None


class NoteCreate(BaseModel):
    content: str = Field(min_length=1, max_length=1000)
    thought_id: UUID | None = None
    constellation_id: UUID | None = None
    pos_x: float = 0.0
    pos_y: float = 0.0
    color: str = Field(default="amber", max_length=24)


class NoteUpdate(BaseModel):
    content: str | None = Field(default=None, min_length=1, max_length=1000)
    pos_x: float | None = None
    pos_y: float | None = None
    color: str | None = Field(default=None, max_length=24)


class ThoughtOut(BaseModel):
    id: UUID
    user_id: UUID
    author_name: str
    is_mine: bool
    title: str
    description: str
    pos_x: float
    pos_y: float
    is_custom_pos: bool
    constellation_id: UUID | None
    created_at: datetime
    updated_at: datetime


class ConstellationOut(BaseModel):
    id: UUID
    name: str
    summary_keywords: list[str]
    avg_similarity: float
    color: str


class EdgeOut(BaseModel):
    id: UUID
    source_thought_id: UUID
    target_thought_id: UUID
    similarity: float
    band: str
    weight: float


class NoteOut(BaseModel):
    id: UUID
    thought_id: UUID | None
    constellation_id: UUID | None
    user_id: UUID
    author_name: str
    is_mine: bool
    content: str
    pos_x: float
    pos_y: float
    color: str
    created_at: datetime


class BoardOut(BaseModel):
    thoughts: list[ThoughtOut]
    constellations: list[ConstellationOut]
    edges: list[EdgeOut]
    notes: list[NoteOut]
    thresholds: dict[str, float]


@router.get("/board", response_model=BoardOut)
async def get_board(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BoardOut:
    settings = get_settings()
    thoughts = list(
        (
            await db.execute(
                select(Thought).options(selectinload(Thought.user)).order_by(Thought.created_at.asc())
            )
        ).scalars()
    )
    constellations = list(
        (await db.execute(select(Constellation).order_by(Constellation.created_at.asc()))).scalars()
    )
    edges = list((await db.execute(select(ConstellationEdge))).scalars())
    notes = list(
        (
            await db.execute(
                select(WhiteboardNote).options(selectinload(WhiteboardNote.user)).order_by(WhiteboardNote.created_at.asc())
            )
        ).scalars()
    )

    return BoardOut(
        thoughts=[
            ThoughtOut(
                id=t.id,
                user_id=t.user_id,
                author_name=t.user.display_name,
                is_mine=t.user_id == current_user.id,
                title=t.title,
                description=t.description,
                pos_x=t.pos_x,
                pos_y=t.pos_y,
                is_custom_pos=t.is_custom_pos,
                constellation_id=t.constellation_id,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in thoughts
        ],
        constellations=[
            ConstellationOut(
                id=c.id,
                name=c.name,
                summary_keywords=c.summary_keywords,
                avg_similarity=c.avg_similarity,
                color=c.color,
            )
            for c in constellations
        ],
        edges=[
            EdgeOut(
                id=e.id,
                source_thought_id=e.source_thought_id,
                target_thought_id=e.target_thought_id,
                similarity=e.similarity,
                band=e.band,
                weight=e.weight,
            )
            for e in edges
        ],
        notes=[
            NoteOut(
                id=n.id,
                thought_id=n.thought_id,
                constellation_id=n.constellation_id,
                user_id=n.user_id,
                author_name=n.user.display_name,
                is_mine=n.user_id == current_user.id,
                content=n.content,
                pos_x=n.pos_x,
                pos_y=n.pos_y,
                color=n.color,
                created_at=n.created_at,
            )
            for n in notes
        ],
        thresholds={
            "min_sim": settings.goldilocks_min_sim,
            "max_sim": settings.goldilocks_max_sim,
            "sweet_spot": settings.goldilocks_sweet_spot,
        },
    )


@router.post("/thoughts", response_model=ThoughtOut, status_code=status.HTTP_201_CREATED)
async def create_thought(
    payload: ThoughtCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ThoughtOut:
    settings = get_settings()
    vec = await embedding_service.embed_thought(payload.title, payload.description)

    thought = Thought(
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        embedding=vec,
        embedding_model=settings.embedding_model,
    )
    db.add(thought)
    await db.commit()
    await recompute_constellations(db)
    await db.refresh(thought)

    return ThoughtOut(
        id=thought.id,
        user_id=thought.user_id,
        author_name=current_user.display_name,
        is_mine=True,
        title=thought.title,
        description=thought.description,
        pos_x=thought.pos_x,
        pos_y=thought.pos_y,
        is_custom_pos=thought.is_custom_pos,
        constellation_id=thought.constellation_id,
        created_at=thought.created_at,
        updated_at=thought.updated_at,
    )


@router.patch("/thoughts/{thought_id}", response_model=ThoughtOut)
async def update_thought(
    thought_id: UUID,
    payload: ThoughtUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ThoughtOut:
    settings = get_settings()
    thought = (await db.execute(select(Thought).where(Thought.id == thought_id))).scalar_one_or_none()
    if not thought:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thought not found")
    if thought.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only edit your own thoughts")

    text_changed = False
    if payload.title is not None and payload.title.strip() != thought.title:
        thought.title = payload.title.strip()
        text_changed = True
    if payload.description is not None and payload.description.strip() != thought.description:
        thought.description = payload.description.strip()
        text_changed = True

    if payload.pos_x is not None and payload.pos_y is not None:
        thought.pos_x = payload.pos_x
        thought.pos_y = payload.pos_y
        thought.is_custom_pos = True

    if text_changed:
        thought.embedding = await embedding_service.embed_thought(thought.title, thought.description)
        thought.embedding_model = settings.embedding_model

    await db.commit()
    if text_changed:
        await recompute_constellations(db)
    await db.refresh(thought)

    return ThoughtOut(
        id=thought.id,
        user_id=thought.user_id,
        author_name=current_user.display_name,
        is_mine=True,
        title=thought.title,
        description=thought.description,
        pos_x=thought.pos_x,
        pos_y=thought.pos_y,
        is_custom_pos=thought.is_custom_pos,
        constellation_id=thought.constellation_id,
        created_at=thought.created_at,
        updated_at=thought.updated_at,
    )


@router.delete("/thoughts/{thought_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_thought(
    thought_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    thought = (await db.execute(select(Thought).where(Thought.id == thought_id))).scalar_one_or_none()
    if not thought:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thought not found")
    if thought.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own thoughts")

    await db.delete(thought)
    await db.commit()
    await recompute_constellations(db)


@router.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
async def create_note(
    payload: NoteCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NoteOut:
    note = WhiteboardNote(
        user_id=current_user.id,
        thought_id=payload.thought_id,
        constellation_id=payload.constellation_id,
        content=payload.content.strip(),
        pos_x=payload.pos_x,
        pos_y=payload.pos_y,
        color=payload.color,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)

    return NoteOut(
        id=note.id,
        thought_id=note.thought_id,
        constellation_id=note.constellation_id,
        user_id=note.user_id,
        author_name=current_user.display_name,
        is_mine=True,
        content=note.content,
        pos_x=note.pos_x,
        pos_y=note.pos_y,
        color=note.color,
        created_at=note.created_at,
    )


@router.patch("/notes/{note_id}", response_model=NoteOut)
async def update_note(
    note_id: UUID,
    payload: NoteUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NoteOut:
    note = (await db.execute(select(WhiteboardNote).where(WhiteboardNote.id == note_id))).scalar_one_or_none()
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if note.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only edit your own notes")

    if payload.content is not None:
        note.content = payload.content.strip()
    if payload.pos_x is not None and payload.pos_y is not None:
        note.pos_x = payload.pos_x
        note.pos_y = payload.pos_y
    if payload.color is not None:
        note.color = payload.color

    await db.commit()
    await db.refresh(note)

    return NoteOut(
        id=note.id,
        thought_id=note.thought_id,
        constellation_id=note.constellation_id,
        user_id=note.user_id,
        author_name=current_user.display_name,
        is_mine=True,
        content=note.content,
        pos_x=note.pos_x,
        pos_y=note.pos_y,
        color=note.color,
        created_at=note.created_at,
    )


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    note_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    note = (await db.execute(select(WhiteboardNote).where(WhiteboardNote.id == note_id))).scalar_one_or_none()
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if note.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own notes")

    await db.delete(note)
    await db.commit()
