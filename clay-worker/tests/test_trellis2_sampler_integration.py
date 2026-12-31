"""CPU contract test with Microsoft's pinned sampler and sparse tensor implementation."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from clay.gpu_backend.multiview import condition_reference_views


@pytest.mark.parametrize("mode", ["stochastic", "multidiffusion"])
@pytest.mark.parametrize("sparse", [False, True])
def test_upstream_euler_multiview(monkeypatch, mode, sparse):
    if not os.getenv("TRELLIS2_TEST_SOURCE"):
        pytest.skip("Set TRELLIS2_TEST_SOURCE to the pinned TRELLIS.2 checkout")
    root = Path(os.environ["TRELLIS2_TEST_SOURCE"]) / "trellis2"
    monkeypatch.syspath_prepend(str(root / "pipelines"))
    monkeypatch.syspath_prepend(str(root / "modules"))
    monkeypatch.setenv("SPARSE_CONV_BACKEND", "none")
    import torch
    from samplers import FlowEulerGuidanceIntervalSampler
    from sparse.basic import SparseTensor

    names = ("sparse_structure_sampler", "shape_slat_sampler", "tex_slat_sampler")
    pipe = SimpleNamespace(
        **{name: FlowEulerGuidanceIntervalSampler(sigma_min=1e-5) for name in names}
    )
    pipe.preprocess_image = lambda image: image
    pipe.get_cond = lambda images, resolution, include_neg_cond=True: {
        "cond": images[0],
        "neg_cond": 0,
    }
    noise = torch.zeros(2, 3)
    if sparse:
        coords = torch.tensor([[0, 0, 0, 0], [0, 1, 1, 1]], dtype=torch.int32)
        noise = SparseTensor(noise, coords)
    calls = []

    def model(x, t, cond, **kwargs):
        calls.append(cond)
        return x * 0 + float(cond)

    sampler = pipe.shape_slat_sampler
    with condition_reference_views(pipe, [4, 7], mode):
        result = sampler.sample(
            model, noise, **pipe.get_cond([1], 1024), steps=3, guidance_strength=2, verbose=False
        ).samples
    assert calls == ([1, 0, 4, 0, 7, 0] * (3 if mode == "multidiffusion" else 1))
    if sparse:
        assert torch.equal(result.coords, coords)
        result = result.feats
    torch.testing.assert_close(result, torch.full_like(result, -8.0))
