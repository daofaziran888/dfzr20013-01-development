<template>
  <section class="page relay-page">
    <header class="page-head">
      <div>
        <h2>镜头接力</h2>
        <p class="page-desc">
          按仪式顺序排列机位：婚礼总控发出拍摄交接单后，下一位摄影师在此接单并查询上一机位交接信息。
          改场只影响尚未完成的镜头，已交付镜头保留完成时的入口。
        </p>
      </div>
      <div class="page-actions relay-actor">
        <label class="relay-actor-pick">
          <span>当前身份</span>
          <select v-model="actor" data-testid="actor-select" @change="clearNotice">
            <option v-for="option in actorOptions" :key="option.name" :value="option.name">
              {{ option.name }}（{{ option.role }}）
            </option>
          </select>
        </label>
        <button class="btn" data-testid="relay-refresh" type="button" @click="reload">刷新交接视图</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" role="alert" data-testid="relay-error">{{ errorMessage }}</p>
    <p v-if="notice" class="relay-notice" data-testid="relay-notice" role="status">
      {{ notice }}
      <button
        v-if="noticeConflict"
        class="btn primary"
        type="button"
        data-testid="confirm-correction"
        @click="acceptCorrection"
      >
        确认改场，继续交付
      </button>
    </p>

    <div class="stat-row">
      <article v-for="item in statCards" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <section class="relay-block" data-testid="position-strip">
      <h3>机位就位</h3>
      <div class="relay-positions">
        <article
          v-for="position in board?.positions ?? []"
          :key="position.机位"
          class="relay-position"
          :class="{ ready: position.到位确认 }"
          :data-testid="`position-${position.机位}`"
        >
          <strong>{{ position.机位 }} · {{ position.位点 }}</strong>
          <span>{{ position.摄影师 || '待命' }}</span>
          <span>{{ position.当前镜头 }} / {{ position.当前状态 }}</span>
          <em>{{ position.到位确认 ? `已确认到位 · ${position.到位确认人}` : '尚未确认到位' }}</em>
        </article>
      </div>
    </section>

    <section class="relay-block">
      <h3>交接视图（按仪式顺序）</h3>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>序</th>
              <th>镜头编号</th>
              <th>环节名称</th>
              <th>机位 / 位点</th>
              <th>上一交接机位</th>
              <th>进场时点</th>
              <th>入场入口</th>
              <th>本页走位指令</th>
              <th>状态</th>
              <th>本页可执行</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="ticket in board?.ceremony ?? []"
              :key="ticket.交接单"
              :data-testid="`relay-row-${ticket.镜头编号}`"
              :data-status="ticket.状态"
              :data-conflict="ticket.走位冲突 ? 'true' : 'false'"
            >
              <td>{{ ticket.仪式顺序 }}</td>
              <td>{{ ticket.镜头编号 }}</td>
              <td>{{ ticket.环节名称 }}</td>
              <td>{{ ticket.机位 }} / {{ ticket.机位位点 }}</td>
              <td>{{ ticket.交接机位 }} · {{ ticket.交接人 }}</td>
              <td>{{ ticket.进场时点 }}</td>
              <td>
                {{ ticket.入场入口 }}
                <small>v{{ ticket.入口版本 }}</small>
                <small v-if="ticket.上一入口" class="relay-was">原「{{ ticket.上一入口 }}」</small>
              </td>
              <td data-testid="local-instruction">
                <template v-if="localInstruction(ticket)">
                  {{ localInstruction(ticket)!.入口 }} v{{ localInstruction(ticket)!.版本 }}
                  <small v-if="localInstruction(ticket)!.版本 !== ticket.入口版本" class="relay-conflict">
                    与总控不一致
                  </small>
                </template>
                <template v-else>—</template>
              </td>
              <td>
                {{ ticket.状态 }}
                <small v-if="ticket.走位冲突" class="relay-conflict">走位指令冲突</small>
                <small v-if="ticket.完成入口" class="relay-done">完成入口「{{ ticket.完成入口 }}」</small>
              </td>
              <td class="row-actions">
                <button
                  v-if="canAct('接单', ticket)"
                  class="link"
                  type="button"
                  :data-testid="`relay-claim-${ticket.镜头编号}`"
                  @click="claim(ticket)"
                >
                  接单
                </button>
                <button
                  v-if="canAct('到位确认', ticket)"
                  class="link"
                  type="button"
                  :data-testid="`relay-presence-${ticket.镜头编号}`"
                  @click="confirmPresence(ticket)"
                >
                  确认到位
                </button>
                <button
                  v-if="canAct('交付', ticket)"
                  class="link"
                  type="button"
                  :data-testid="`relay-deliver-${ticket.镜头编号}`"
                  @click="deliver(ticket)"
                >
                  交付成片
                </button>
                <button
                  v-if="canAct('改场', ticket) && ticket.状态 !== '已交付'"
                  class="link"
                  type="button"
                  :data-testid="`relay-correct-${ticket.镜头编号}`"
                  @click="openCorrection(ticket)"
                >
                  更正入口
                </button>
                <button
                  v-if="canAct('代班', ticket) && ticket.状态 === '已接单'"
                  class="link"
                  type="button"
                  :data-testid="`relay-takeover-${ticket.镜头编号}`"
                  @click="openTakeover(ticket)"
                >
                  安排代班
                </button>
                <button
                  v-if="isPhotographer && ticket.状态 === '已接单'"
                  class="link"
                  type="button"
                  :data-testid="`relay-resume-${ticket.镜头编号}`"
                  @click="resume(ticket)"
                >
                  我掉线了，查状态
                </button>
                <button
                  class="link"
                  type="button"
                  :data-testid="`relay-replay-${ticket.镜头编号}`"
                  @click="openReplay(ticket.镜头编号)"
                >
                  回放交接记录
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="relay-block relay-two-col">
      <div>
        <h3>当前可接（{{ board?.waiting.length ?? 0 }}）</h3>
        <ul class="relay-list" data-testid="waiting-list">
          <li v-for="ticket in board?.waiting ?? []" :key="ticket.交接单">
            <strong>{{ ticket.镜头编号 }} {{ ticket.环节名称 }}</strong>
            <span>{{ ticket.机位 }} · {{ ticket.机位位点 }} · {{ ticket.进场时点 }}</span>
            <span>入场「{{ ticket.入场入口 }}」v{{ ticket.入口版本 }}</span>
            <span>上一位 {{ ticket.交接机位 }} {{ ticket.交接人 }}</span>
          </li>
          <li v-if="!(board?.waiting.length ?? 0)" class="empty-state">没有可接的镜头</li>
        </ul>
      </div>
      <div>
        <h3>已完成（{{ board?.completed.length ?? 0 }}）</h3>
        <ul class="relay-list" data-testid="completed-list">
          <li v-for="ticket in board?.completed ?? []" :key="ticket.交接单">
            <strong>{{ ticket.镜头编号 }} {{ ticket.环节名称 }}</strong>
            <span>{{ ticket.机位 }} 交付人 {{ ticket.交付人 }} · {{ ticket.交付时刻 }}</span>
            <span data-testid="completed-entrance">完成入口「{{ ticket.完成入口 }}」</span>
          </li>
          <li v-if="!(board?.completed.length ?? 0)" class="empty-state">还没有交付成片</li>
        </ul>
      </div>
    </section>

    <section class="relay-block" data-testid="cue-panel">
      <h3>仪式流程 · 下一环节提示</h3>
      <p class="page-desc">
        下发下一环节提示时关联实际镜头编号，先检查谁能确认到位：上一镜头成片已回传、本机位已到位才提示总控可以开场。
      </p>
      <form class="filter-bar relay-cue-form" @submit.prevent="sendCue">
        <label class="filter-item">
          <span>仪式流程环节</span>
          <select v-model="cueCeremonyId" data-testid="cue-ceremony" @change="matchShotToCeremony">
            <option v-for="row in ceremonyRows" :key="row.id" :value="String(row.id)">
              {{ row['环节名称'] }}（{{ row['预定时间'] }}）
            </option>
            <option value="">不关联流程环节</option>
          </select>
        </label>
        <label class="filter-item">
          <span>关联实际镜头编号</span>
          <select v-model="cueShot" data-testid="cue-shot">
            <option v-for="ticket in board?.ceremony ?? []" :key="ticket.交接单" :value="ticket.镜头编号">
              {{ ticket.镜头编号 }} · {{ ticket.环节名称 }}
            </option>
          </select>
        </label>
        <button class="btn primary" type="submit" data-testid="issue-cue">发出下一环节提示</button>
        <button class="btn" type="button" data-testid="check-presence" @click="checkPresence">检查到位</button>
      </form>
      <div v-if="presence" class="relay-presence" data-testid="presence-result">
        <p>已确认到位：{{ presence.已确认到位.join('、') || '无' }}</p>
        <p>仍待确认：{{ presence.可确认到位.join('、') || '无' }}</p>
      </div>
      <div v-if="cueResult" class="relay-cue-result" data-testid="cue-result">
        <p>
          <strong>{{ cueResult.decision }}</strong> ·
          关联 {{ cueResult.linked?.镜头编号 }} {{ cueResult.linked?.环节名称 }}
          <span v-if="cueResult.linked?.仪式流程编号">（仪式流程 #{{ cueResult.linked?.仪式流程编号 }}）</span>
        </p>
        <ul>
          <li v-for="check in cueResult.checks ?? []" :key="check.检查项" :class="{ fail: !check.通过 }">
            {{ check.通过 ? '✓' : '✗' }} {{ check.检查项 }}：{{ check.说明 }}
          </li>
        </ul>
        <p v-if="cueResult.waiting_positions?.length">
          仍要等 {{ cueResult.waiting_positions.join('、') }} 反馈
        </p>
        <p v-else>各机位与上一镜头均已就绪，总控可以开场</p>
      </div>
    </section>

    <div v-if="correctionTicket" class="modal-backdrop" data-testid="correction-modal">
      <form class="modal" @submit.prevent="submitCorrection">
        <h3>更正 {{ correctionTicket.镜头编号 }} 入场入口</h3>
        <p class="page-desc">
          当前「{{ correctionTicket.入场入口 }}」v{{ correctionTicket.入口版本 }}，只影响尚未交付的镜头；
          已交付镜头保留完成时的入口。
        </p>
        <label class="create-field">
          <span>新入场入口</span>
          <input v-model="correctionEntrance" data-testid="correction-entrance" required />
        </label>
        <label class="create-field">
          <span>改场原因</span>
          <input v-model="correctionReason" data-testid="correction-reason" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="correctionTicket = null">取消</button>
          <button class="btn primary" type="submit" data-testid="submit-correction">确认改场</button>
        </div>
      </form>
    </div>

    <div v-if="takeoverTicket" class="modal-backdrop" data-testid="takeover-modal">
      <form class="modal" @submit.prevent="submitTakeover">
        <h3>为 {{ takeoverTicket.镜头编号 }} 安排代班</h3>
        <label class="create-field">
          <span>代班摄影师</span>
          <select v-model="takeoverSubstitute" data-testid="takeover-substitute">
            <option v-for="person in board?.photographers ?? []" :key="person.姓名" :value="person.姓名">
              {{ person.姓名 }}（{{ person.机位 }}）
            </option>
          </select>
        </label>
        <label class="create-field">
          <span>交接说明</span>
          <input v-model="takeoverReason" data-testid="takeover-reason" />
        </label>
        <p class="page-desc">代班接手后，原领取人的旧页面不能继续交付该镜头。</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="takeoverTicket = null">取消</button>
          <button class="btn primary" type="submit" data-testid="submit-takeover">确认代班</button>
        </div>
      </form>
    </div>

    <div v-if="replayData" class="modal-backdrop" data-testid="replay-modal">
      <div class="modal relay-replay">
        <h3>回放 {{ replayData.镜头编号 }} {{ replayData.环节名称 }} 的交接记录</h3>
        <p class="page-desc">
          交接机位 {{ replayData.交接机位 }} · {{ replayData.交接人 }} ｜
          机位 {{ replayData.机位 }} · {{ replayData.机位位点 }} ｜
          完成入口「{{ replayData.完成入口 || '—' }}」
        </p>
        <ol class="relay-timeline" data-testid="replay-events">
          <li v-for="event in replayData.事件记录" :key="event.序号">
            <span class="relay-timeline-time">{{ event.时间 }}</span>
            <strong>{{ event.动作 }}</strong>
            <span>{{ event.操作人 }}（{{ event.角色 }}）</span>
            <span>入口「{{ event.入场入口 }}」v{{ event.入口版本 }}</span>
            <p>{{ event.说明 }}</p>
          </li>
        </ol>
        <div class="page-actions">
          <button class="btn" type="button" data-testid="close-replay" @click="replayData = null">关闭</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { listEntries } from '@/api/backend-service'
