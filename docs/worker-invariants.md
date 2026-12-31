# Worker performance and correctness checks

Baseline `dce5516`. The measurements cover CPU mesh inspection. They exclude model loading, inference, network traffic, Blender and queue latency.

## Reproduce

Use Python 3.12 with the project's development dependencies. Set `CLAY_BLENDER` to the Blender executable and `TRELLIS2_TEST_SOURCE` to the TRELLIS.2 checkout pinned in the Clay Dockerfile for the optional integration tests.

```sh
python -m pip install './clay-worker[dev,postprocess]' z3-solver==4.13.4.0
scripts/test-workers.sh
python tests/prove_worker_contracts.py

cd clay-worker
base=$(mktemp -d)
mkdir "$base/clay"
git show dce5516:clay-worker/src/clay/mesh_quality.py > "$base/clay/mesh_quality.py"
for source in "$base" src; do
  PYTHONPATH="$source" python benchmarks/mesh_boundaries.py --faces 50000
done
```

## CPU results

Wall-clock medians in milliseconds for the complete `inspect_mesh` call, without UVs. Each pair used identical arrays. For the first three rows the order alternated over six runs per version. The final row used three runs per version.

| Mesh | Faces | Baseline | Updated |
| --- | ---: | ---: | ---: |
| Disjoint triangles | 50,000 | 1,054.48 | 2.98 |
| Connected strip | 50,000 | 21.18 | 18.74 |
| Connected strip | 300,000 | 144.01 | 146.51 |
| Disjoint triangles | 300,000 | 43,255.10 | 23.64 |

The fast path requires exactly one use of each vertex ID after filtering degenerate faces and applying the UV mapping. With three unique IDs per triangle, no two faces share a vertex. Each face contributes one connected cycle, three boundary edges and no junctions. The histogram is allocated only when the vertex count equals the number of corners. For shared vertices, sorted edge runs give incidence counts directly. Removing each component seed with `popitem` avoids repeatedly scanning deleted dictionary entries. The larger connected strip measured about 1.7% slower. No end-to-end speedup is inferred.

## What is proved

[Z3 checks](../tests/prove_worker_contracts.py) refute the negation of each of five claims over integer models. A timeout or unknown result fails the script. These proofs assume the stated input domains and the correspondence of the formulas to the Python implementation.

- For ordered endpoints in a vertex domain of size 1 through 2³¹ and a one-bit direction, the packed edge fits in 64 bits and the encoding is injective.
- For seeds from −2⁶³ through 2⁶⁴−1 and up to four samples, one wrap keeps all output seeds in range and no two coincide modulo 2⁶⁴.
- For 4 through 64 output frames, clamping the two phase boundaries leaves at least one startup frame, one active frame and two recovery frames, regardless of the initial rounding.

[Graph properties](../clay-worker/tests/test_mesh_properties.py) exhaust all 32,768 undirected simple graphs on six labeled vertices. Only vertices incident to an edge count as boundary vertices. A separate generated multiset check covers repeated edges, self-loops and winding. The finite checks do not establish unrestricted equivalence.

## Regression map and counterexamples

| History or feature | Example or invariant | Executable check |
| --- | --- | --- |
| Model staging and cache repair, 564ba5b and de2c9e6 | Receiving three of four expected bytes used to leave a file that a later three-byte request would reuse. A failed transfer must preserve the previous destination. | [Download splits and failure modes](../tests/test_worker_properties.py), [snapshot repair](../tests/test_gguf_models.py) |
| Memory diagnostics, 0c4bf9c | A truncated cgroup line or superscript digit used to raise during sampling. Valid counters must survive. | [Partial Linux counters](../tests/test_worker_properties.py) |
| Generation controls, e8caeed and 4427fc7 | Reject reversed guidance intervals, invalid types and out-of-range budgets. | [Input domains](../tests/test_worker_properties.py) |
| GLB delivery, de2c9e6 and db7be2e | A count of −3 passed the divisibility check. An accessor index of −1 selected the last Python list element. Check positive integer counts, inline thresholds, object keys and seed wrap. | [GLB properties](../tests/test_worker_properties.py), [multi-sample delivery](../tests/test_worker.py) |
| Clay, 3b0a27f | A right triangle with legs 16 in uint8 had area zero because its cross product wrapped. Expected area is 128. | [Mesh properties](../clay-worker/tests/test_mesh_properties.py) |
| Video, 3e0e3b2 | Every supported source length and FPS pair yields ordered samples. The three phase durations telescope to the total and preserve impact and recovery cues. | [Frame timing](../hunyuan-video-worker/test_sprites.py) |
| Audio, 469fccc, 103de2e and e4d5324 | Reject a positive interval that rounds to zero latent steps. Reject unencodable or NUL-containing prompts before touching weights or storage. | [Unified audio](../stable-audio-cpu-benchmark/test_unified.py), [SFX domains](../stable-audio-sfx-cpu/test_sfx.py) |

## Limits

The cache publication guarantee assumes atomic same-filesystem replacement. An existing file with different bytes of the same length still passes the warm cache size check. Rehashing multi-gigabyte files on every request would require separate startup measurements. A UV area sum below one can still hide overlapping triangles. The report checks area, not pairwise intersection.

Historical Gradio launcher fixes such as 09f5275 concern removed entrypoints. Docker builds, GPU kernels, remote volume semantics, real model output and deployment behavior require separate environments. This inventory covers selected contracts in the available Git history. It does not establish that all historical bugs or all worker invariants are covered.
