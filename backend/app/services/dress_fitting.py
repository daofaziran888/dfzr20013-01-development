"""礼服试穿领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DressFittingService(BaseModuleService):
    MODULE = "dress_fitting"
    ENTITY = "试穿记录"
    OPERATION_TERM = "确认试穿"
    ACTION_HOLD = None
    LIST_FIELDS = ["礼服款式", "尺码修改", "试穿日期", "取件时间", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["礼服款式", "尺码修改", "试穿日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认试穿": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
