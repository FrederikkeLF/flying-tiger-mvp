# Mulige behandlingstilstande for systemintegration

from enum import Enum


class IntegrationStatus(str, Enum):

    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    DEAD_LETTER = "dead_letter"
