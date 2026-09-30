"""Manual LLM review: on-demand second opinion for flagged strings.

This module is intentionally separate from the automatic detection
pipeline -- the LLM is only consulted when a user explicitly asks, never
during page scanning or batch evaluation.
"""
