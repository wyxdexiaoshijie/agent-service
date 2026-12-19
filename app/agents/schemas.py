from typing import Annotated, Literal, Any, NotRequired

from langgraph.graph import MessagesState
from pydantic import BaseModel, Field

# 路由意图常量
Intent = Literal[
    "chitchat",
    "recommendation_plan",
    "claim",
    "human_handoff",
    "fallback",
]

AdditionalInfo = dict[str, Any]


def merge_dicts(
    left: dict[str, Any] | None,
    right: dict[str, Any] | None,
) -> dict[str, Any]:
    """合并 additional_info，按消息ID保留所有轮次的引用信息"""
    return {**(left or {}), **(right or {})}


class InsuranceAgentContext(BaseModel):
    """Agent 运行时上下文，由接口层注入，不暴露给模型"""

    user_id: int


class RouteResult(BaseModel):
    """意图识别结果"""

    intent: Intent = Field(description="本轮消息应该进入的工作流")
    reason: str = Field(description="判断该意图的理由")


class InsuranceAgentState(MessagesState):
    """保险顾问主Graph状态"""

    previous_workflow: NotRequired[Intent]
    active_workflow: NotRequired[Intent]
    additional_info: NotRequired[Annotated[dict[str, AdditionalInfo], merge_dicts]]