"""合同管理领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ContractService(BaseModuleService):
    MODULE = "contract"
    ENTITY = "服务合同"
    OPERATION_TERM = "签署合同"
    ACTION_HOLD = None
    LIST_FIELDS = ["签约方", "服务内容", "合同金额", "签署日期", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["签约方", "服务内容", "合同金额"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"签署合同": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
