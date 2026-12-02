"""镜头接力领域服务：按仪式顺序编排机位，处理接单、改场、交付、代班和下一环节提示。

这里的规则集中在一个模块记录里，每次写操作走 `store.edit` 的独占事务，
保证同一张交接单只会有一位领取人、同一颗镜头只会有一份成片。
"""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


PHOTOGRAPHERS = ["林哲", "何雨", "周野", "唐宁", "许安", "宋乔"]
PHOTOGRAPHER_POSITIONS = {
    "林哲": "机位1",
    "何雨": "机位2",
    "周野": "机位3",
    "唐宁": "机位4",
    "许安": "机位5",
    "宋乔": "",  # 代班时沿用被代班镜头的机位
}
LEAD_ACTORS = ["陆明", "郑洁"]
ROLE_TITLES = {
    "陆明": "婚礼总控",
    "郑洁": "仪式负责人",
}

STATUS_WAITING = "待接单"
STATUS_CLAIMED = "已接单"
STATUS_DELIVERED = "已交付"

CODE_VERSION_CONFLICT = "走位冲突"
CODE_TOKEN_INVALID = "领单失效"
CODE_COMPLETED = "镜头已交付"


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")


def _role(actor: str) -> str:
    if actor in LEAD_ACTORS:
        return "总控"
    if actor in PHOTOGRAPHERS:
        return "摄影师"
    return ""


