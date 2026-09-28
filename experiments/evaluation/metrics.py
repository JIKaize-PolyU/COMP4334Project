"""Re-export of the shared metric helpers used across the experiment suite.

The canonical implementation lives in ``unicode_detector.core.metrics`` so
the CLI and experiments always compute identical numbers.
"""

from unicode_detector.core.metrics import BinaryMetrics, compute_binary_metrics

__all__ = ["BinaryMetrics", "compute_binary_metrics"]