import {
  claimShot,
  confirmPresence as confirmShotPresence,
  correctEntrance,
  deliverShot,
  issueCue,
  loadPresence,
  loadRelayBoard,
  loadReplay,
  resumeShot,
  takeoverShot,
} from '@/api/shot-relay'
import type { ActionResult, RelayBoard, RelayTicket } from '@/api/shot-relay'

const LEAD_ACTORS = ['陆明', '郑洁']
const board = ref<RelayBoard | null>(null)
const actor = ref('林哲')
const errorMessage = ref('')
const notice = ref('')
const noticeConflict = ref<{ ticket: RelayTicket; action: 'claim' | 'deliver' } | null>(null)
const presence = ref<Awaited<ReturnType<typeof loadPresence>> | null>(null)
const cueShot = ref('S-03')
const cueCeremonyId = ref('')
const ceremonyRows = ref<{ id: number; 环节名称: string; 预定时间: string }[]>([])
const cueResult = ref<Awaited<ReturnType<typeof issueCue>> | null>(null)
const correctionTicket = ref<RelayTicket | null>(null)
const correctionEntrance = ref('')
const correctionReason = ref('')
const takeoverTicket = ref<RelayTicket | null>(null)
const takeoverSubstitute = ref('宋乔')
const takeoverReason = ref('')
const replayData = ref<Awaited<ReturnType<typeof loadReplay>> | null>(null)

