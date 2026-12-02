"""业务路由汇总：镜头接力有独立动作路由，其余模块共用一套资源路由。"""
from __future__ import annotations

from app.routers import resource, shot_relay

# 镜头接力必须排在通用资源路由之前，避免 /api/shot_relay 被 /api/{module} 抢先匹配。
ROUTERS = [shot_relay, resource]
