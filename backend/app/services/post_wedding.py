"""善后收尾领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PostWeddingService(BaseModuleService):
    MODULE = "post_wedding"
    ENTITY = "收尾记录"
    OPERATION_TERM = "完成结算"
    ACTION_HOLD = None
    LIST_FIELDS = ["归还事项", "结算金额", "完成日期", "确认人员", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["归还事项", "结算金额", "完成日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"完成结算": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
