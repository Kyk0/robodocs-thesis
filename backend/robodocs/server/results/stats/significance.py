"""Confidence intervals and significance tests for evaluation results."""

import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

DEFAULT_CONFIDENCE = 0.95
DEFAULT_RESAMPLES = 10_000
DEFAULT_SEED = 0
_CHUNK_ELEMENTS = 2_000_000

Seed = int | np.random.SeedSequence


@dataclass(frozen=True)
class Interval:
    low: float
    high: float
    confidence: float = DEFAULT_CONFIDENCE


@dataclass(frozen=True)
class Proportion:
    successes: int
    n: int
    value: float
    interval: Interval


@dataclass(frozen=True)
class Estimate:
    value: float
    interval: Interval
    n: int
    dropped: int = 0


@dataclass(frozen=True)
class McNemarResult:
    only_a: int
    only_b: int
    p_value: float


def _check_confidence(confidence: float) -> None:
    if not 0 < confidence < 1:
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")


def z_value(confidence: float = DEFAULT_CONFIDENCE) -> float:
    _check_confidence(confidence)
    return NormalDist().inv_cdf(0.5 + confidence / 2)


def wilson_interval(successes: int, n: int, confidence: float = DEFAULT_CONFIDENCE) -> Interval:
    if n <= 0:
        raise ValueError(f"a proportion needs n >= 1, got n={n}")
    if not 0 <= successes <= n:
        raise ValueError(f"successes must be in [0, n], got {successes} of {n}")
    z = z_value(confidence)
    p, z2 = successes / n, z * z
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    # At k = 0 and k = n the bounds are exactly 0 and 1; set them so rounding cannot move them.
    low = 0.0 if successes == 0 else max(0.0, centre - half)
    high = 1.0 if successes == n else min(1.0, centre + half)
    return Interval(low, high, confidence)


def proportion(successes: int, n: int, confidence: float = DEFAULT_CONFIDENCE) -> Proportion:
    interval = wilson_interval(successes, n, confidence)
    return Proportion(successes, n, successes / n, interval)


def _as_samples(samples: Sequence[Sequence[object]], numeric: bool) -> list[np.ndarray]:
    if not samples:
        raise ValueError("no sample given")
    arrays = [np.asarray(s, dtype=float) if numeric else np.asarray(s) for s in samples]
    n = len(arrays[0])
    if n == 0:
        raise ValueError("cannot bootstrap an empty sample")
    if any(a.ndim != 1 or len(a) != n for a in arrays):
        raise ValueError("paired samples must be 1-D and of the same length")
    if numeric and not all(np.isfinite(a).all() for a in arrays):
        raise ValueError("values must be finite: drop or impute missing (NaN) questions first")
    return arrays


def _percentile_interval(draws: np.ndarray, confidence: float) -> Interval:
    alpha = 1 - confidence
    low, high = np.quantile(draws, [alpha / 2, 1 - alpha / 2])
    return Interval(float(low), float(high), confidence)


def _chunks(n_resamples: int, n: int) -> Iterator[int]:
    rows = max(1, _CHUNK_ELEMENTS // n)
    for start in range(0, n_resamples, rows):
        yield min(rows, n_resamples - start)


def _resampled_means(values: np.ndarray, n_resamples: int, rng: np.random.Generator) -> np.ndarray:
    n = len(values)
    blocks = [
        values[rng.integers(0, n, size=(rows, n))].mean(axis=1) for rows in _chunks(n_resamples, n)
    ]
    return np.concatenate(blocks)


def mean_ci(
    values: Sequence[float],
    confidence: float = DEFAULT_CONFIDENCE,
    n_resamples: int = DEFAULT_RESAMPLES,
    seed: Seed = DEFAULT_SEED,
) -> Estimate:
    _check_confidence(confidence)
    (array,) = _as_samples([values], numeric=True)
    draws = _resampled_means(array, n_resamples, np.random.default_rng(seed))
    return Estimate(float(array.mean()), _percentile_interval(draws, confidence), len(array))


def mcnemar_exact(a_correct: Sequence[bool], b_correct: Sequence[bool]) -> McNemarResult:
    if len(a_correct) != len(b_correct):
        raise ValueError("paired samples must be of the same length")
    for x in (*a_correct, *b_correct):
        if not isinstance(x, (bool, np.bool_)) and x not in (0, 1):
            raise ValueError(f"pass/fail values must be bool or 0/1, got {x!r}")
    only_a = sum(1 for x, y in zip(a_correct, b_correct) if x and not y)
    only_b = sum(1 for x, y in zip(a_correct, b_correct) if y and not x)
    discordant = only_a + only_b
    if discordant == 0:
        return McNemarResult(0, 0, 1.0)
    tail = sum(math.comb(discordant, i) for i in range(min(only_a, only_b) + 1))
    return McNemarResult(only_a, only_b, min(1.0, 2 * tail / 2**discordant))
