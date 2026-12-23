"""Discrete greedy placement with exchanges; explicitly a coverage surrogate."""
import numpy as np
from .data import N_ANGLES, N_SPATIAL
from .field_names import field_position_name


def polar_xy(angle, radius):
    a = np.deg2rad(angle)
    return np.column_stack((-np.cos(a) * radius, -np.sin(a) * radius))


def optimize_field(joint, radial_centers, boundary=150., inner_fraction=.4,
                   max_outside=5, reach=18., wicket_weight=0., catch_assumption=.15,
                   boundary_profile=None, batting_hand='right'):
    if not (np.isfinite(boundary) and boundary > 0 and np.isfinite(reach) and reach > 0
            and 0.3 <= inner_fraction <= .8 and 0 <= max_outside <= 9
            and isinstance(max_outside, (int, np.integer)) and np.isfinite(wicket_weight)
            and wicket_weight >= 0 and 0 <= catch_assumption <= 1):
        raise ValueError('Invalid field constraints or coverage assumptions.')
    joint = np.asarray(joint, float).reshape(N_SPATIAL, 7, 2)
    if not np.isfinite(joint).all() or (joint < 0).any() or not np.isclose(joint.sum(), 1):
        raise ValueError('Joint probabilities must be finite, nonnegative, and sum to one.')
    centers = np.asarray(radial_centers, float)
    if centers.shape != (3,) or not np.isfinite(centers).all() or (centers < 0).any():
        raise ValueError('Three finite radial centers are required.')
    angles = np.repeat(np.arange(N_ANGLES) * 30 + 15, 3)
    profile = np.full(360, boundary) if boundary_profile is None else np.asarray(boundary_profile, float)
    if profile.shape != (360,) or not np.isfinite(profile).all() or (profile <= 0).any():
        raise ValueError('Boundary profile must contain 360 positive finite radii.')
    def limits(degrees):
        return np.interp(np.asarray(degrees) % 360, np.arange(361), np.r_[profile, profile[0]])
    # Outer endpoints are projected onto the specified boundary, not converted to metres.
    endpoint_radii = np.minimum(np.tile(centers, N_ANGLES), limits(angles))
    if boundary_profile is not None:
        # Register the learned radial grid to each direction's stadium boundary.
        # This is a normalized spatial mapping, not a conversion to metres.
        endpoint_radii = np.tile(centers / max(centers.max(), 1), N_ANGLES) * limits(angles)
    endpoints = polar_xy(angles, endpoint_radii)
    candidate_angles = np.repeat(np.arange(0, 360, 15), 4)
    radii = np.minimum(boundary*inner_fraction, limits(candidate_angles))
    candidate_radii = np.column_stack([
        radii[::4]*.55, radii[::4]*.95,
        (radii[::4]+limits(candidate_angles)[::4])/2,
        limits(candidate_angles)[::4]*.94]).ravel()
    candidates = polar_xy(candidate_angles, candidate_radii)
    keeper = np.array([[0., -boundary * .12]])
    if boundary*.12 >= profile[90]:
        raise ValueError('Boundary does not contain the wicketkeeper.')
    coverage = np.exp(-np.sum((endpoints[:,None] - candidates[None,:])**2, axis=2) / (2 * reach**2))
    fixed = np.exp(-np.sum((endpoints - keeper)**2, axis=1) / (2 * reach**2))
    outside = np.linalg.norm(candidates, axis=1) > boundary * inner_fraction
    # Sixes cannot be saved by this ground-fielding surrogate. Savings capped at two runs.
    run_values = np.array([0, 1, 2, 2, 2, 2, 0.])
    run_weight = (joint * run_values[None,:,None]).sum((1,2))
    catch_weight = joint[:,:6,1].sum(1) * catch_assumption
    weight = run_weight + wicket_weight * catch_weight
    spacing = boundary * .12

    def feasible(selected):
        if outside[selected].sum() > max_outside:
            return False
        pts = np.vstack([keeper, candidates[selected]])
        d = np.linalg.norm(pts[:,None] - pts[None,:], axis=-1)
        return bool(np.all(d[np.triu_indices(len(pts), 1)] >= spacing))

    def covered(selected):
        return np.maximum(fixed, coverage[:,selected].max(axis=1)) if selected else fixed

    def solve(weights):
        chosen = []
        for _ in range(9):
            options = [i for i in range(len(candidates)) if i not in chosen and feasible(chosen + [i])]
            if not options:
                raise ValueError('Cannot fit nine mobile fielders under these constraints.')
            chosen.append(max(options, key=lambda i: float(weights @ covered(chosen + [i]))))
        for _ in range(3):
            improved = False
            for slot in range(9):
                best = float(weights @ covered(chosen))
                for i in range(len(candidates)):
                    if i in chosen:
                        continue
                    trial = chosen.copy(); trial[slot] = i
                    if feasible(trial):
                        score = float(weights @ covered(trial))
                        if score > best + 1e-10:
                            chosen, best, improved = trial, score, True
            if not improved:
                break
        return chosen

    selected = solve(weight)
    baseline = solve(np.ones(N_SPATIAL))
    # Never report worse than the same-constraint geometry-only reference.
    if weight @ covered(baseline) > weight @ covered(selected):
        selected = baseline.copy()
    cov, ref = covered(selected), covered(baseline)
    rows = [{'name': 'Wicketkeeper', 'x': 0., 'y': float(keeper[0,1]), 'outside': False}]
    rows += [{'name': field_position_name(*candidates[i], limits(candidate_angles[i]), batting_hand),
              'x': float(candidates[i,0]), 'y': float(candidates[i,1]),
              'outside': bool(outside[i])} for i in selected]
    return {'fielders': rows, 'run_coverage_proxy': float(run_weight @ cov),
            'reference_run_coverage_proxy': float(run_weight @ ref),
            'catch_opportunity_proxy': float(catch_weight @ cov),
            'objective_improvement': float(weight @ (cov-ref)),
            'spatial_probability': joint.sum((1,2)).tolist(), 'endpoints': endpoints.tolist(),
            'outside_count': int(outside[selected].sum()),
            'boundary_profile': profile.tolist()}
