"""婚车调度领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TransportService(BaseModuleService):
    MODULE = "transport"
    ENTITY = "车辆安排"
    OPERATION_TERM = "排车确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["车辆型号", "司机安排", "接送路线", "到达时间", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["车辆型号", "司机安排", "接送路线"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"排车确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
