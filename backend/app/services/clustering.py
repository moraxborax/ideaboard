import math
import re
from collections import Counter
from dataclasses import dataclass
from uuid import UUID

import networkx as nx
import numpy as np
from sklearn.decomposition import PCA
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Constellation, ConstellationEdge, Thought

CONSTELLATION_PALETTE = [
    "#38bdf8",  # sky
    "#a78bfa",  # violet
    "#34d399",  # emerald
    "#fbbf24",  # amber
    "#fb7185",  # rose
    "#2dd4bf",  # teal
    "#818cf8",  # indigo
    "#f472b6",  # pink
]

STOPWORDS = {
    "about", "after", "again", "against", "all", "also", "and", "another", "any",
    "are", "around", "because", "been", "before", "being", "between", "both", "build",
    "building", "but", "can", "could", "does", "doing", "done", "each", "even", "for",
    "from", "get", "getting", "good", "have", "having", "help", "here", "how", "idea",
    "ideas", "into", "just", "like", "make", "making", "many", "more", "most", "much",
    "need", "not", "now", "off", "only", "other", "our", "out", "over", "own", "people",
    "really", "same", "should", "some", "someone", "something", "such", "than", "that",
    "the", "their", "them", "then", "there", "these", "they", "thing", "things", "think",
    "thinking", "this", "those", "thought", "thoughts", "through", "use", "used", "using",
    "very", "want", "way", "what", "when", "where", "which", "while", "who", "why",
    "will", "with", "work", "working", "would", "you", "your",
}


@dataclass
class EdgeCandidate:
    source_id: UUID
    target_id: UUID
    similarity: float
    band: str  # "goldilocks" | "too_close"
    weight: float
    cross_user: bool


def compute_goldilocks_weight(
    similarity: float,
    min_sim: float,
    max_sim: float,
    sweet_spot: float,
) -> float:
    half_span = max(sweet_spot - min_sim, max_sim - sweet_spot, 1e-6)
    dist = abs(similarity - sweet_spot) / half_span
    return round(max(0.15, min(1.0, 1.0 - 0.85 * dist)), 4)


def extract_keywords(texts: list[str], limit: int = 3) -> list[str]:
    counts: Counter[str] = Counter()
    for text in texts:
        tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,}", text.lower())
        for tok in tokens:
            if tok not in STOPWORDS:
                counts[tok] += 1
    return [word for word, _ in counts.most_common(limit)]


def format_constellation_name(keywords: list[str], fallback_idx: int) -> str:
    if not keywords:
        return f"Cluster {fallback_idx}"
    pretty = [kw.capitalize() for kw in keywords[:3]]
    if len(pretty) == 1:
        return pretty[0]
    if len(pretty) == 2:
        return f"{pretty[0]} & {pretty[1]}"
    return f"{pretty[0]}, {pretty[1]} & {pretty[2]}"


def compute_2d_positions(
    embeddings: list[list[float]],
    existing_ids: list[UUID],
    custom_positions: dict[UUID, tuple[float, float]],
) -> dict[UUID, tuple[float, float]]:
    n = len(embeddings)
    if n == 0:
        return {}

    coords = np.zeros((n, 2), dtype=np.float64)
    if n == 1:
        coords[0] = [0.0, 0.0]
    elif n == 2:
        coords[0] = [-240.0, 0.0]
        coords[1] = [240.0, 0.0]
    else:
        mat = np.asarray(embeddings, dtype=np.float64)
        pca = PCA(n_components=2, random_state=42)
        projected = pca.fit_transform(mat)
        max_abs = np.max(np.abs(projected), axis=0)
        max_abs[max_abs < 1e-6] = 1.0
        coords[:, 0] = (projected[:, 0] / max_abs[0]) * 780.0
        coords[:, 1] = (projected[:, 1] / max_abs[1]) * 520.0

    # Lock custom positions before collision repulsion
    locked = set()
    for idx, tid in enumerate(existing_ids):
        if tid in custom_positions:
            coords[idx] = custom_positions[tid]
            locked.add(idx)

    # Light collision repulsion so star cards do not overlap
    min_dist = 270.0
    for _ in range(35):
        moved = False
        for i in range(n):
            for j in range(i + 1, n):
                dx = coords[j, 0] - coords[i, 0]
                dy = coords[j, 1] - coords[i, 1]
                dist = math.hypot(dx, dy)
                if dist < 1e-3:
                    dx, dy, dist = 1.0, 0.5, math.hypot(1.0, 0.5)
                if dist < min_dist:
                    push = (min_dist - dist) * 0.5
                    ux, uy = dx / dist, dy / dist
                    if i not in locked:
                        coords[i, 0] -= ux * push
                        coords[i, 1] -= uy * push
                    if j not in locked:
                        coords[j, 0] += ux * push
                        coords[j, 1] += uy * push
                    moved = True
        if not moved:
            break

    return {
        tid: (round(float(coords[idx, 0]), 2), round(float(coords[idx, 1]), 2))
        for idx, tid in enumerate(existing_ids)
    }


