"""Native algorithm names and executable discovery."""

import os
from pathlib import Path


def native_executable():
    """Return the same executable path used by the local allocator server."""
    build = Path(__file__).resolve().parent / "native" / "build"
    name = "elevator_allocator" + (".exe" if os.name == "nt" else "")
    return next(
        (path for path in (build / name, build / "Release" / name)
         if path.is_file()),
        None,
    )


def available_algorithms():
    return [
        "alg_1",
        "alg_adaptive",
        "alg_age_adaptive",
        "alg_age_look",
        "alg_eta",
        "alg_hybrid_insertion",
        "alg_hybrid_look",
        "alg_insertion",
        "alg_linear",
        "alg_look",
        "alg_nearest",
        "alg_nn_adaptive",
        "alg_nn_traffic",
        "alg_scan",
        "alg_soft_age_adaptive",
        "alg_soft_age_look",
        "alg_standby_clean",
        "alg_standby_exp",
        "alg_standby_greedy",
        "alg_standby_linear",
        "alg_standby_look",
        "alg_standby_quadratic",
    ]
