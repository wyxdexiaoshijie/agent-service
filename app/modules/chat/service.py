import re
from collections.abc import AsyncIterator
from fastapi.sse import ServerSentEvent
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.stream import CustomTransformer
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.schemas import AdditionalInfo
from app.modules.chat.schemas import ChatRequest
from app.modules.chat_thread.exceptions import ChatThreadNotFoundError
from app.modules.chat_thread.repository import ChatThreadRepository
from app.core.logging import get_logger
logger = get_logger(__name__)

REF_PATTERN = re.compile(r"\[(ref-[A-Za-z0-9_-]+)\]")


def _find_missing_refs(answer_text: str, known_sources: dict) -> set[str]:
    """找出回答中引用了、但本轮工具没有返回的 ref ID。"""
    return {ref for ref in REF_PATTERN.findall(answer_text) if ref not in known_sources}


def _resolve_from_history(
    refs: set[str],
    history_info: dict,
    messages: list,
    exclude_message_id: str | None,
) -> dict:
    """从历史消息已保存的 additional_info 中找回缺失的引用来源。

    模型有时会直接复用历史回答里的 [ref-xxx] 而不重新调用工具，
    此时本轮没有 additional_info 事件，需要从历史消息里补回来。
    """
    resolved: dict = {}
    remaining = set(refs)
    for message in reversed(messages):
        if not remaining:
            break
        message_id = getattr(message, "id", None)
        if message_id == exclude_message_id:
            continue
        stored = history_info.get(message_id)
        if not isinstance(stored, dict):
            continue
        for ref_id in list(remaining):
            if ref_id in stored:
                resolved[ref_id] = stored[ref_id]
                remaining.discard(ref_id)
    return resolved


class ChatService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def stream_chat(
        self,
        user_id: int,
        request: ChatRequest,
    ) -> AsyncIterator[ServerSentEvent]:
        # 1.校验会话是否属于当前用户
        thread = await self.repository.find_owned(
            request.thread_id,
            user_id,
        )
        if thread is None:
            raise ChatThreadNotFoundError

        # 2.校验通过后，调用Agent

        # 2.1.准备Agent输入
        if request.decision:
            _input = Command(resume=request.decision)
        else:
            _input = {"messages": [HumanMessage(content=request.message)]}

        config = {"configurable": {"thread_id": str(request.thread_id)}}

        # 2.2.使用v3协议获取异步事件流
        stream = await self.agent.astream_events(
            _input,
            config,
            version="v3",
            transformers=[CustomTransformer],
            context = {"user_id": user_id}
        )

        # 2.2.1.记录AIMessage的ID和引用信息
        final_message_id: str | None = None
        additional_info: AdditionalInfo = {}
        answer_parts: list[str] = []

        async for event in stream:
            method = event['method']
            # 判断事件类型，可以是messages、interrupts等等
            if method == 'messages':
                data = event['params']['data'][0]
                if isinstance(data, AIMessage):
                    text = data.text
                    if text:
                        answer_parts.append(text)
                        yield ServerSentEvent(data=text, event="message")
                elif isinstance(data, dict) and data.get('delta') and data['delta'].get('text'):
                    text = data['delta'].get('text')
                    answer_parts.append(text)
                    yield ServerSentEvent(data=text, event="message")
                elif isinstance(data, dict) and data.get('event') == 'message-start' and data.get('id'):
                    # 第一个消息片段会传递Message的id
                    final_message_id = data.get('id')

            if method == 'custom':
                data = event["params"]["data"]
                if isinstance(data, dict) and data.get("type") == "additional_info":
                    additional_info.update(data.get("data", {}))
                    yield ServerSentEvent(data=data.get("data", {}), event="additional_info")

        interrupts = await stream.interrupts()
        for item in interrupts:
            yield ServerSentEvent(data=item.value, event="interrupt")

        # 2.5.补齐引用：模型复用历史引用标记、但本轮未重新调用工具时，从历史消息里找回来源
        missing_refs = _find_missing_refs("".join(answer_parts), additional_info)
        if missing_refs:
            snapshot = await self.agent.aget_state(config)
            history_info = snapshot.values.get("additional_info") or {}
            history_messages = snapshot.values.get("messages") or []
            fallback = _resolve_from_history(
                missing_refs,
                history_info,
                history_messages,
                final_message_id,
            )
            if fallback:
                additional_info.update(fallback)
                yield ServerSentEvent(data=fallback, event="additional_info")

        if final_message_id and additional_info:
            await self.agent.aupdate_state(
                config,
                {"additional_info": {final_message_id: additional_info}}
            )
        # 2.6.返回结束标识
        yield ServerSentEvent(data="[DONE]", event="done")