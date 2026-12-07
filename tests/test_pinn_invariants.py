import numpy as np
import pytest
import torch
import torch.nn as nn


def _grad_1d(y: torch.Tensor, x: torch.Tensor) -> torch.Tensor:
    return torch.autograd.grad(
        y,
        x,
        grad_outputs=torch.ones_like(y),
        create_graph=True,
        retain_graph=True,
    )[0]


def test_fourth_order_autograd_polynomial() -> None:
    """Verify 1st to 4th order autograd matches Vol.8/17/19 beam polynomial."""
    x = torch.linspace(0.0, 1.0, 51, dtype=torch.float64, requires_grad=True).reshape(
        -1, 1
    )
    w = (x**4 - 2.0 * x**3 + x) / 24.0
    dw = _grad_1d(w, x)
    d2w = _grad_1d(dw, x)
    d3w = _grad_1d(d2w, x)
    d4w = _grad_1d(d3w, x)

    assert np.allclose(d4w.detach().numpy(), 1.0, atol=1e-10)
    assert d2w[0].item() == pytest.approx(0.0, abs=1e-12)
    assert d2w[-1].item() == pytest.approx(0.0, abs=1e-12)


def test_hard_bc_beam_ansatz_enforces_zero_end_deflection() -> None:
    """Hard BC ansatz xi*(1-xi)*N(xi) guarantees zero deflection at supports."""
    torch.manual_seed(0)
    net = nn.Sequential(nn.Linear(1, 16), nn.Tanh(), nn.Linear(16, 1))
    xi_bc = torch.tensor([[0.0], [1.0]], dtype=torch.float32)
    w_bc = xi_bc * (1.0 - xi_bc) * net(xi_bc)
    assert w_bc[0].item() == 0.0
    assert w_bc[1].item() == 0.0


def test_log_parameterization_keeps_cv_positive() -> None:
    """Log parameterization guarantees cv > 0 for any real theta."""
    cv_ref = 1.0e-6
    for theta_val in [-5.0, 0.0, 3.0]:
        theta = torch.tensor(theta_val, dtype=torch.float64)
        cv_est = cv_ref * torch.exp(theta)
        assert cv_est.item() > 0.0
