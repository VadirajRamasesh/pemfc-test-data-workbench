"""Explicit failure types used by the engineering gates."""


class WorkbenchError(Exception):
    """Base class for controlled workbench failures."""


class EvidenceGapError(WorkbenchError):
    """Raised when the approved evidence is insufficient to proceed."""


class DataSchemaError(EvidenceGapError):
    """Raised when canonical data do not match the approved schema."""


class ConfigurationError(WorkbenchError):
    """Raised for malformed runtime configuration."""


class ReportDependencyError(WorkbenchError):
    """Raised when the fixed Playwright/Chromium PDF path is unavailable."""

