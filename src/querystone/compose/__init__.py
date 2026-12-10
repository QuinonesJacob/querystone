"""Composition (M2, DESIGN §17): combine rendered definitions and a final SELECT."""

from querystone.compose.assemble import ComposedQuery, Part, compose
from querystone.compose.checks import JoinUse

__all__ = ["ComposedQuery", "JoinUse", "Part", "compose"]
