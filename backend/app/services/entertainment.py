"""演出节目领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EntertainmentService(BaseModuleService):
    MODULE = "entertainment"
    ENTITY = "节目单"
    OPERATION_TERM = "编排节目"
    ACTION_HOLD = None
    LIST_FIELDS = ["节目类型", "表演时长", "演员名单", "设备要求", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["节目类型", "表演时长", "演员名单"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"编排节目": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
