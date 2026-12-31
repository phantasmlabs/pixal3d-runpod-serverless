from threading import Event
from types import SimpleNamespace

import pytest

from clay.gpu_backend.cold_start import (
    configure_sparse_inference,
    prepare_runtime,
    select_a40_kernel,
)


def test_volume_staging_overlaps_import_and_waits_for_files():
    staging, imported = Event(), Event()

    def copy():
        staging.set()
        assert imported.wait(3)
        return {"bytes": 100}

    def load():
        assert staging.wait(3)
        imported.set()

    timings = prepare_runtime(copy, load, True)
    assert timings["bytes"] == 100
    assert timings["model_prepare_wall_s"] >= max(
        timings["model_stage_s"], timings["model_import_s"]
    )


@pytest.mark.parametrize("overlap", [True, False])
def test_incomplete_staging_stops_initialization(overlap):
    def fail():
        raise OSError("missing checkpoint")

    with pytest.raises(OSError, match="missing checkpoint"):
        prepare_runtime(fail, lambda: None, overlap)


def test_serial_path_stages_before_import():
    order = []
    prepare_runtime(lambda: order.append("stage") or {}, lambda: order.append("import"), False)
    assert order == ["stage", "import"]


def test_select_only_supported_masked_forward_config():
    conv = SimpleNamespace(FLEX_GEMM_ALGO="masked_implicit_gemm_splitk")
    tile = SimpleNamespace(kwargs={"B1": 64, "B2": 128, "BK": 32}, num_warps=4, num_stages=4)
    other = SimpleNamespace(kwargs={"B1": 256})
    shared = [other, tile]
    kernel = SimpleNamespace(configs=[other])
    assert not select_a40_kernel(conv, kernel)
    assert conv.FLEX_GEMM_ALGO == "masked_implicit_gemm_splitk"
    kernel.configs = shared
    assert select_a40_kernel(conv, kernel)
    assert conv.FLEX_GEMM_ALGO == "masked_implicit_gemm"
    assert kernel.configs == [tile]
    assert shared == [other, tile]


@pytest.mark.parametrize("device,flag", [("NVIDIA A40", "0"), ("NVIDIA A100", "1")])
def test_disable_or_unvalidated_gpu_keeps_upstream(monkeypatch, device, flag):
    monkeypatch.setenv("CLAY_TRELLIS2_FAST_COLD_START", flag)
    cuda = SimpleNamespace(get_device_name=lambda: device)
    assert configure_sparse_inference(cuda) == {"gpu_name": device, "sparse_profile": "upstream"}
