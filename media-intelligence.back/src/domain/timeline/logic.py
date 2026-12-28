from collections.abc import Sequence
from uuid import UUID

from .exceptions import TimelineInvariantError
from .models import TimelineChapter


def validate_chapters(
    chapters: Sequence[TimelineChapter],
    *,
    recording_id: UUID,
    timeline_revision_id: UUID,
    duration_ms: int | None = None,
) -> None:
    """Проверяет целостность оглавления ревизии: непрерывное покрытие шкалы с ``0`` без пересечений."""

    if not chapters:
        return

    if duration_ms is not None and duration_ms <= 0:
        raise TimelineInvariantError("Timeline duration must be greater than zero.")

    expected_start = 0

    for expected_position, chapter in enumerate(chapters):
        if chapter.recording_id != recording_id or chapter.timeline_revision_id != timeline_revision_id:
            raise TimelineInvariantError("Chapter does not belong to target recording or timeline revision.")

        if chapter.position != expected_position:
            raise TimelineInvariantError(
                f"Unexpected chapter position: expected {expected_position}, got {chapter.position}.",
            )

        if chapter.start_ms != expected_start:
            raise TimelineInvariantError(
                f"Chapters must form a contiguous partition starting at 0 ms "
                f"(expected start {expected_start}, got {chapter.start_ms}).",
            )

        expected_start = chapter.end_ms

    if duration_ms is not None and expected_start > duration_ms:
        raise TimelineInvariantError("Last chapter end cannot exceed timeline duration.")


__all__ = ["validate_chapters"]
