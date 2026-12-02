/** 镜头接力接口封装：交接视图、接单、改场、到位、交付、代班和下一环节提示。 */

import { request, fetchJson } from './client'

export type RelayTicket = {
  交接单: number
  镜头编号: string
  仪式顺序: number
  环节名称: string
  机位: string
  机位位点: string
  交接机位: string
  交接人: string
  进场时点: string
  摄影师: string
  入场入口: string
  入口版本: number
  上一入口: string
  完成入口: string
  完成入口版本: number
  状态: string
  到位确认: boolean
  到位确认人: string
  领取人: string
  领取机位: string
  领单序号: number
  '领取人手里的入口': string
  领取版本: number
  改场次数: number
  走位冲突: boolean
  提示结论: string
  提示时刻: string
  交付时刻: string
  交付人: string
}

export type RelayPosition = {
  机位: string
  位点: string
  摄影师: string
  当前镜头: string
  当前状态: string
  到位确认: boolean
  到位确认人: string
}

export type RelayBoard = {
  ceremony: RelayTicket[]
  positions: RelayPosition[]
  waiting: RelayTicket[]
  claimed: RelayTicket[]
  completed: RelayTicket[]
  conflicts: RelayTicket[]
  corrected: RelayTicket[]
  delivered_snapshot: { 镜头编号: string; 完成入口: string; 交付人: string }[]
  photographers: { 姓名: string; 机位: string; 可代班: boolean }[]
  leads: { 姓名: string; 职务: string }[]
  stats: Record<string, number>
}

export type ActionResult = {
  ok: boolean
  message?: string
  code?: string
  conflict?: {
    镜头编号: string
    你方指令: { 入口: string; 版本: number }
    总控指令: { 入口: string; 版本: number }
  }
  current_holder?: string
  claim_token?: string
  claim_no?: number
  ticket?: RelayTicket
}

type ActionBody = Record<string, unknown>

async function post(path: string, body: ActionBody) {
  const response = await request(path, { method: 'POST', body: JSON.stringify(body) })
  return (await response.json()) as ActionResult
}

export function loadRelayBoard(): Promise<RelayBoard> {
  return fetchJson<RelayBoard>('/api/shot_relay')
}

export function loadPresence(): Promise<{
  机位: { 机位: string; 位点: string; 摄影师: string; 镜头编号: string; 到位确认: boolean; 可确认: boolean; 说明: string }[]
  可确认到位: string[]
  已确认到位: string[]
}> {
  return fetchJson('/api/shot_relay/presence')
}

export function claimShot(id: number, actor: string, seenVersion: number | null, confirmCorrection = false) {
  return post(`/api/shot_relay/${id}/claim`, {
    actor,
    seen_version: seenVersion,
    confirm_correction: confirmCorrection,
  })
}

export function correctEntrance(id: number, actor: string, entrance: string, reason = '') {
  return post(`/api/shot_relay/${id}/entrance`, { actor, entrance, reason })
}

export function confirmPresence(id: number, actor: string) {
  return post(`/api/shot_relay/${id}/presence`, { actor })
}

export function deliverShot(id: number, actor: string, token: string, confirmCorrection = false) {
  return post(`/api/shot_relay/${id}/deliver`, {
    actor,
    claim_token: token,
    confirm_correction: confirmCorrection,
  })
}

export function takeoverShot(id: number, actor: string, substitute: string, reason = '') {
  return post(`/api/shot_relay/${id}/takeover`, { actor, substitute, reason })
}

export function resumeShot(id: number, actor: string, token = '') {
  return post(`/api/shot_relay/${id}/resume`, { actor, claim_token: token }) as Promise<
    ActionResult & { 可以继续交付?: boolean; 当前领取人?: string; 消息?: string; 令牌仍有效?: boolean }
  >
}

export function issueCue(actor: string, shot: string, ceremonyId: number | null) {
  return post('/api/shot_relay/cue', { actor, shot, ceremony_id: ceremonyId }) as Promise<
    ActionResult & {
      decision?: string
      checks?: { 检查项: string; 机位: string; 通过: boolean; 说明: string }[]
      waiting_positions?: string[]
      linked?: { 交接单: number; 镜头编号: string; 环节名称: string; 仪式流程编号: number | null }
    }
  >
}

export function loadReplay(shot: string): Promise<{
  镜头编号: string
  环节名称: string
  交接机位: string
  交接人: string
  机位: string
  机位位点: string
  入场入口: string
  完成入口: string
  状态: string
  事件数: number
  事件记录: {
    序号: number
    时间: string
    动作: string
    操作人: string
    角色: string
    镜头编号: string
    入场入口: string
    入口版本: number
    说明: string
  }[]
}> {
  const response = request(`/api/shot_relay/replay?shot=${encodeURIComponent(shot)}`)
  return response.then(async (res) => {
    if (!res.ok) throw new Error(`镜头 ${shot} 的交接记录读取失败`)
    return await res.json()
  })
}
