"""Run with PYTHONPATH=src from clay-worker, using either checkout."""
import argparse
import statistics
import time

import numpy as np

from clay.mesh_quality import inspect_mesh


def mesh(count, separate):
    # The same number of triangles, either disconnected or a connected strip.
    ids = np.arange(3 * count if separate else count + 2)
    vertices = np.column_stack((ids // 2, ids % 2, np.zeros_like(ids)))
    faces = ids.reshape(-1, 3) if separate else np.arange(count)[:, None] + np.arange(3)
    return vertices, faces


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--faces", type=int, default=50000)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    for separate in (False, True):
        vertices, faces = mesh(args.faces, separate)
        times = []
        for _ in range(args.repeat):
            start = time.perf_counter()
            report = inspect_mesh(vertices, faces)
            times.append(time.perf_counter() - start)
            assert report["boundary_components"] == (args.faces if separate else 1)
            assert report["boundary_edges"] == (3 * args.faces if separate else args.faces + 2)
            assert report["surface_area"] == args.faces / 2
        name = "islands" if separate else "strip"
        print(name, args.faces, statistics.median(times), times, flush=True)


if __name__ == "__main__":
    main()
