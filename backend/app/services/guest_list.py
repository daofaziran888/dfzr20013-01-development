"""宾客名册领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GuestListService(BaseModuleService):
    MODULE = "guest_list"
    ENTITY = "宾客信息"
    OPERATION_TERM = "安排席位"
    ACTION_HOLD = None
    LIST_FIELDS = ["宾客姓名", "关系分类", "席位安排", "邀请状态", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["宾客姓名", "关系分类", "席位安排"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"安排席位": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