const actorOptions = computed(() => {
  if (!board.value) return [{ name: '林哲', role: '摄影师' }]
  return [
    ...board.value.leads.map((lead) => ({ name: lead.姓名, role: lead.职务 })),
    ...board.value.photographers.map((person) => ({
      name: person.姓名,
      role: person.机位 === '待命' ? '摄影组待命' : `摄影师 · ${person.机位}`,
    })),
  ]
})
const isPhotographer = computed(() => (board.value?.photographers ?? []).some((p) => p.姓名 === actor.value))
const isLead = computed(() => LEAD_ACTORS.includes(actor.value))
const statCards = computed(() => {
  const stats = board.value?.stats ?? {}
  return [
    { label: '镜头总数', value: stats.镜头总数 ?? 0 },
    { label: '当前可接', value: stats.当前可接 ?? 0 },
    { label: '已接单', value: stats.已接单 ?? 0 },
    { label: '已交付', value: stats.已交付 ?? 0 },
    { label: '需协调冲突', value: stats.需协调冲突 ?? 0 },
    { label: '到位已确认', value: stats.到位已确认 ?? 0 },
  ]
})

function clearNotice() {
  notice.value = ''
  noticeConflict.value = null
  errorMessage.value = ''
}

function showError(message: string) {
  errorMessage.value = message
}

