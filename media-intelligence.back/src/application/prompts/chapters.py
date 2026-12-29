from typing import Annotated

from pydantic import BaseModel, Field, NonNegativeInt, StringConstraints

from .definition import StructuredPrompt

ChapterTitleStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class DraftChapterLLMItem(BaseModel):
    start_ms: NonNegativeInt = Field(description="Время начала тематического блока в миллисекундах от 0")
    title: ChapterTitleStr = Field(description="Короткий ёмкий заголовок главы на языке записи (3–8 слов)")
    summary: str | None = Field(
        default=None,
        max_length=600,
        description="Краткое резюме обсуждаемой в главе темы (1–2 предложения)",
    )
    preview_anchor_index: NonNegativeInt | None = Field(
        default=None,
        description="Индекс визуального якоря [V#<index>] из дайджеста, иллюстрирующего тему главы",
    )


class GeneratedChaptersLLMOutput(BaseModel):
    chapters: list[DraftChapterLLMItem] = Field(
        min_length=1,
        max_length=25,
        description="Упорядоченный по возрастанию времени список смысловых глав записи",
    )


CHAPTERS_PROMPT = StructuredPrompt[GeneratedChaptersLLMOutput](
    key="timeline.chapters",
    version=1,
    task="chapters",
    temperature=0.1,
    response_schema=GeneratedChaptersLLMOutput,
    system_prompt=(
        "Ты — аналитик медиа-записей. Твоя задача — разбить запись встречи, лекции или интервью "
        "на логические тематические главы (как оглавление на YouTube).\n\n"
        "Правила:\n"
        "1. Разделяй главы ТОЛЬКО по реальной смене обсуждаемой темы, докладчика или слайда/экрана.\n"
        "2. Первая глава всегда начинается с 0 мс.\n"
        "3. Все главы должны идти строго по возрастанию start_ms без пересечений. "
        "Не создавай микро-главы короче 20–30 секунд.\n"
        "4. Оптимальное число глав: 3–8 для записей до 30 минут, 6–15 для часовых и длинных записей.\n"
        "5. Пиши заголовки и краткие описания на языке записи (или языке из метаданных), "
        "используя термины из глоссария/контекста пользователя.\n"
        "6. Если в диапазоне главы есть визуальный якорь [V#<index>], укажи его индекс в preview_anchor_index."
    ),
)

__all__ = ["CHAPTERS_PROMPT", "DraftChapterLLMItem", "GeneratedChaptersLLMOutput"]
