from aiostream import await_
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Literal
from uuid import UUID
from .repository import ChatThreadRepository
from .models import ChatThread
from app.modules.chat_thread.exceptions import ChatThreadNotFoundError
from .schemas import ChatMessageResponse, ChatHistoryResponse


class ChatThreadService:

    def __init__(self, session: AsyncSession,agent:CompiledStateGraph):
        self.session = session
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def add(self, user_id: int , title: str):
        # 用上下文管理，开启事务，运行完成，自动commit，出现异常，自动rollback
        async with self.session.begin():
            # 创建对象，对象 映射 到数据库 一条数据
            chat_thread = ChatThread(user_id = user_id, title = title)
            # 新增对象，就是插入一条数据
            await self.repository.add(chat_thread)

            return chat_thread

    async def list_by_user_id(self, user_id: int):
        return await self.repository.list_by_user_id(user_id)

    async def delete(
            self,
            thread_id: UUID,
            user_id: int,
    ) -> None:
        async with self.session.begin():
            # 1.校验会话归属
            thread = await self.repository.find_owned(thread_id, user_id)
            if thread is None:
                raise ChatThreadNotFoundError

            # 2.删除Checkpointer中的会话状态
            await self.agent.checkpointer.adelete_thread(str(thread_id))

            # 3.删除会话元数据
            await self.repository.delete(thread)

    async def rename(
            self,
            thread_id:UUID,
            user_id:int,
            title:str
    ) -> ChatThread:
        async with self.session.begin():
            thread = await self.repository.find_owned(thread_id,user_id)
            if thread is None:
                raise ChatThreadNotFoundError
            thread.title = title
            await self.session.flush()
            await self.session.refresh(thread)
            return thread

    async def get_chat_history(
            self,
            thread_id: UUID,
            user_id: int,
    ) -> ChatHistoryResponse:
        chat_thread = await self.repository.find_owned(thread_id, user_id)
        if not chat_thread:
            raise ChatThreadNotFoundError()

        config = {"configurable": {"thread_id": str(thread_id)}}
        snapshot = await self.agent.aget_state(config)
        additional_infos = snapshot.values.get("additional_info", {})

        # 封装历史消息
        messages = []
        for message in snapshot.values.get("messages", []):
            role: Literal['user', 'assistant']
            if isinstance(message, HumanMessage):
                role = 'user'
            elif isinstance(message, AIMessage):
                role = 'assistant'
            else:
                continue

            # 用纯文本内容判断，跳过只含 tool_calls 的 AIMessage（空文本）
            text = message.text
            if text:
                messages.append(
                    ChatMessageResponse(
                        role=role,
                        content=text,
                        additional_info=additional_infos.get(message.id),)
                )
        # 5.处理interrupt
        interrupts = None
        if hasattr(snapshot, 'interrupts') and snapshot.interrupts:
            interrupts = snapshot.interrupts
        elif hasattr(snapshot, 'tasks') and snapshot.tasks:
            for task in snapshot.tasks:
                if hasattr(task, 'interrupts') and task.interrupts:
                    interrupts = task.interrupts
                    break

        return ChatHistoryResponse(
            thread_id=chat_thread.id,
            messages=messages,
            interrupt=interrupts[0].value if interrupts else None
        )
