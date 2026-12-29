from enum import StrEnum


class FindingStatus(StrEnum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class EvidenceRelation(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    CONTEXT = "context"
