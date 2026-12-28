from typing import Literal, Protocol, cast

from contextvars import ContextVar, Token

from pydantic import BaseModel
from werkzeug.local import LocalProxy

type LlmTask = Literal["chapters", "resolution", "translation", "investigation", "synthesis"]


class LlmClient(Protocol):
    async def generate_structured[SchemaT: BaseModel](
        self,
        *,
        task: LlmTask,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[SchemaT],
        temperature: float = 0.1,
    ) -> SchemaT: ...


_llm_client_var: ContextVar[LlmClient] = ContextVar("llm_client")
llm_client: LlmClient = cast(
    LlmClient,
    LocalProxy(_llm_client_var, unbound_message="LlmClient is not initialized."),
)


def bind_llm_client(client: LlmClient) -> Token[LlmClient]:
    return _llm_client_var.set(client)
