"""仪式流程领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CeremonyFlowService(BaseModuleService):
    MODULE = "ceremony_flow"
    ENTITY = "流程环节"
    OPERATION_TERM = "编排流程"
    ACTION_HOLD = None
    LIST_FIELDS = ["环节名称", "预定时间", "负责人选", "道具需求", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["环节名称", "预定时间", "负责人选"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"编排流程": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
