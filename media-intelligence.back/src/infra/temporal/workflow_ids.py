from uuid import UUID


def preparation_workflow_id(preparation_id: UUID) -> str:
    return f"preparation:{preparation_id}"


def subtitle_translation_workflow_id(track_id: UUID) -> str:
    return f"subtitles:translate:{track_id}"


def analysis_workflow_id(analysis_run_id: UUID) -> str:
    return f"analysis:{analysis_run_id}"