function canAct(kind: string, ticket: RelayTicket) {
  if (kind === '接单') {
    return isPhotographer.value && ticket.状态 === '待接单' && (board.value?.waiting ?? []).some((w) => w.交接单 === ticket.交接单)
  }
  if (kind === '到位确认') {
    const ownPosition = (board.value?.photographers ?? []).find((p) => p.姓名 === actor.value)?.机位
    const allowed = ticket.领取人 === actor.value || ownPosition === ticket.机位 || ownPosition === '待命'
    return isPhotographer.value && allowed && ticket.状态 !== '已交付' && !ticket.到位确认
  }
  if (kind === '交付') return isPhotographer.value && ticket.状态 === '已接单'
  if (kind === '改场') return isLead.value
  if (kind === '代班') return isLead.value
  return false
}

async function reload() {
  try {
    board.value = await loadRelayBoard()
    for (const ticket of board.value.ceremony) {
      // 已交付的镜头只读，本页指令跟随完成入口；未交付镜头保留页面打开时的旧指令
      const key = localKey(ticket.交接单)
      if (!localInstructions.value[key] || ticket.状态 === '已交付') {
        localInstructions.value[key] = {
          入口: ticket.状态 === '已交付' ? ticket.完成入口 : ticket.入场入口,
          版本: ticket.入口版本,
        }
      }
    }
    if (!board.value.ceremony.length) return
    if (!board.value.ceremony.some((ticket) => ticket.镜头编号 === cueShot.value)) {
      cueShot.value = board.value.ceremony[0].镜头编号
    }
  } catch (error) {
    showError(error instanceof Error ? error.message : '交接视图读取失败')
  }
}

