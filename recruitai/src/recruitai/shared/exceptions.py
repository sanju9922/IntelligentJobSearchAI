"""Domain and infrastructure errors shown safely at application boundaries."""


class RecruitAIError(Exception):
    """Base error for expected application failures."""


class ValidationFailure(RecruitAIError):
    """Raised when incoming user or external data fails validation."""


class NotFound(RecruitAIError):
    """Raised when a requested record does not exist."""


class PersistenceError(RecruitAIError):
    """Raised when a database operation cannot be completed."""
