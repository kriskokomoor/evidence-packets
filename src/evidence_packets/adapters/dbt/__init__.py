"""The dbt source adapter: the only source-specific packet-assembly adapter
implemented in this increment."""

from .adapter import DbtSourceAdapter

__all__ = ["DbtSourceAdapter"]