async function claim(ticket: RelayTicket) {
  clearNotice()
  try {
    const local = localInstruction(ticket)
    const result = await claimShot(ticket.交接单, actor.value, local ? local.版本 : null)
    if (!result.ok) {
      if (result.conflict) {
        notice.value = `${result.message ?? '走位指令冲突'}。` +
          `你方「${result.conflict.你方指令.入口}」v${result.conflict.你方指令.版本}，` +
          `总控「${result.conflict.总控指令.入口}」v${result.conflict.总控指令.版本}。`
        noticeConflict.value = { ticket, action: 'claim' }
        return
      }
      throw new Error(result.message ?? '接单失败')
    }
    notice.value = result.message ?? '接单成功'
    if (result.claim_token) rememberToken(ticket.交接单, result.claim_token)
    await reload()
  } catch (error) {
    showError(error instanceof Error ? error.message : '接单失败')
  }
}

async function acceptCorrection() {
  if (!noticeConflict.value) return
  const { ticket, action } = noticeConflict.value
  const held = heldToken.value
  noticeConflict.value = null
  clearNotice()
  if (action === 'claim') {
    const current = board.value?.ceremony.find((row) => row.交接单 === ticket.交接单) ?? ticket
    const result = await claimShot(ticket.交接单, actor.value, localInstruction(ticket)?.版本 ?? null, true)
    if (!result.ok) return showError(result.message ?? '确认改场失败')
    notice.value = result.message ?? '已按更正后的走位继续'
    if (result.claim_token) rememberToken(ticket.交接单, result.claim_token)
    localInstructions.value[localKey(ticket.交接单)] = { 入口: current.入场入口, 版本: current.入口版本 }
    await reload()
    return
  }
  const result = await deliverShot(ticket.交接单, actor.value, held, true)
  if (!result.ok) return showError(result.message ?? '确认改场失败')
  notice.value = result.message ?? '已按更正后的入口交付'
  delete claimTokens.value[tokenKey(ticket.交接单)]
  await reload()
}

async function confirmPresence(ticket: RelayTicket) {
  clearNotice()
  try {
    const result = await confirmShotPresence(ticket.交接单, actor.value)
    if (!result.ok) throw new Error(result.message ?? '确认到位失败')
    notice.value = result.message ?? '已确认到位'
    await reload()
  } catch (error) {
    showError(error instanceof Error ? error.message : '确认到位失败')
  }
}

// 领单令牌按「当前身份 + 交接单」保存：同一台演示设备切换身份时，
// 代班人能拿到自己的新令牌，原领取人仍握着旧令牌去撞失效校验。
const claimTokens = ref<Record<string, string>>({})
function tokenKey(id: number) {
  return `${actor.value}:${id}`
}
function rememberToken(id: number, token: string) {
  claimTokens.value[tokenKey(id)] = token
}
// 本页走位指令按「身份 + 交接单」保存，代表每位摄影师手上那份交接单：
// 页面第一次看到这张镜头时记下版本，总控之后改场，该摄影师页面仍是旧版本，
// 接单时由后端判定走位冲突。切换身份不会覆盖别人手里的旧指令。
const localInstructions = ref<Record<string, { 入口: string; 版本: number }>>({})

function localKey(id: number) {
  return `${actor.value}:${id}`
}

function localInstruction(ticket: RelayTicket) {
  return localInstructions.value[localKey(ticket.交接单)]
}
const heldToken = computed(() => {
  const ticket = noticeConflict.value?.ticket
  return ticket ? claimTokens.value[tokenKey(ticket.交接单)] ?? '' : ''
})