def build_goldilocks_clusters(
    thought_ids: list[UUID],
    user_ids: list[UUID],
    embeddings: list[list[float]],
    min_sim: float,
    max_sim: float,
    sweet_spot: float,
    max_cluster_size: int = 6,
) -> tuple[list[EdgeCandidate], list[list[UUID]]]:
    n = len(thought_ids)
    if n < 2:
        return [], []

    mat = np.asarray(embeddings, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms < 1e-9] = 1.0
    mat = mat / norms
    sim_matrix = mat @ mat.T

    edges: list[EdgeCandidate] = []
    graph = nx.Graph()
    for tid in thought_ids:
        graph.add_node(tid)

    for i in range(n):
        for j in range(i + 1, n):
            sim = float(sim_matrix[i, j])
            cross_user = user_ids[i] != user_ids[j]
            if min_sim <= sim <= max_sim:
                weight = compute_goldilocks_weight(sim, min_sim, max_sim, sweet_spot)
                edges.append(
                    EdgeCandidate(
                        source_id=thought_ids[i],
                        target_id=thought_ids[j],
                        similarity=round(sim, 4),
                        band="goldilocks",
                        weight=weight,
                        cross_user=cross_user,
                    )
                )
                graph_weight = weight if cross_user else weight * 0.25
                graph.add_edge(thought_ids[i], thought_ids[j], weight=graph_weight)
            elif sim > max_sim:
                edges.append(
                    EdgeCandidate(
                        source_id=thought_ids[i],
                        target_id=thought_ids[j],
                        similarity=round(sim, 4),
                        band="too_close",
                        weight=0.0,
                        cross_user=cross_user,
                    )
                )

    if graph.number_of_edges() == 0:
        return edges, []

    raw_communities = nx.community.greedy_modularity_communities(graph, weight="weight")
    clusters: list[list[UUID]] = []

    for comm in raw_communities:
        members = list(comm)
        if len(members) < 2:
            continue
        if len(members) <= max_cluster_size:
            clusters.append(members)
        else:
            # Split oversized community into bounded chunks by highest-degree seed
            sub = graph.subgraph(members).copy()
            remaining = set(members)
            while len(remaining) >= 2:
                seed = max(remaining, key=lambda node: sub.degree(node, weight="weight"))
                neighbors = sorted(
                    [nbr for nbr in sub.neighbors(seed) if nbr in remaining],
                    key=lambda nbr: sub[seed][nbr]["weight"],
                    reverse=True,
                )
                group = [seed] + neighbors[: max_cluster_size - 1]
                if len(group) >= 2:
                    clusters.append(group)
                for node in group:
                    remaining.discard(node)

    return edges, clusters


async def recompute_constellations(db: AsyncSession) -> None:
    settings = get_settings()
    thoughts = list(
        (
            await db.execute(
                select(Thought).where(Thought.embedding.is_not(None)).order_by(Thought.created_at.asc())
            )
        ).scalars()
    )

    await db.execute(delete(ConstellationEdge))
    for t in thoughts:
        t.constellation_id = None

    if not thoughts:
        await db.execute(delete(Constellation))
        await db.commit()
        return

    thought_ids = [t.id for t in thoughts]
    user_ids = [t.user_id for t in thoughts]
    embeddings = [list(t.embedding) for t in thoughts if t.embedding is not None]
    thought_by_id = {t.id: t for t in thoughts}

    custom_positions = {
        t.id: (t.pos_x, t.pos_y) for t in thoughts if t.is_custom_pos
    }
    positions = compute_2d_positions(embeddings, thought_ids, custom_positions)
    for t in thoughts:
        if not t.is_custom_pos and t.id in positions:
            t.pos_x, t.pos_y = positions[t.id]

    edges, clusters = build_goldilocks_clusters(
        thought_ids=thought_ids,
        user_ids=user_ids,
        embeddings=embeddings,
        min_sim=settings.goldilocks_min_sim,
        max_sim=settings.goldilocks_max_sim,
        sweet_spot=settings.goldilocks_sweet_spot,
    )

    for edge in edges:
        db.add(
            ConstellationEdge(
                source_thought_id=edge.source_id,
                target_thought_id=edge.target_id,
                similarity=edge.similarity,
                band=edge.band,
                weight=edge.weight,
            )
        )

    await db.flush()
    await db.execute(delete(Constellation))

    for idx, member_ids in enumerate(clusters):
        member_thoughts = [thought_by_id[mid] for mid in member_ids]
        texts = [f"{t.title} {t.description}" for t in member_thoughts]
        keywords = extract_keywords(texts, limit=3)
        name = format_constellation_name(keywords, idx + 1)

        member_set = set(member_ids)
        group_sims = [
            e.similarity
            for e in edges
            if e.band == "goldilocks" and e.source_id in member_set and e.target_id in member_set
        ]
        avg_sim = round(sum(group_sims) / len(group_sims), 4) if group_sims else 0.0

        constellation = Constellation(
            name=name,
            summary_keywords=keywords,
            avg_similarity=avg_sim,
            color=CONSTELLATION_PALETTE[idx % len(CONSTELLATION_PALETTE)],
        )
        db.add(constellation)
        await db.flush()

        for t in member_thoughts:
            t.constellation_id = constellation.id

    await db.commit()
