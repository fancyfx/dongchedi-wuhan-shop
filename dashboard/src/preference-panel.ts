import { esc } from './drawer'
import { priceBands, selectPreferences, type Preference } from './preferences'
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

const tierText = {
  good: { label: '好价', action: '好价 · 优先约看' },
  fair: { label: '合理价', action: '合理价 · 值得关注' },
  premium: { label: '溢价候选', action: '精品溢价候选 · 建议议价' },
}

function priceTable() {
  return `<table class="pref-bands">
    <caption>各档全款车价上限（万元，含边界）</caption>
    <thead><tr><th scope="col">车型</th><th scope="col">好价</th><th scope="col">合理价</th><th scope="col">精品档</th></tr></thead>
    <tbody>${Object.values(priceBands).map(band => `<tr>
      <th scope="row">${esc(band.label)}</th>
      <td>${band.good / 10000}</td><td>${band.fair / 10000}</td><td>${band.premium / 10000}</td>
    </tr>`).join('')}</tbody>
  </table>`
}

function rowHtml(match: Preference, today: TodayUpdates, stamp: string) {
  const { car, alternative, tier, band, reasons } = match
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
    <div class="pref-name">
      ${tier ? `<b class="pref-tier ${tier}">${tierText[tier].action}</b>` : ''}
      <strong>${alternative ? '备选 · ' : ''}${esc(car.title)}</strong>
      ${change ? `<b>${esc(change)}</b>` : ''}${link}</div>
    <div class="pref-price">${cash ? `车价 ${esc(cash / 10000)} 万` : '车价待核'} · ${total ? `含费 ${esc(total / 10000)} 万` : '含费待核'} · 合理价上限 ${band.fair / 10000} 万</div>
    ${cash && cash > band.fair && !reasons.includes('全款报价待核')
      ? `<div class="pref-hold">车价再降 ${(cash - band.fair).toLocaleString('zh-CN')} 元可到合理价上限。</div>` : ''}
    ${tier === 'premium' ? '<p class="pref-hold">付溢价前请核对历次里程、连续保养凭证和整备报价。</p>' : ''}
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
  const groups = (['good', 'fair', 'premium'] as const).map(tier => {
    const cars = data?.ready.filter(m => m.tier === tier) ?? []
    // Prefer later registrations for a premium without hiding older, well-documented cars.
    if (tier === 'premium') {
      cars.sort((a, b) => Number((b.car.plate_date ?? '') >= '2021-07-01') - Number((a.car.plate_date ?? '') >= '2021-07-01'))
    }
    return { label: tierText[tier].label, cars }
  })
  const breakdown = groups.filter(g => g.cars.length).map(g => `${g.label} ${g.cars.length}`).join(' · ')
  const status = data === undefined ? '正在核对入库车辆…' : data === null ? '库存读取失败，请刷新重试'
    : count ? breakdown : '暂无达标车源'
  const rows = groups.flatMap(g => g.cars).map(m => rowHtml(m, today, stamp)).join('')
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
    <div class="pref-targets">第三代 H6 Max · 瑞虎 8 PLUS 豪享 / 豪耀 <span>含费全款 ≤ 6 万 · 按车款分三档</span></div>
    ${rows}
    <div class="pref-foot">
      ${pending.length ? `<details class="pref-pending"><summary>${esc(pendingLabel)}（${esc(pending[0].reasons[0])}${pending.length > 1 ? '等' : ''}）</summary>
        ${pending.map(m => rowHtml(m, today, stamp)).join('')}</details>` : ''}
      <details class="pref-rules"><summary>价格分档与筛选标准</summary>
        ${priceTable()}
        <p>重点看 2021 款第三代 H6 自动 Max 和瑞虎 8 PLUS 290TGDI 豪享、豪耀。备选仅展示达标的 2021 款大狗、2020–2021 款 CS75 PLUS 和 2022 款博越 X。</p>
        <p>各档按车价判断，含平台费用不超过 6 万元，保险与整备另计。以上为选购参考，非成交估价。</p>
        <p>仅武汉店自营可订现车，须通过 V5 核验，骨架、动力、底盘各 ≥ 90 分，无可疑进水、漏油或重要改装等风险。核实标配气帘、ESP、主动刹车、ACC 和 360° 影像。</p>
        <p>超过合理价只看精品溢价候选。优先展示 2021 年 7 月起上牌的车。要求里程 ≤ 4 万公里，过户 ≤ 1 次，三项均 ≥ 95 分，平台出险记录为 0、维保记录 ≥ 3 条，且没有明显整备风险。记录条数无法证明保养连续，仍需核实。</p>
        <p>检查全部入库车辆，不受下方筛选或排名影响。价格和可订状态以入库时为准，约看前请核实原车和理赔记录。<a href="/data/index.html#dagou" target="_blank" rel="noopener noreferrer"><u>大狗入选依据 ↗</u></a></p>
      </details>
    </div>
  </section>`
}
