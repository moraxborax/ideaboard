import math
from uuid import uuid4

from app.services.clustering import (
    build_goldilocks_clusters,
    compute_2d_positions,
    compute_goldilocks_weight,
)


def _unit_vec(angle_deg: float, dim: int = 8) -> list[float]:
    rad = math.radians(angle_deg)
    vec = [0.0] * dim
    vec[0] = math.cos(rad)
    vec[1] = math.sin(rad)
    return vec


def test_goldilocks_weight_peaks_at_sweet_spot():
    at_sweet = compute_goldilocks_weight(0.62, 0.45, 0.80, 0.62)
    near_min = compute_goldilocks_weight(0.46, 0.45, 0.80, 0.62)
    near_max = compute_goldilocks_weight(0.79, 0.45, 0.80, 0.62)
    assert at_sweet == 1.0
    assert at_sweet > near_min
    assert at_sweet > near_max


def test_goldilocks_band_separates_unrelated_helper_and_too_close():
    u1, u2, u3, u4 = uuid4(), uuid4(), uuid4(), uuid4()
    t1, t2, t3, t4 = uuid4(), uuid4(), uuid4(), uuid4()

    # cos(0) = 1.0
    # cos(50 deg) ~= 0.6428 -> Goldilocks helper!
    # cos(15 deg) ~= 0.9659 -> Too close (> 0.80)!
    # cos(85 deg) ~= 0.0872 -> Unrelated (< 0.45)!
    e1 = _unit_vec(0.0)
    e2 = _unit_vec(50.0)
    e3 = _unit_vec(15.0)
    e4 = _unit_vec(85.0)

    edges, clusters = build_goldilocks_clusters(
        thought_ids=[t1, t2, t3, t4],
        user_ids=[u1, u2, u3, u4],
        embeddings=[e1, e2, e3, e4],
        min_sim=0.45,
        max_sim=0.80,
        sweet_spot=0.62,
    )

    edge_map = {(min(e.source_id, e.target_id), max(e.source_id, e.target_id)): e for e in edges}

    pair_1_2 = edge_map[(min(t1, t2), max(t1, t2))]
    assert pair_1_2.band == "goldilocks"
    assert pair_1_2.weight > 0.8

    pair_1_3 = edge_map[(min(t1, t3), max(t1, t3))]
    assert pair_1_3.band == "too_close"
    assert pair_1_3.weight == 0.0

    # t4 is unrelated to t1 (0.087), t3 (0.342), and has ~0.819 with t2 (too_close)
    assert (min(t1, t4), max(t1, t4)) not in edge_map

    # t1 and t2 are grouped into a constellation; t1 and t3 are NOT grouped by their too_close edge
    assert any(set(c) == {t1, t2} for c in clusters)


def test_2d_positions_preserve_custom_positions():
    t1, t2, t3 = uuid4(), uuid4(), uuid4()
    custom = {t1: (412.5, -180.0)}
    positions = compute_2d_positions(
        embeddings=[_unit_vec(0), _unit_vec(45), _unit_vec(90)],
        existing_ids=[t1, t2, t3],
        custom_positions=custom,
    )
    assert positions[t1] == (412.5, -180.0)
    assert math.hypot(positions[t2][0] - positions[t3][0], positions[t2][1] - positions[t3][1]) >= 269.0
