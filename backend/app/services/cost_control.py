"""费用管控领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CostControlService(BaseModuleService):
    MODULE = "cost_control"
    ENTITY = "支出记录"
    OPERATION_TERM = "核销支出"
    ACTION_HOLD = None
    LIST_FIELDS = ["费用项目", "预算额度", "实际支出", "差额分析", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["费用项目", "预算额度", "实际支出"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"核销支出": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
