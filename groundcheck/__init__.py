"""GroundCheck AI: a small, explainable policy groundedness checker."""

from .checker import ClaimResult, GroundednessResult, check_groundedness

__all__ = ["ClaimResult", "GroundednessResult", "check_groundedness"]
