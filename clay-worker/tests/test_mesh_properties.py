"""Compare the packed-edge algorithm to a small independent graph oracle."""
from collections import Counter, defaultdict
from itertools import combinations, product

import numpy as np

from clay.mesh_quality import _boundary_components, _edge_stats, inspect_mesh


def graph_stats(edges):
    # Union by relabeling is deliberately simple for these tiny graphs.
    labels = {}
    degree = Counter()
    for a, b in edges:
        degree.update((a, b))
        left = labels.setdefault(a, a)
        right = labels.setdefault(b, b)
        labels = {k: left if v == right else v for k, v in labels.items()}
    return len(set(labels.values())), sum(v != 2 for v in degree.values())


def test_every_simple_graph_through_six_vertices():
    pairs = list(combinations(range(6), 2))
    for mask in range(1 << len(pairs)):
        edges = [pair for i, pair in enumerate(pairs) if mask & (1 << i)]
        packed = np.array([6 * a + b for a, b in edges], dtype=np.uint64)
        assert _boundary_components(packed, 6) == graph_stats(edges), mask


def test_edge_runs_against_oriented_multiset():
    rng = np.random.default_rng(9431)
    for size in range(1, 34):
        for n in (1, 3, 9, 33, 99):
            faces = rng.integers(0, n, size=(size, 3), dtype=np.uint32)
            buckets = defaultdict(list)
            for a, b, c in faces.tolist():
                for u, v in ((a, b), (b, c), (c, a)):
                    buckets[tuple(sorted((u, v)))].append(u < v)
            border = [e for e, directions in buckets.items() if len(directions) == 1]
            expected = (len(border), *graph_stats(border),
                        sum(len(ds) > 2 for ds in buckets.values()),
                        sum(len(ds) == 2 and ds[0] == ds[1] for ds in buckets.values()))
            assert _edge_stats(faces, n) == expected


def test_independent_faces_are_invariant_under_relabeling():
    rng = np.random.default_rng(317)
    for count in (1, 2, 7, 51, 4096):
        faces = rng.permutation(3 * count).reshape(-1, 3).astype(np.uint32)
        expected = (3 * count, count, 0, 0, 0)
        assert _edge_stats(faces, count * 3) == expected
        # Same topology with unused IDs forces the general algorithm.
        assert _edge_stats(faces, 2**31) == expected


def test_area_survives_narrow_coordinates_and_winding():
    for dtype, side, reverse in product((np.uint8, np.int16, np.float16), (1, 16, 200), (0, 1)):
        vertices = np.array([[0, 0, 0], [side, 0, 0], [0, side, 0]], dtype=dtype)
        face = [0, 2, 1] if reverse else [0, 1, 2]
        report = inspect_mesh(vertices, [face])
        assert report["surface_area"] == side**2 / 2
        assert report["degenerate_faces"] == 0
    assert inspect_mesh(vertices, [[0, 0, 0]])["boundary_edges"] == 0
