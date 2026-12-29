from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot

from .events import (
    AnalysisCancellationRequested,
    AnalysisCancelled,
    AnalysisCompleted,
    AnalysisFailed,
    AnalysisPartial,
    AnalysisResumed,
    AnalysisStarted,
)
from .exceptions import AnalysisInvariantError, InvalidAnalysisStateError
from .types import AnalysisStatus, EffortTier


@dataclass(frozen=True, slots=True)
class AnalysisInput:
    """Неизменяемый снимок одной записи на входе анализа: ревизии шкалы и состава спикеров."""

    recording_id: UUID
    timeline_revision_id: UUID
    speaker_revision_id: UUID | None = None


@dataclass(kw_only=True)
class AnalysisRun(AggregateRoot):
    """Запуск анализа одной или нескольких записей по опубликованной версии профиля."""

    organization_id: UUID
    requested_by: UUID
    profile_version_id: UUID
    requested_recording_ids: tuple[UUID, ...]
    effort: EffortTier = EffortTier.BALANCED

    inputs: tuple[AnalysisInput, ...] = ()
    user_context: Mapping[str, object] = field(default_factory=dict)
    model_snapshot: Mapping[str, object] = field(default_factory=dict)
    policy_snapshot: Mapping[str, object] = field(default_factory=dict)

    checkpoint: Mapping[str, object] = field(default_factory=dict)
    cache_key: str | None = None
    limitation: Mapping[str, object] | None = None

    status: AnalysisStatus = AnalysisStatus.PENDING
    version: int = 0

    started_at: datetime | None = None
    cancellation_requested_at: datetime | None = None
    finished_at: datetime | None = None
    failure_code: str | None = None

    def __post_init__(self) -> None:
        if not self.requested_recording_ids:
            raise AnalysisInvariantError("Analysis run requires at least one recording.")

        if len(set(self.requested_recording_ids)) != len(self.requested_recording_ids):
            raise AnalysisInvariantError("Analysis run cannot contain duplicate recordings.")

        if self.inputs:
            self._ensure_inputs_match_request(self.inputs)

    def freeze_inputs(
        self,
        *,
        inputs: Sequence[AnalysisInput],
        model_snapshot: Mapping[str, object],
        policy_snapshot: Mapping[str, object],
        cache_key: str,
        now: datetime,
    ) -> None:
        if self.status not in {AnalysisStatus.WAITING_INPUTS, AnalysisStatus.PENDING}:
            raise InvalidAnalysisStateError(
                f"Cannot freeze inputs while analysis is {self.status.value!r}.",
            )

        if self.inputs:
            raise InvalidAnalysisStateError("Analysis inputs are already frozen.")

        frozen = tuple(inputs)
        self._ensure_inputs_match_request(frozen)

        self.inputs = frozen
        self.model_snapshot = dict(model_snapshot)
        self.policy_snapshot = dict(policy_snapshot)
        self.cache_key = cache_key
        self.status = AnalysisStatus.PENDING
        self.updated_at = now

    def start(self, *, now: datetime) -> None:
        self._require_status(AnalysisStatus.PENDING)

        if not self.inputs:
            raise InvalidAnalysisStateError("Cannot start analysis before inputs are frozen.")

        if self.cancellation_requested_at is not None:
            raise InvalidAnalysisStateError("Cannot start analysis after cancellation was requested.")

        self.status = AnalysisStatus.RUNNING
        self.started_at = now
        self.updated_at = now
        self.register_event(AnalysisStarted(analysis_run_id=self.id, occurred_on=now))

    def request_cancellation(self, *, now: datetime) -> bool:
        if self.status.is_terminal:
            return False

        if self.cancellation_requested_at is not None:
            return False

        self.cancellation_requested_at = now
        self.updated_at = now

        if self.status in {AnalysisStatus.WAITING_INPUTS, AnalysisStatus.PENDING}:
            self._finish(AnalysisStatus.CANCELLED, now)
            self.register_event(AnalysisCancelled(analysis_run_id=self.id, occurred_on=now))
            return True

        self._require_status(AnalysisStatus.RUNNING)
        self.register_event(AnalysisCancellationRequested(analysis_run_id=self.id, occurred_on=now))
        return True

    def confirm_cancellation(self, *, checkpoint: Mapping[str, object] | None = None, now: datetime) -> bool:
        if self.status is AnalysisStatus.CANCELLED:
            return False

        self._require_status(AnalysisStatus.RUNNING)

        if self.cancellation_requested_at is None:
            raise InvalidAnalysisStateError("Cannot confirm cancellation that was not requested.")

        if checkpoint is not None:
            self.checkpoint = dict(checkpoint)

        self._finish(AnalysisStatus.CANCELLED, now)
        self.register_event(AnalysisCancelled(analysis_run_id=self.id, occurred_on=now))
        return True

    def complete(self, *, now: datetime) -> None:
        self._require_running_without_cancellation()
        self._finish(AnalysisStatus.COMPLETED, now)
        self.register_event(
            AnalysisCompleted(
                analysis_run_id=self.id,
                organization_id=self.organization_id,
                requested_by=self.requested_by,
                profile_version_id=self.profile_version_id,
                occurred_on=now,
            ),
        )

    def complete_partial(self, *, limitation: Mapping[str, object], now: datetime) -> None:
        self._require_running_without_cancellation()
        self.limitation = dict(limitation)
        self._finish(AnalysisStatus.PARTIAL, now)
        self.register_event(
            AnalysisPartial(
                analysis_run_id=self.id,
                organization_id=self.organization_id,
                requested_by=self.requested_by,
                profile_version_id=self.profile_version_id,
                occurred_on=now,
            ),
        )

    def fail(self, *, failure_code: str, now: datetime) -> None:
        if self.status is AnalysisStatus.FAILED:
            return

        if self.status not in {AnalysisStatus.WAITING_INPUTS, AnalysisStatus.PENDING, AnalysisStatus.RUNNING}:
            raise InvalidAnalysisStateError(f"Cannot fail analysis in status {self.status.value!r}.")

        self.failure_code = failure_code
        self._finish(AnalysisStatus.FAILED, now)
        self.register_event(
            AnalysisFailed(
                analysis_run_id=self.id,
                organization_id=self.organization_id,
                requested_by=self.requested_by,
                failure_code=failure_code,
                occurred_on=now,
            ),
        )

    def can_resume_with(
        self,
        *,
        current_inputs: Sequence[AnalysisInput],
        profile_version_id: UUID,
        model_snapshot: Mapping[str, object],
        policy_snapshot: Mapping[str, object],
    ) -> bool:
        """Проверяет, что входные ревизии записей, версия профиля, модели и политика не изменились."""

        if self.status not in {AnalysisStatus.CANCELLED, AnalysisStatus.FAILED} or not self.inputs:
            return False

        return (
            tuple(current_inputs) == self.inputs
            and profile_version_id == self.profile_version_id
            and dict(model_snapshot) == dict(self.model_snapshot)
            and dict(policy_snapshot) == dict(self.policy_snapshot)
        )

    def resume(
        self,
        *,
        current_inputs: Sequence[AnalysisInput],
        profile_version_id: UUID,
        model_snapshot: Mapping[str, object],
        policy_snapshot: Mapping[str, object],
        now: datetime,
    ) -> None:
        if self.status not in {AnalysisStatus.CANCELLED, AnalysisStatus.FAILED}:
            raise InvalidAnalysisStateError(f"Cannot resume analysis in status {self.status.value!r}.")

        if not self.inputs:
            raise InvalidAnalysisStateError("Cannot resume analysis without frozen inputs.")

        if not self.can_resume_with(
            current_inputs=current_inputs,
            profile_version_id=profile_version_id,
            model_snapshot=model_snapshot,
            policy_snapshot=policy_snapshot,
        ):
            raise AnalysisInvariantError("Cannot resume analysis because input snapshot or execution policy changed.")

        self.status = AnalysisStatus.RUNNING
        self.cancellation_requested_at = None
        self.failure_code = None
        self.finished_at = None
        self.limitation = None
        self.updated_at = now
        self.register_event(AnalysisResumed(analysis_run_id=self.id, occurred_on=now))

    def _ensure_inputs_match_request(self, inputs: Sequence[AnalysisInput]) -> None:
        input_ids = tuple(item.recording_id for item in inputs)
        if input_ids != self.requested_recording_ids:
            raise AnalysisInvariantError("Frozen inputs must match requested recordings in the same order.")

    def _require_running_without_cancellation(self) -> None:
        self._require_status(AnalysisStatus.RUNNING)
        if self.cancellation_requested_at is not None:
            raise InvalidAnalysisStateError("Cannot complete analysis after cancellation was requested.")

    def _require_status(self, expected: AnalysisStatus) -> None:
        if self.status is not expected:
            raise InvalidAnalysisStateError(
                f"Invalid analysis status: expected {expected.value!r}, got {self.status.value!r}.",
            )

    def _finish(self, status: AnalysisStatus, now: datetime) -> None:
        self.status = status
        self.finished_at = now
        self.updated_at = now