class ShotRelayService(BaseModuleService):
    MODULE = "shot_relay"
    ENTITY = "镜头接力单"
    OPERATION_TERM = "接力镜头"
    LIST_FIELDS = ["镜头编号", "环节名称", "机位", "机位位点", "摄影师", "入场入口", "完成入口", "当前状态"]
    REQUIRED_FIELDS = ["镜头编号", "环节名称", "机位"]
    STATUS_ORDER = [STATUS_WAITING, STATUS_CLAIMED, STATUS_DELIVERED]
    ACTION_RULES = {}
    NEGATIVE_ACTIONS = []

    # ------------------------------------------------------------------ 基础工具
    @staticmethod
    def _tickets() -> list[dict[str, Any]]:
        return sorted(store.rows(ShotRelayService.MODULE), key=lambda row: int(row["仪式顺序"]))

    @staticmethod
    def _find(ticket_id: int) -> dict[str, Any] | None:
        return store.find(ShotRelayService.MODULE, ticket_id)

    @staticmethod
    def _find_shot(shot: str) -> dict[str, Any] | None:
        shot = (shot or "").strip().upper()
        return next(
            (row for row in ShotRelayService._tickets() if str(row["镜头编号"]).upper() == shot),
            None,
        )

    @staticmethod
    def _event(ticket: dict[str, Any], kind: str, actor: str, message: str,
               entrance: str | None = None, version: int | None = None,
               token: str | None = None) -> None:
        seq = int(ticket.get("事件序号", 0)) + 1
        ticket["事件序号"] = seq
        events = ticket.setdefault("事件记录", [])
        events.append({
            "序号": seq,
            "时间": _now(),
            "动作": kind,
            "操作人": actor,
            "角色": _role(actor) or "系统",
            "镜头编号": ticket["镜头编号"],
            "入场入口": ticket["入场入口"] if entrance is None else entrance,
            "入口版本": ticket.get("入场版本", 1) if version is None else version,
            "领单令牌": token or "",
            "说明": message,
        })

    @staticmethod
    def claim_view(ticket: dict[str, Any]) -> dict[str, Any]:
        return ShotRelayService._claim_view(ticket)

    @staticmethod
    def _claim_view(ticket: dict[str, Any]) -> dict[str, Any]:
        return {
            "交接单": ticket["id"],
            "镜头编号": ticket["镜头编号"],
            "仪式顺序": ticket["仪式顺序"],
            "环节名称": ticket["环节名称"],
            "机位": ticket["机位"],
            "机位位点": ticket["机位位点"],
            "交接机位": ticket.get("交接机位") or "—",
            "交接人": ticket.get("交接人") or "—",
            "进场时点": ticket.get("进场时点") or "",
            "摄影师": ticket.get("摄影师") or "",
            "入场入口": ticket["入场入口"],
            "入口版本": ticket["入场版本"],
            "上一入口": ticket.get("上一入口") or "",
            "完成入口": ticket.get("完成入口") or "",
            "完成入口版本": int(ticket.get("完成入口版本", 0)),
            "状态": ticket["状态"],
            "到位确认": bool(ticket.get("到位确认")),
            "到位确认人": ticket.get("到位确认人") or "",
            "领取人": ticket.get("领取人") or "",
            "领取机位": ticket.get("领取机位") or "",
            "领单序号": int(ticket.get("领单序号", 0)),
            "领取人手里的入口": ticket.get("领取入口") or "",
            "领取版本": int(ticket.get("领取入口版本", 0)),
            "改场次数": int(ticket.get("改场次数", 0)),
            "走位冲突": bool(ticket.get("走位冲突")),
            "提示结论": ticket.get("提示结论") or "",
            "提示时刻": ticket.get("提示时刻") or "",
            "交付时刻": ticket.get("交付时刻") or "",
            "交付人": ticket.get("交付人") or "",
        }

    # ------------------------------------------------------------------ 读接口
    def board(self) -> dict[str, Any]:
        tickets = self._tickets()
        views = [self._claim_view(ticket) for ticket in tickets]
        waiting = [view for view in views if view["状态"] == STATUS_WAITING]
        claimed = [view for view in views if view["状态"] == STATUS_CLAIMED]
        delivered = [view for view in views if view["状态"] == STATUS_DELIVERED]
        conflicts = [
            view for view in claimed
            if bool(view["走位冲突"]) or int(view["领取版本"]) != int(view["入口版本"])
        ]
        corrected = [view for view in views if view.get("上一入口")]
        delivered_snapshot = [
            {"镜头编号": view["镜头编号"], "完成入口": view["完成入口"], "交付人": view["交付人"]}
            for view in delivered
        ]
        positions = []
        for index in range(1, 6):
            key = f"机位{index}"
            owner = next(
                (name for name, pos in PHOTOGRAPHER_POSITIONS.items() if pos == key and name != "宋乔"),
                "",
            )
            ticket = next((view for view in views if view["机位"] == key), None)
            positions.append({
                "机位": key,
                "位点": ticket["机位位点"] if ticket else "",
                "摄影师": ticket["摄影师"] if ticket else owner,
                "当前镜头": ticket["镜头编号"] if ticket else "—",
                "当前状态": ticket["状态"] if ticket else "空闲",
                "到位确认": bool(ticket.get("到位确认")) if ticket else False,
                "到位确认人": ticket.get("到位确认人") if ticket else "",
            })
        return {
            "ceremony": views,
            "positions": positions,
            "waiting": waiting,
            "claimed": claimed,
            "completed": delivered,
            "conflicts": conflicts,
            "corrected": corrected,
            "delivered_snapshot": delivered_snapshot,
            "photographers": [
                {"姓名": name, "机位": PHOTOGRAPHER_POSITIONS.get(name) or "待命", "可代班": True}
                for name in PHOTOGRAPHERS
            ],
            "leads": [{"姓名": name, "职务": ROLE_TITLES.get(name, "总控")} for name in LEAD_ACTORS],
            "stats": {
                "镜头总数": len(views),
                "当前可接": len(waiting),
                "已接单": len(claimed),
                "已交付": len(delivered),
                "需协调冲突": len(conflicts),
                "到位已确认": len([view for view in views if view["到位确认"]]),
            },
        }

    def replay(self, shot: str) -> tuple[dict[str, Any] | None, str]:
        ticket = self._find_shot(shot)
        if ticket is None:
            return None, f"没有找到镜头 {shot} 的交接单"
        events = sorted(ticket.get("事件记录", []), key=lambda item: int(item["序号"]))
        return {
            "镜头编号": ticket["镜头编号"],
            "环节名称": ticket["环节名称"],
            "交接机位": ticket.get("交接机位") or "—",
            "交接人": ticket.get("交接人") or "—",
            "机位": ticket["机位"],
            "机位位点": ticket["机位位点"],
            "入场入口": ticket["入场入口"],
            "完成入口": ticket.get("完成入口") or "",
            "状态": ticket["状态"],
            "事件记录": events,
            "事件数": len(events),
        }, "交接记录已回放"

    def presence(self, shot: str | None = None) -> dict[str, Any]:
        tickets = self._tickets()
        rows = []
        for ticket in tickets:
            rows.append({
                "机位": ticket["机位"],
                "位点": ticket["机位位点"],
                "摄影师": ticket.get("摄影师") or "",
                "镜头编号": ticket["镜头编号"],
                "环节名称": ticket["环节名称"],
                "进场时点": ticket.get("进场时点") or "",
                "到位确认": bool(ticket.get("到位确认")),
                "确认人": ticket.get("到位确认人") or "",
                "可确认": ticket["状态"] in (STATUS_WAITING, STATUS_CLAIMED),
                "说明": (
                    "已确认到位" if ticket.get("到位确认")
                    else "尚未确认到位" if ticket["状态"] in (STATUS_WAITING, STATUS_CLAIMED)
                    else "镜头已交付"
                ),
            })
        target = self._find_shot(shot) if shot else None
        return {
            "检查镜头": target["镜头编号"] if target else "全部",
            "机位": rows,
            "可确认到位": [row["机位"] for row in rows if row["可确认"] and not row["到位确认"]],
            "已确认到位": [row["机位"] for row in rows if row["到位确认"]],
        }

    # ------------------------------------------------------------------ 接单
    @staticmethod
    def _conflict(ticket: dict[str, Any], seen_version: int, hint: str) -> dict[str, Any]:
        stale = ticket.get("上一入口") or ticket["入场入口"]
        return {
            "ok": False,
            "code": CODE_VERSION_CONFLICT,
            "conflict": {
                "镜头编号": ticket["镜头编号"],
                "你方指令": {"入口": stale, "版本": int(seen_version)},
                "总控指令": {"入口": ticket["入场入口"], "版本": int(ticket["入场版本"])},
            },
            "message": (
                f"走位指令冲突：你手上仍是「{stale}」（v{int(seen_version)}），"
                f"总控已更正为「{ticket['入场入口']}」（v{ticket['入场版本']}）；{hint}"
            ),
        }

    def claim(self, ticket_id: int, actor: str, seen_version: int | None = None,
              confirm_correction: bool = False) -> dict[str, Any]:
        with store.edit(self.MODULE):
            ticket = self._find(ticket_id)
            if ticket is None:
                return {"ok": False, "message": f"交接单 {ticket_id} 不存在或已撤回"}
            if _role(actor) != "摄影师":
                return {"ok": False, "message": f"「{actor}」不在摄影组名单，不能接单"}
            if ticket["状态"] == STATUS_DELIVERED:
                return {"ok": False, "code": CODE_COMPLETED,
                        "message": f"{ticket['镜头编号']} 已由 {ticket.get('交付人') or '机位'} 交付成片，同一镜头只允许一份成片"}
            if ticket["状态"] == STATUS_CLAIMED:
                holder = ticket.get("领取人") or ""
                if holder != actor:
                    return {"ok": False, "code": "已被领取",
                            "message": f"{ticket['镜头编号']} 已由 {holder}（{ticket.get('领取机位') or ticket['机位']}）领取，不能重复领单"}
                if seen_version is not None and int(seen_version) != int(ticket["入场版本"]):
                    if not confirm_correction:
                        return self._conflict(ticket, int(seen_version), "确认改场后才能继续用本页交付")
                    ticket["领取入口"] = ticket["入场入口"]
                    ticket["领取入口版本"] = int(ticket["入场版本"])
                    ticket["走位冲突"] = False
                    ticket["abnormal"] = False
                    self._event(
                        ticket, "冲突化解", actor,
                        f"确认总控更正：{ticket['入场入口']}（v{ticket['入场版本']}）",
                        ticket["入场入口"], int(ticket["入场版本"]), ticket.get("领单令牌"),
                    )
                return {
                    "ok": True,
                    "message": f"{actor} 仍是 {ticket['镜头编号']} 的领取人，按「{ticket['入场入口']}」v{ticket['入场版本']} 进场",
                    "claim_token": ticket.get("领单令牌") or "",
                    "claim_no": int(ticket.get("领单序号", 0)),
                    "ticket": self._claim_view(ticket),
                }
            upstream = next(
                (row for row in self._tickets() if int(row["仪式顺序"]) == int(ticket["仪式顺序"]) - 1),
                None,
            )
            if upstream is not None and upstream["状态"] != STATUS_DELIVERED:
                return {"ok": False, "code": "等待交接",
                        "message": f"上一机位 {upstream['机位']} 尚未交付 {upstream['镜头编号']}，{ticket['镜头编号']} 暂不能接单"}
            if seen_version is not None and int(seen_version) != int(ticket["入场版本"]):
                stale_entrance = ticket.get("上一入口") or ticket["入场入口"]
                if not confirm_correction:
                    return self._conflict(ticket, int(seen_version), "确认改场后才能接单")
                ticket["走位冲突"] = False
                ticket["abnormal"] = False
                self._event(
                    ticket, "冲突化解", actor,
                    f"确认总控更正：{stale_entrance} → {ticket['入场入口']}（v{ticket['入场版本']}）",
                    ticket["入场入口"], int(ticket["入场版本"]),
                )
            pos = PHOTOGRAPHER_POSITIONS.get(actor) or ticket["机位"]
            ticket["状态"] = STATUS_CLAIMED
            ticket["pending"] = True
            ticket["领取人"] = actor
            ticket["领取机位"] = pos
            ticket["领取时刻"] = _now()
            ticket["领取入口"] = ticket["入场入口"]
            ticket["领取入口版本"] = int(ticket["入场版本"])
            ticket["领单序号"] = int(ticket.get("领单序号", 0)) + 1
            token = secrets.token_hex(4)
            ticket["领单令牌"] = token
            self._event(
                ticket, "接单", actor,
                f"{pos} 领取 {ticket['镜头编号']}（{ticket['环节名称']}），按「{ticket['入场入口']}」v{ticket['入场版本']} 进场",
                ticket["入场入口"], int(ticket["入场版本"]), token,
            )
            return {
                "ok": True,
                "message": f"{actor} 已领取 {ticket['镜头编号']}，按「{ticket['入场入口']}」v{ticket['入场版本']} 进场",
                "claim_token": token,
                "claim_no": int(ticket["领单序号"]),
                "ticket": self._claim_view(ticket),
            }

    # ------------------------------------------------------------------ 改场
    def correct_entrance(self, ticket_id: int, actor: str, entrance: str,
                         reason: str = "") -> dict[str, Any]:
        entrance = (entrance or "").strip()
        with store.edit(self.MODULE):
            ticket = self._find(ticket_id)
            if ticket is None:
                return {"ok": False, "message": f"交接单 {ticket_id} 不存在或已撤回"}
            if _role(actor) != "总控":
                return {"ok": False, "message": f"「{actor}」不是总控或仪式负责人，不能改场"}
            if ticket["状态"] == STATUS_DELIVERED:
                return {
                    "ok": False,
                    "code": CODE_COMPLETED,
                    "message": (
                        f"{ticket['镜头编号']} 已拍完，完成入口保留为「{ticket.get('完成入口') or ticket['入场入口']}」；"
                        "改场只能改动还没完成的镜头"
                    ),
                }
            if not entrance:
                return {"ok": False, "message": "改场必须填写更正后的入场入口"}
            if entrance == ticket["入场入口"]:
                return {"ok": False, "message": f"入场入口已经是「{entrance}」，无需改场"}
            previous = ticket["入场入口"]
            ticket["上一入口"] = previous
            ticket["入场入口"] = entrance
            ticket["入场版本"] = int(ticket["入场版本"]) + 1
            ticket["改场次数"] = int(ticket.get("改场次数", 0)) + 1
            ticket["pending"] = True
            conflict = False
            if ticket["状态"] == STATUS_CLAIMED:
                ticket["走位冲突"] = True
                ticket["abnormal"] = True
                conflict = True
            self._event(
                ticket, "更正入场入口", actor,
                f"{previous} → {entrance}（v{ticket['入场版本']}）"
                + (f"；{reason}" if reason else "")
                + (f"；领取人 {ticket.get('领取人')} 需重新同步" if conflict else ""),
                entrance, int(ticket["入场版本"]),
            )
            return {
                "ok": True,
                "message": f"{ticket['镜头编号']} 入场入口已由「{previous}」更正为「{entrance}」",
                "conflict": conflict,
                "ticket": self._claim_view(ticket),
            }

    # ------------------------------------------------------------------ 到位确认
    def confirm_presence(self, ticket_id: int, actor: str) -> dict[str, Any]:
        with store.edit(self.MODULE):
            ticket = self._find(ticket_id)
            if ticket is None:
                return {"ok": False, "message": f"交接单 {ticket_id} 不存在或已撤回"}
            if ticket["状态"] == STATUS_DELIVERED:
                return {"ok": False, "message": f"{ticket['镜头编号']} 已交付，无需再到场确认"}
            pos = PHOTOGRAPHER_POSITIONS.get(actor)
            if actor not in PHOTOGRAPHERS:
                return {"ok": False, "message": f"「{actor}」不在摄影组名单，不能确认到位"}
            if ticket["状态"] == STATUS_CLAIMED and ticket.get("领取人") != actor:
                return {"ok": False, "message":
                        f"{ticket['镜头编号']} 已由 {ticket.get('领取人')} 领取，他人不能代为确认到位"}
            if pos and pos != ticket["机位"] and ticket.get("领取人") != actor:
                return {"ok": False, "message":
                        f"{actor} 负责 {pos}，{ticket['镜头编号']} 的机位是 {ticket['机位']}，不能代为确认"}
            if ticket.get("到位确认"):
                return {"ok": True, "message":
                        f"{ticket['机位']} 已在 {ticket.get('到位确认时刻')} 确认到位，可参与下一环节",
                        "ticket": self._claim_view(ticket)}
            ticket["到位确认"] = True
            ticket["到位确认人"] = actor
            ticket["到位确认时刻"] = _now()
            self._event(ticket, "确认到位", actor,
                        f"{ticket['机位']} 到达 {ticket['机位位点']}，等待 {ticket['进场时点']} 进场")
            return {"ok": True, "message": f"{ticket['机位']}（{actor}）已确认到位",
                    "ticket": self._claim_view(ticket)}

    # ------------------------------------------------------------------ 交付
    def deliver(self, ticket_id: int, actor: str, claim_token: str,
                confirm_correction: bool = False) -> dict[str, Any]:
        with store.edit(self.MODULE):
            ticket = self._find(ticket_id)
            if ticket is None:
                return {"ok": False, "message": f"交接单 {ticket_id} 不存在或已撤回"}
            if ticket["状态"] == STATUS_DELIVERED:
                return {"ok": False, "code": CODE_COMPLETED,
                        "message": f"{ticket['镜头编号']} 的成片已由 {ticket.get('交付人') or '原领取人'} 交付，同一镜头只允许一份成片"}
            if ticket["状态"] != STATUS_CLAIMED:
                return {"ok": False, "code": "尚未接单",
                        "message": f"{ticket['镜头编号']} 尚未接单，不能交付"}
            # 领单令牌用于识别同一领取人的旧页面：只有当前领取人能交付，
            # 已代班接手的镜头即使旧页面还留着令牌也不能完成。页面重开后没保存令牌时，
            # 只要身份仍是当前领取人，仍可继续交付。
            current_token = ticket.get("领单令牌") or ""
            if claim_token and claim_token != current_token:
                holder = ticket.get("领取人") or "代班摄影师"
                return {
                    "ok": False,
                    "code": CODE_TOKEN_INVALID,
                    "message": (
                        f"旧页面不能交付：{ticket['镜头编号']} 的领单令牌已失效"
                        f"（第 {int(ticket.get('领单序号', 0))} 次领单由 {holder} 持有）"
                    ),
                    "current_holder": holder,
                    "claim_no": int(ticket.get("领单序号", 0)),
                }
            if ticket.get("领取人") != actor:
                return {"ok": False, "code": CODE_TOKEN_INVALID,
                        "message": (
                            f"{ticket['镜头编号']} 当前领取人是 {ticket.get('领取人')}，{actor} 不能代为交付"
                        )}
            if ticket.get("领取入口版本") != ticket.get("入场版本"):
                if not confirm_correction:
                    return {
                        "ok": False,
                        "code": CODE_VERSION_CONFLICT,
                        "conflict": {
                            "镜头编号": ticket["镜头编号"],
                            "你方指令": {"入口": ticket.get("领取入口"), "版本": ticket.get("领取入口版本")},
                            "总控指令": {"入口": ticket["入场入口"], "版本": ticket["入场版本"]},
                        },
                        "message": (
                            f"你领单时的走位指令是「{ticket.get('领取入口')}」，"
                            f"总控已更正为「{ticket['入场入口']}」；确认更正后才能交付"
                        ),
                    }
                ticket["领取入口"] = ticket["入场入口"]
                ticket["领取入口版本"] = int(ticket["入场版本"])
                ticket["走位冲突"] = False
                ticket["abnormal"] = False
                self._event(ticket, "交付前确认改场", actor,
                            f"按更正后的「{ticket['入场入口']}」v{ticket['入场版本']} 交付")
            ticket["状态"] = STATUS_DELIVERED
            ticket["pending"] = False
            ticket["abnormal"] = False
            ticket["走位冲突"] = False
            ticket["完成入口"] = ticket["入场入口"]
            ticket["完成入口版本"] = int(ticket["入场版本"])
            ticket["交付时刻"] = _now()
            ticket["交付人"] = actor
            self._event(ticket, "交付成片", actor,
                        f"{ticket['镜头编号']} 按「{ticket['完成入口']}」完成交付，锁存完成入口")
            return {
                "ok": True,
                "message": f"{ticket['镜头编号']} 已按「{ticket['完成入口']}」交付，完成入口已锁存",
                "ticket": self._claim_view(ticket),
            }

    # ------------------------------------------------------------------ 代班 / 掉线恢复
    def takeover(self, ticket_id: int, actor: str, substitute: str,
                 reason: str = "") -> dict[str, Any]:
        with store.edit(self.MODULE):
            ticket = self._find(ticket_id)
            if ticket is None:
                return {"ok": False, "message": f"交接单 {ticket_id} 不存在或已撤回"}
            if _role(actor) != "总控":
                return {"ok": False, "message": f"「{actor}」不是总控或仪式负责人，不能安排代班"}
            if substitute not in PHOTOGRAPHERS:
                return {"ok": False, "message": f"「{substitute}」不在摄影组名单，不能代班"}
            if ticket["状态"] == STATUS_DELIVERED:
                return {"ok": False, "code": CODE_COMPLETED,
                        "message": f"{ticket['镜头编号']} 已交付，不能再安排代班"}
            if ticket["状态"] != STATUS_CLAIMED:
                return {"ok": False, "message": f"{ticket['镜头编号']} 尚未接单，请让 {substitute} 直接接单"}
            if substitute == (ticket.get("领取人") or ""):
                return {"ok": False, "message":
                        f"{substitute} 已经是 {ticket['镜头编号']} 的领取人，无需重复代班"}
            previous = ticket.get("领取人") or ""
            ticket["原领取人"] = previous
            ticket["领取人"] = substitute
            ticket["领取机位"] = PHOTOGRAPHER_POSITIONS.get(substitute) or ticket["机位"]
            ticket["领取时刻"] = _now()
            ticket["领取入口"] = ticket["入场入口"]
            ticket["领取入口版本"] = int(ticket["入场版本"])
            ticket["领单序号"] = int(ticket.get("领单序号", 0)) + 1
            token = secrets.token_hex(4)
            ticket["领单令牌"] = token
            ticket["走位冲突"] = False
            ticket["abnormal"] = False
            self._event(ticket, "代班接手", actor,
                        f"{substitute} 接替 {previous} 负责 {ticket['镜头编号']}"
                        + (f"；{reason}" if reason else "")
                        + "；旧领单令牌作废",
                        ticket["入场入口"], int(ticket["入场版本"]), token)
            return {
                "ok": True,
                "message": f"{substitute} 已代班接手 {ticket['镜头编号']}，{previous} 的旧页面不能再交付",
                "claim_token": token,
                "claim_no": int(ticket["领单序号"]),
                "ticket": self._claim_view(ticket),
            }

    def resume(self, ticket_id: int, actor: str, claim_token: str = "") -> dict[str, Any]:
        ticket = self._find(ticket_id)
        if ticket is None:
            return {"ok": False, "message": f"交接单 {ticket_id} 不存在或已撤回"}
        if _role(actor) != "摄影师":
            return {"ok": False, "message": f"「{actor}」不在摄影组名单，无法查询领单状态"}
        holder = ticket.get("领取人") or ""
        token = ticket.get("领单令牌") or ""
        view = self._claim_view(ticket)
        if ticket["状态"] == STATUS_DELIVERED:
            can_continue = False
            message = f"{ticket['镜头编号']} 已由 {ticket.get('交付人')} 交付，不需要再交付"
        elif ticket["状态"] == STATUS_WAITING:
            can_continue = False
            message = f"{ticket['镜头编号']} 尚未接单，请重新接单"
        elif holder == actor:
            can_continue = True
            message = (
                f"可以继续交付原镜头：你仍是 {ticket['镜头编号']} 的领取人"
                f"（第 {int(ticket.get('领单序号', 0))} 次领单），按「{ticket['入场入口']}」"
                f"v{ticket['入场版本']} 交付"
                + ("" if not token else "；请用本页保存的领单令牌交付")
            )
        else:
            can_continue = False
            message = (
                f"不能继续交付原镜头：{ticket['镜头编号']} 已由 {holder or '代班'} 接手"
                f"（第 {int(ticket.get('领单序号', 0))} 次领单），旧页面不能再交付"
            )
        return {
            "ok": True,
            "可以继续交付": can_continue,
            "当前领取人": holder,
            "领单序号": int(ticket.get("领单序号", 0)),
            "令牌仍有效": bool(claim_token) and claim_token == token,
            "消息": message,
            "ticket": view,
        }

    # ------------------------------------------------------------------ 下一环节提示
    def issue_next_cue(self, actor: str, shot: str, ceremony_id: int | None = None) -> dict[str, Any]:
        with store.edit(self.MODULE):
            if _role(actor) != "总控":
                return {"ok": False, "message": f"「{actor}」不是总控或仪式负责人，不能发出下一环节提示"}
            ticket = self._find_shot(shot)
            if ticket is None:
                return {"ok": False, "message": f"没有找到镜头 {shot} 的交接单，无法关联"}
            previous = next(
                (row for row in self._tickets() if int(row["仪式顺序"]) == int(ticket["仪式顺序"]) - 1),
                None,
            )
            checks = []
            if previous is not None:
                checks.append({
                    "检查项": f"上一镜头 {previous['镜头编号']} 成片回传",
                    "机位": previous["机位"],
                    "要求": "已交付",
                    "实际": previous["状态"],
                    "通过": previous["状态"] == STATUS_DELIVERED,
                    "说明": (
                        f"{previous['机位']} 已交付 {previous['镜头编号']}"
                        if previous["状态"] == STATUS_DELIVERED
                        else f"{previous['机位']} 尚未回传 {previous['镜头编号']} 成片"
                    ),
                })
            checks.append({
                "检查项": f"本机位 {ticket['机位']} 到位确认",
                "机位": ticket["机位"],
                "要求": "已确认到位",
                "实际": "已确认" if ticket.get("到位确认") else "未确认",
                "通过": bool(ticket.get("到位确认")),
                "说明": (
                    f"{ticket['机位']}（{ticket.get('到位确认人') or ticket.get('摄影师')}）已确认到位"
                    if ticket.get("到位确认")
                    else f"{ticket['机位']} 尚未确认到位"
                ),
            })
            pending = [check for check in checks if not check["通过"]]
            decision = "可以开场" if not pending else "仍要等机位反馈"
            ticket["提示结论"] = decision
            ticket["提示时刻"] = _now()
            ticket["关联环节"] = ticket["环节名称"]
            if ceremony_id is not None:
                ticket["仪式流程编号"] = int(ceremony_id)
            self._event(
                ticket, "下一环节提示", actor,
                f"关联实际镜头 {ticket['镜头编号']}（{ticket['环节名称']}）→ {decision}"
                + (f"；等待：{'、'.join(item['机位'] for item in pending)}" if pending else "；各机位已到位"),
            )
            return {
                "ok": True,
                "decision": decision,
                "message": (
                    f"下一环节「{ticket['环节名称']}」关联镜头 {ticket['镜头编号']}：{decision}"
                    + (f"，仍要等 {('、'.join(item['机位'] for item in pending))} 反馈" if pending else "，总控可以开场")
                ),
                "linked": {
                    "交接单": ticket["id"],
                    "镜头编号": ticket["镜头编号"],
                    "环节名称": ticket["环节名称"],
                    "仪式流程编号": ticket.get("仪式流程编号"),
                },
                "checks": checks,
                "waiting_positions": [item["机位"] for item in pending],
                "ticket": self._claim_view(ticket),
            }
