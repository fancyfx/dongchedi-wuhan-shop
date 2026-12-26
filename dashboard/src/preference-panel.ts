import { esc } from './drawer'
import { selectPreferences, type Preference } from './preferences'
import type { TodayUpdates } from './today'
import './preference-panel.css'

export async function loadPreferences() {
  try {
    const response = await fetch('/data/listings-filtered.json', { cache: 'no-cache' })
    if (!response.ok) return null
    const rows = await response.json()
    return Array.isArray(rows) ? selectPreferences(rows) : null
  } catch {
    return null
  }
}

function changeLabel(match: Preference, today: TodayUpdates, stamp: string) {
  if (today.source !== 'snapshot' || today.date !== stamp.slice(0, 10).replaceAll('-', '')) return ''
  const change = today.items.find(row => row.sku === match.car.sku)
  if (change?.change_type === 'added') return '本次新入库'
  if (change?.change_type === 'restored_on_sale') return '恢复在售'
  if (change?.change_type === 'updated_price' && change.old_price && change.new_price &&
      change.new_price < change.old_price && change.new_price === match.car.cash_price_wan) {
    return '降价 ' + Math.round((change.old_price - change.new_price) * 10000) + ' 元'
  }
  return ''
}

function rowHtml(match: Preference, today: TodayUpdates, stamp: string) {
  const { car, alternative, limit, reasons } = match
  const e = car.evidence
  const cash = e?.cash_yuan
  const total = e?.total_yuan
  const scores = e?.scores
  const change = changeLabel(match, today, stamp)
  const facts = [
    car.plate_date ? car.plate_date.slice(0, 7) + ' 上牌' : '上牌待核',
    car.mileage_wan != null ? car.mileage_wan + ' 万公里' : '里程待核',
    '过户 ' + (e?.transfer_count ?? '待核'), '出险 ' + (e?.claims ?? '未知'),
    '维保记录 ' + (e?.records ?? '未知'),
  ]
  if (scores && scores.skeleton != null) {
    facts.push('骨架 ' + scores.skeleton, '动力 ' + (scores.power ?? '—'), '底盘 ' + (scores.chassis ?? '—'))
  }
  const link = /^https:\/\/m\.dcdapp\.com\//.test(car.detail_url)
    ? `<a href="${esc(car.detail_url)}" target="_blank" rel="noopener noreferrer">车源 ${esc(car.sku)} ↗</a>`
    : esc(car.sku)
  return `<article class="pref-row">
    <div class="pref-name"><strong>${alternative ? '备选 · ' : ''}${esc(car.title)}</strong>
      ${change ? `<b>${esc(change)}</b>` : ''}${link}</div>
    <div class="pref-price">${cash ? `车价 ${esc(cash / 10000)} 万` : '车价待核'} · ${total ? `含费 ${esc(total / 10000)} 万` : '含费待核'} · 目标 ≤ ${limit / 10000} 万</div>
    ${reasons.length ? `<div class="pref-hold">${esc(reasons.join(' · '))}</div>` : ''}
    ${reasons.length ? '' : `<p>${esc(facts.join(' · '))}</p>`}
    <details><summary>查看检测与记录</summary>
      ${reasons.length ? `<p>${esc(facts.join(' · '))}</p>` : ''}
      <p>${e?.report_id ? '检测报告 ' + esc(e.report_id) : '检测报告待补'} · ${esc(e?.defects?.join('、') || '请核对原始检测图注')}</p>
    </details>
  </article>`
}

type Results = Awaited<ReturnType<typeof loadPreferences>>

export function preferencePanel(data: Results | undefined, today: TodayUpdates, stamp: string) {
  const count = data?.ready.length ?? 0
  const status = data === undefined ? '正在核对入库车辆…' : data === null ? '库存读取失败，请刷新重试'
    : count ? `${count} 辆达标可约看` : '暂无达标车源'
  const rows = data?.ready.map(m => rowHtml(m, today, stamp)).join('') ?? ''
  const pending = data?.pending ?? []
  const pendingLabel = pending.length === 1
    ? pending[0].car.title.replace(/2021款|290TGDI|DCT|自动/g, '').replace(/\s+/g, ' ').trim()
    : pending.length + ' 辆暂不推荐'
  return `<section class="pref-panel${count ? ' has-match' : ''}" aria-label="SUV 偏好提醒">
    <div class="pref-header">
      <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21a3 3 0 0 0 4 0"/></svg>
      <h2>SUV 偏好提醒</h2><strong role="status">${status}</strong>
      <span>${stamp ? esc(stamp.slice(0, 10)) + ' 入库数据' : '随入库更新'}</span>
    </div>
    <div class="pref-targets">第三代 H6 Max · 1.5T ≤ 5.1 万 / 2.0T ≤ 5.3 万 <span>瑞虎 8 PLUS · 豪享 / 豪耀 ≤ 5.3 万</span></div>
    ${rows}
    <div class="pref-foot">
      ${pending.length ? `<details class="pref-pending"><summary>${esc(pendingLabel)}（${esc(pending[0].reasons[0])}${pending.length > 1 ? '等' : ''}）</summary>
        ${pending.map(m => rowHtml(m, today, stamp)).join('')}</details>` : ''}
      <details class="pref-rules"><summary>筛选标准</summary>
        <p>重点看 2021 款第三代 H6 自动 Max 和瑞虎 8 PLUS 290TGDI 豪享、豪耀。</p>
        <p>备选仅在达标时展示。2021 款大狗 1.5T 两驱边牧版、边牧旺财版 ≤ 5.1 万。2020–2021 款 CS75 PLUS 2.0T 旗舰、2022 款博越 X 智尊与智领 ≤ 5.3 万。</p>
        <p>目标价按全款车价，含平台费用 ≤ 6 万。仅武汉店自营可订现车，须通过 V5 核验，骨架、动力、底盘各 ≥ 90 分，无可疑进水、漏油或重要改装等风险。核实标配气帘、ESP、主动刹车、ACC 和 360° 影像。</p>
        <p>检查全部入库车辆，不受下方筛选或排名影响。价格和可订状态以入库时为准，约看前请核实原车和理赔记录。<a href="/data/index.html#dagou" target="_blank" rel="noopener noreferrer"><u>大狗入选依据 ↗</u></a></p>
      </details>
    </div>
  </section>`
}