async function deliver(ticket: RelayTicket) {
  clearNotice()
  try {
    const result = await deliverShot(ticket.交接单, actor.value, claimTokens.value[tokenKey(ticket.交接单)] ?? '')
    if (!result.ok) {
      if (result.conflict) {
        notice.value = result.message ?? '走位指令冲突'
        noticeConflict.value = { ticket, action: 'deliver' }
        return
      }
      throw new Error(result.message ?? '交付失败')
    }
    delete claimTokens.value[tokenKey(ticket.交接单)]
    notice.value = result.message ?? '交付成功'
    await reload()
  } catch (error) {
    showError(error instanceof Error ? error.message : '交付失败')
  }
}

async function resume(ticket: RelayTicket) {
  clearNotice()
  try {
    const result = await resumeShot(ticket.交接单, actor.value, claimTokens.value[tokenKey(ticket.交接单)] ?? '')
    notice.value = `掉线恢复：${result.消息 ?? ''}`
    await reload()
  } catch (error) {
    showError(error instanceof Error ? error.message : '状态查询失败')
  }
}

function openCorrection(ticket: RelayTicket) {
  correctionTicket.value = ticket
  correctionEntrance.value = ticket.入场入口
  correctionReason.value = ''
}

async function submitCorrection() {
  if (!correctionTicket.value) return
  clearNotice()
  const result = await correctEntrance(
    correctionTicket.value.交接单,
    actor.value,
    correctionEntrance.value,
    correctionReason.value,
  )
  if (!result.ok) return showError(result.message ?? '改场失败')
  correctionTicket.value = null
  notice.value = result.message ?? '改场成功'
  await reload()
}

function openTakeover(ticket: RelayTicket) {
  takeoverTicket.value = ticket
  takeoverSubstitute.value = (board.value?.photographers ?? []).find(
    (person) => person.姓名 !== ticket.领取人 && person.姓名 !== ticket.摄影师,
  )?.姓名 ?? '宋乔'
  takeoverReason.value = ''
}

async function submitTakeover() {
  if (!takeoverTicket.value) return
  clearNotice()
  const result = await takeoverShot(
    takeoverTicket.value.交接单,
    actor.value,
    takeoverSubstitute.value,
    takeoverReason.value,
  )
  if (!result.ok) return showError(result.message ?? '代班安排失败')
  if (result.claim_token) rememberToken(takeoverTicket.value.交接单, result.claim_token)
  actor.value = takeoverSubstitute.value
  takeoverTicket.value = null
  notice.value = result.message ?? '代班已接手'
  await reload()
}

async function checkPresence() {
  try {
    presence.value = await loadPresence()
  } catch (error) {
    showError(error instanceof Error ? error.message : '到位检查失败')
  }
}

function matchShotToCeremony() {
  if (!cueCeremonyId.value) return
  const ceremony = ceremonyRows.value.find((row) => String(row.id) === cueCeremonyId.value)
  if (!ceremony) return
  const ticket = board.value?.ceremony.find((row) => row.环节名称 === ceremony.环节名称)
  if (ticket) cueShot.value = ticket.镜头编号
}

async function sendCue() {
  clearNotice()
  try {
    cueResult.value = await issueCue(
      actor.value,
      cueShot.value,
      cueCeremonyId.value ? Number(cueCeremonyId.value) : null,
    )
    if (!cueResult.value.ok) throw new Error(cueResult.value.message ?? '下一环节提示发送失败')
    notice.value = cueResult.value.message ?? ''
    await reload()
  } catch (error) {
    showError(error instanceof Error ? error.message : '下一环节提示发送失败')
  }
}

async function openReplay(shot: string) {
  clearNotice()
  try {
    replayData.value = await loadReplay(shot)
  } catch (error) {
    showError(error instanceof Error ? error.message : '交接记录读取失败')
  }
}

watch(actor, () => {
  noticeConflict.value = null
})

onMounted(async () => {
  try {
    const page = await listEntries('ceremony_flow')
    ceremonyRows.value = page.items.map((row) => ({
      id: Number(row.id),
      环节名称: String(row['环节名称'] ?? ''),
      预定时间: String(row['预定时间'] ?? ''),
    }))
  } catch {
    ceremonyRows.value = []
  }
  await reload()
  await checkPresence()
})
</script>
