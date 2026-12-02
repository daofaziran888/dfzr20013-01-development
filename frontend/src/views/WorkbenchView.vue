<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="row-actions">
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <section v-if="meta.key === 'ceremony_flow'" class="relay-block cue-inline" data-testid="ceremony-cue-panel">
      <h3>下一环节提示 · 关联拍摄交接单</h3>
      <p class="page-desc">
        选择本环节对应的实际镜头编号后发出提示；交接视图会先核对上一镜头成片是否回传、本机位是否确认到位，
        再告诉总控可以开场还是仍要等机位反馈。
      </p>
      <form class="filter-bar" @submit.prevent="sendCeremonyCue">
        <label class="filter-item">
          <span>本环节镜头</span>
          <select v-model="cueLink" data-testid="ceremony-cue-shot">
            <option value="">选择镜头</option>
            <option v-for="ticket in cueTickets" :key="ticket.交接单" :value="ticket.镜头编号">
              {{ ticket.镜头编号 }} · {{ ticket.环节名称 }} · {{ ticket.机位 }}
            </option>
          </select>
        </label>
        <button class="btn primary" data-testid="ceremony-cue-send" type="submit">发出下一环节提示</button>
      </form>
      <p v-if="cueMessage" class="relay-cue-result" data-testid="ceremony-cue-result">{{ cueMessage }}</p>
      <ul v-if="cueChecks.length" class="cue-checks" data-testid="ceremony-cue-checks">
        <li v-for="check in cueChecks" :key="check.检查项" :class="{ fail: !check.通过 }">
          {{ check.通过 ? '✓' : '✗' }} {{ check.检查项 }}：{{ check.说明 }}
        </li>
      </ul>
    </section>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" :required="meta.fields.slice(0, 3).includes(field)" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  createEntry,
  downloadEntries,
  listEntries,
  moduleMeta,
  runAction as applyAction,
} from '@/api/backend-service'
import { issueCue, loadRelayBoard } from '@/api/shot-relay'
import type { RelayTicket } from '@/api/shot-relay'
import type { EntryRow } from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const cueTickets = ref<RelayTicket[]>([])
const cueLink = ref('')
const cueMessage = ref('')
const cueChecks = ref<{ 检查项: string; 说明: string; 通过: boolean }[]>([])

async function refreshCueTickets() {
  if (meta.key !== 'ceremony_flow') return
  try {
    const payload = await loadRelayBoard()
    cueTickets.value = payload.ceremony
  } catch {
    cueTickets.value = []
  }
}

async function sendCeremonyCue() {
  cueMessage.value = ''
  cueChecks.value = []
  if (!cueLink.value) {
    cueMessage.value = '请先选择本环节对应的实际镜头编号'
    return
  }
  try {
    const ticket = cueTickets.value.find((item) => item.镜头编号 === cueLink.value)
    const row = ticket
      ? rows.value.find((item) => String(item['环节名称']) === ticket.环节名称)
      : undefined
    const result = await issueCue('陆明', cueLink.value, row ? Number(row.id) : null)
    if (!result.ok) throw new Error(result.message ?? '下一环节提示发送失败')
    cueMessage.value = `${result.message ?? ''}${ticket ? `（${ticket.环节名称}）` : ''}`
    cueChecks.value = result.checks ?? []
  } catch (error) {
    cueMessage.value = error instanceof Error ? error.message : '下一环节提示发送失败'
  }
}

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(async () => {
  await reload()
  await refreshCueTickets()
})
</script>
