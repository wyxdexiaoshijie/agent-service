from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, RemoveMessage, ToolMessage

from app.core.logging import get_logger

logger = get_logger(__name__)


def _find_invalid_message_ids(messages: list[Any]) -> list[str]:
    """找出历史中不合法的 tool_calls / ToolMessage 组合的消息ID。

    合法要求：
    - AIMessage 带 tool_calls 时，后面必须紧跟对应每个 tool_call_id 的 ToolMessage
    - 不能出现没有前置 tool_calls 的孤立 ToolMessage
    """
    invalid_ids: list[str] = []
    index = 0
    total = len(messages)

    while index < total:
        message = messages[index]

        if isinstance(message, AIMessage) and message.tool_calls:
            expected = {call["id"] for call in message.tool_calls}
            answered: set[str] = set()
            cursor = index + 1
            while cursor < total and isinstance(messages[cursor], ToolMessage):
                answered.add(messages[cursor].tool_call_id)
                cursor += 1

            if not expected.issubset(answered):
                # 工具调用没有闭环（工具异常、请求中断等），连同已存在的部分 ToolMessage 一起移除
                group = messages[index:cursor]
                ids = [item.id for item in group if item.id]
                invalid_ids.extend(ids)
                logger.warning(
                    "清理未闭环的工具调用历史",
                    removed_count=len(ids),
                    tool_call_ids=sorted(expected - answered),
                )
            index = cursor
            continue

        if isinstance(message, ToolMessage):
            # 前面没有对应的 tool_calls，孤立存在的 ToolMessage
            if message.id:
                invalid_ids.append(message.id)
            index += 1
            continue

        index += 1

    return invalid_ids


class RepairDanglingToolCallsMiddleware(AgentMiddleware):
    """在每次调用模型前修复历史中的残缺工具调用消息。

    当工具执行抛异常、SSE 连接中断或进程被杀时，checkpoint 里可能留下
    AIMessage(tool_calls) 却没有对应的 ToolMessage。下一次请求把这段历史发给
    DeepSeek/OpenAI 会直接返回 400:
    "An assistant message with 'tool_calls' must be followed by tool messages..."
    """

    def _repair(self, state: dict[str, Any]) -> dict[str, Any] | None:
        messages = state.get("messages", [])
        invalid_ids = _find_invalid_message_ids(messages)
        if not invalid_ids:
            return None
        return {"messages": [RemoveMessage(id=message_id) for message_id in invalid_ids]}

    def before_model(self, state: dict[str, Any], runtime: Any) -> dict[str, Any] | None:
        return self._repair(state)

    async def abefore_model(
        self, state: dict[str, Any], runtime: Any
    ) -> dict[str, Any] | None:
        return self._repair(state)
