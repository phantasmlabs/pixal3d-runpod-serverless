"""TRELLIS.2 cold-start policy for the pinned FlexGEMM build."""

import os
import time
from concurrent.futures import ThreadPoolExecutor


def prepare_runtime(prepare_weights, import_runtime, overlap):
    """Overlap only local/volume file staging with Python and CUDA imports."""

    def stage():
        start = time.perf_counter()
        result = prepare_weights()
        return result, time.perf_counter() - start

    def runtime():
        start = time.perf_counter()
        import_runtime()
        return time.perf_counter() - start

    start = time.perf_counter()
    if overlap:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(stage)
            imported = runtime()
            metrics, staged = future.result()
    else:
        metrics, staged = stage()
        imported = runtime()
    return {
        **metrics,
        "model_import_s": round(imported, 3),
        "model_stage_s": round(staged, 3),
        "model_prepare_wall_s": round(time.perf_counter() - start, 3),
    }


def select_a40_kernel(conv, kernel):
    """Use one upstream tile and unsplit FP32 accumulation for masked SubMConv."""
    if conv.FLEX_GEMM_ALGO != "masked_implicit_gemm_splitk":
        return False
    for option in kernel.configs:
        if (
            option.kwargs == {"B1": 64, "B2": 128, "BK": 32}
            and option.num_warps == 4
            and option.num_stages == 4
        ):
            # The pinned FlexGEMM autotuner skips benchmarking for one candidate.
            # Replace this kernel's list only; other tuners share the old list.
            kernel.configs = [option]
            conv.FLEX_GEMM_ALGO = "masked_implicit_gemm"
            return True
    return False


def configure_sparse_inference(cuda):
    device = cuda.get_device_name()
    metrics = {"gpu_name": device, "sparse_profile": "upstream"}
    if device != "NVIDIA A40" or os.getenv("CLAY_TRELLIS2_FAST_COLD_START", "1") != "1":
        return metrics
    try:
        from flex_gemm.kernels.triton.spconv.sparse_submanifold_conv_fwd_masked_implicit_gemm import (  # noqa: E501
            sparse_submanifold_conv_fwd_masked_implicit_gemm_kernel as kernel,
        )
        from trellis2.modules.sparse.conv import config

        if select_a40_kernel(config, kernel):
            metrics["sparse_profile"] = "a40_masked_64x128x32"
    except (ImportError, AttributeError):
        # Other FlexGEMM releases may not expose a compatible tuner.
        pass
    return metrics
