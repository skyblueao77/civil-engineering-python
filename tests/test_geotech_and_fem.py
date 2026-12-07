import os
import runpy
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
CONSOLIDATION_SCRIPT = REPO_ROOT / "qiita_10_consolidation" / "qiita_doboku_10.py"
FDM_SCRIPT = REPO_ROOT / "qiita_11_fdm_consolidation" / "qiita_doboku_11.py"
FEM_SCRIPT = REPO_ROOT / "qiita_12_fem" / "qiita_doboku_12.py"


def _load_script_namespace(script_path: Path, tmp_path: Path) -> dict:
    previous_backend = os.environ.get("MPLBACKEND")
    previous_cwd = Path.cwd()
    os.environ["MPLBACKEND"] = "Agg"
    matplotlib.use("Agg", force=True)
    os.chdir(tmp_path)
    try:
        namespace = runpy.run_path(
            str(script_path),
            run_name="__test_import__",
        )
    finally:
        os.chdir(previous_cwd)
        plt.close("all")
        if previous_backend is None:
            os.environ.pop("MPLBACKEND", None)
        else:
            os.environ["MPLBACKEND"] = previous_backend
    return namespace


@pytest.fixture(scope="module")
def consol_ns(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return _load_script_namespace(
        CONSOLIDATION_SCRIPT, tmp_path_factory.mktemp("vol10")
    )


@pytest.fixture(scope="module")
def fdm_ns(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return _load_script_namespace(FDM_SCRIPT, tmp_path_factory.mktemp("vol11"))


@pytest.fixture(scope="module")
def fem_ns(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return _load_script_namespace(FEM_SCRIPT, tmp_path_factory.mktemp("vol12"))


class TestTerzaghiConsolidation:
    def test_consolidation_degree_benchmarks(self, consol_ns: dict) -> None:
        u_deg = consol_ns["terzaghi_consolidation_degree"]
        assert u_deg(0.197) == pytest.approx(0.50, abs=1e-3)
        assert u_deg(0.848) == pytest.approx(0.90, abs=1e-3)
        assert u_deg(0.0) == pytest.approx(0.0, abs=1e-2)
        assert u_deg(3.0) == pytest.approx(1.0, abs=1e-3)

    def test_pore_pressure_boundary_and_symmetry(self, consol_ns: dict) -> None:
        pore_p = consol_ns["terzaghi_pore_pressure"]
        u0 = 100_000.0
        cv = 1.0e-6
        hd = 5.0
        z = np.linspace(0.0, 2.0 * hd, 51)
        u = pore_p(z, 30.0 * 86_400.0, u0, cv, hd)

        assert u[0] == pytest.approx(0.0, abs=1e-8)
        assert u[-1] == pytest.approx(0.0, abs=1e-8)
        assert np.allclose(u, u[::-1])
        assert np.max(u) == pytest.approx(u[len(z) // 2])


class TestConsolidationFDM:
    def test_explicit_stability_and_accuracy(self, fdm_ns: dict) -> None:
        solve_exp = fdm_ns["solve_consolidation_fdm_explicit"]
        solve_cn = fdm_ns["solve_consolidation_fdm_crank_nicolson"]
        exact_grid = fdm_ns["terzaghi_analytical_grid"]

        h = 10.0
        hd = h / 2.0
        cv = 1.0e-6
        u0 = 100_000.0
        t_end = 180.0 * 86_400.0

        z_e, t_e, u_exp, r_e = solve_exp(h, cv, u0, t_end, nz=41, r_target=0.4)
        assert r_e <= 0.5
        u_ref_e = exact_grid(z_e, t_e, u0, cv, hd)
        diff_e = (u_exp[:, 1:] - u_ref_e[:, 1:]) / 1000.0
        rmse_exp = float(np.sqrt(np.mean(diff_e**2)))
        assert rmse_exp < 0.25

        # Unstable r > 0.5 must blow up
        _, _, u_bad, r_bad = solve_exp(h, cv, u0, 30.0 * 86_400.0, nz=41, r_target=0.55)
        assert r_bad > 0.5
        assert np.max(np.abs(u_bad[:, -1])) > 10.0 * u0

        # Crank-Nicolson accuracy and unconditional stability
        z_c, t_c, u_cn, r_c = solve_cn(h, cv, u0, t_end, nz=41, n_steps=180)
        assert r_c > 0.5
        u_ref_c = exact_grid(z_c, t_c, u0, cv, hd)
        diff_c = (u_cn[:, 1:] - u_ref_c[:, 1:]) / 1000.0
        rmse_cn = float(np.sqrt(np.mean(diff_c**2)))
        assert rmse_cn < 0.20


class TestOneDimFEM:
    def test_shape_functions_partition_of_unity(self, fem_ns: dict) -> None:
        sf = fem_ns["shape_functions"]
        xi = np.linspace(0.0, 1.0, 21)
        n1, n2 = sf(xi)
        assert np.allclose(n1 + n2, 1.0)
        assert n1[0] == pytest.approx(1.0)
        assert n1[-1] == pytest.approx(0.0)
        assert n2[0] == pytest.approx(0.0)
        assert n2[-1] == pytest.approx(1.0)

    def test_nodal_exactness_and_reaction_equilibrium(self, fem_ns: dict) -> None:
        solve_fem = fem_ns["solve_1d_bar_fem"]
        exact_sol = fem_ns["bar_analytical_solution"]

        length = 12.0
        young = 25e9
        area = 0.4
        dist_load = 9_600.0
        tip_load = 80_000.0

        x_nodes, u_fem, r0, x_elem, n_elem = solve_fem(
            length, young, area, dist_load, tip_load, n_elements=6
        )
        u_ex, n_ex = exact_sol(x_nodes, length, young, area, dist_load, tip_load)
        _, n_ex_elem = exact_sol(x_elem, length, young, area, dist_load, tip_load)

        assert u_fem[0] == 0.0
        assert np.allclose(u_fem, u_ex, rtol=1e-10, atol=1e-12)
        assert r0 == pytest.approx(-(dist_load * length + tip_load))
        assert np.allclose(n_elem, n_ex_elem, rtol=1e-6)
