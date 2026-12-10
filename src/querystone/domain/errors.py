"""Error hierarchy. Raise these, never bare strings or generic exceptions."""


class QuerystoneError(Exception):
    """Base class for all Querystone errors."""


class VariableValueError(QuerystoneError):
    """A variable value does not match its type's strict input format."""


class AnnotationError(QuerystoneError):
    """Annotations don't match the query (unknown literal IDs, wrong shapes, types)."""


class RenderError(QuerystoneError):
    """A template could not be rendered (missing values, leftover placeholders)."""


class CodecError(QuerystoneError):
    """A definition or annotation file is malformed or has an unsupported schema."""


class SqlParseError(QuerystoneError):
    """SQL could not be parsed in the given dialect."""


class WarehouseError(QuerystoneError):
    """A warehouse call failed. Messages never contain credentials."""


class StoreError(QuerystoneError):
    """A persistence operation failed (duplicate id, missing row, bad state)."""


class StaleVersionError(StoreError):
    """A write was based on a version that is no longer the latest."""


class AuditError(QuerystoneError):
    """The audit log could not be written or read."""


class NotFoundError(QuerystoneError):
    """A definition, join, proposal or user does not exist."""


class PermissionDeniedError(QuerystoneError):
    """The actor's role does not allow this action (ADR 0018)."""


class PolicyError(QuerystoneError):
    """Refused by policy: strict mode, draft definition, non-read-only SQL, ..."""


class EmbeddingError(QuerystoneError):
    """The embedding model could not be loaded or used (meaning search; ADR 0023)."""
