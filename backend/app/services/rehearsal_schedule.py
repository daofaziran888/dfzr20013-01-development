"""排期统筹领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RehearsalScheduleService(BaseModuleService):
    MODULE = "rehearsal_schedule"
    ENTITY = "时间节点"
    OPERATION_TERM = "确认排期"
    ACTION_HOLD = None
    LIST_FIELDS = ["任务名称", "开始时间", "截止时间", "前置依赖", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["任务名称", "开始时间", "截止时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认排期": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
