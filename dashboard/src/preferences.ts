import type { Listing } from './types'

// Full-payment vehicle prices in yuan. The 60,000 ceiling applies separately to the total with fees.
export const priceBands = {
  h6_15: { label: '第三代 H6 Max 1.5T', good: 49000, fair: 53000, premium: 55000 },
  h6_20: { label: '第三代 H6 Max 2.0T', good: 51000, fair: 55000, premium: 57000 },
  tiggoComfort: { label: '瑞虎 8 PLUS 豪享', good: 51000, fair: 55000, premium: 57000 },
  tiggoLuxury: { label: '瑞虎 8 PLUS 豪耀', good: 53000, fair: 56000, premium: 58000 },
  dog: { label: '大狗 1.5T 两驱边牧 / 边牧旺财', good: 49000, fair: 52000, premium: 54000 },
  cs75: { label: 'CS75 PLUS 2.0T 旗舰', good: 51000, fair: 54000, premium: 56000 },
  boyue: { label: '博越 X 智尊 / 智领', good: 49000, fair: 52000, premium: 54000 },
} as const

type PriceBand = typeof priceBands[keyof typeof priceBands]
type Tier = 'good' | 'fair' | 'premium'

// Only these exact trims have verified front and rear curtain airbags.
// Dongchedi calls the 1.5T H6 1.5GDIT and omits 两驱. Never inherit across trims.
const targets = [
  { pattern: /^哈弗H62021款第三代1\.5(?:T|GDIT)自动(?:两驱)?MAX版?$/, ids: [47113], band: priceBands.h6_15 },
  { pattern: /^哈弗H62021款第三代2\.0T自动两驱MAX版?$/, ids: [49472], band: priceBands.h6_20 },
  { pattern: /^哈弗H62021款第三代2\.0T自动四驱MAX版?$/, ids: [49471], band: priceBands.h6_20 },
  { pattern: /^(?:奇瑞)?瑞虎8PLUS2021款290TGDIDCT豪享版(?:[56]座)?$/, ids: [47693, 51712], band: priceBands.tiggoComfort },
  { pattern: /^(?:奇瑞)?瑞虎8PLUS2021款290TGDIDCT豪耀版(?:[56]座)?$/, ids: [47431, 51713], band: priceBands.tiggoLuxury },
  // The store uses both brand names and often omits DCT. The two trims have distinct spec IDs.
  { pattern: /^(?:哈弗|长城)大狗2021款1\.5T(?:DCT|自动)?两驱边牧版$/, ids: [47476], band: priceBands.dog, alternative: true },
  { pattern: /^(?:哈弗|长城)大狗2021款1\.5T(?:DCT|自动)?两驱边牧[-—·]?旺财版$/, ids: [49336], band: priceBands.dog, alternative: true },
  { pattern: /^长安CS75PLUS2020款2\.0T自动旗舰型$/, ids: [38163], band: priceBands.cs75, alternative: true },
  { pattern: /^长安CS75PLUS2021款2\.0T自动旗舰型$/, ids: [47187], band: priceBands.cs75, alternative: true },
  { pattern: /^(?:吉利)?(?:博越2022款博越X|博越X2022款)1\.8TDDCT智尊型$/, ids: [53092], band: priceBands.boyue, alternative: true },
  { pattern: /^(?:吉利)?(?:博越2022款博越X|博越X2022款)1\.8TDDCT智领型$/, ids: [52928], band: priceBands.boyue, alternative: true },
]

function targetFor(title: string) {
  const key = title.replace(/\s/g, '').toUpperCase()
  return targets.find(t => t.pattern.test(key))
}

export type Preference = {
  car: Listing
  band: PriceBand
  tier: Tier | null
  alternative: boolean
  reasons: string[]
}

function meetsInspection(car: Listing, minimum: number) {
  return ['skeleton', 'power', 'chassis'].every(k => {
    const n = car.evidence?.scores?.[k]
    return typeof n === 'number' && n >= minimum && n <= 100
  })
}

// The feed only supplies counts. Never infer claim severity or a continuous history from them.
function premiumChecks(car: Listing): string[] {
  const e = car.evidence
  const reasons: string[] = []
  if (car.mileage_wan == null || !(car.mileage_wan > 0 && car.mileage_wan <= 4)) reasons.push('里程待核或超过 4 万公里')
  if (e?.transfer_count !== 0 && e?.transfer_count !== 1) reasons.push('过户未知或超过 1 次')
  if (!meetsInspection(car, 95)) reasons.push('检测三项需均达 95 分')
  if (e?.claims !== 0) reasons.push(e?.claims == null ? '出险记录未知' : '出险程度未核实')
  if (!Number.isInteger(e?.records) || (e?.records ?? 0) < 3) reasons.push('维保记录不足 3 条或未知')
  const issue = e?.defects?.find(d => /改装|变形|渗漏|开裂|异常|待更换|严重磨损|损坏|锈蚀|切割|焊接|缺失/.test(d))
  if (issue) reasons.push('需核整备成本 · ' + issue)
  return reasons
}

export function checkPreference(car: Listing): Preference | null {
  const target = targetFor(car.title)
  const e = car.evidence
  if (!target || car.shop_id !== '118608' || !car.is_self_trade_car ||
      car.source_type_name?.includes('寄售') || car.sale_status === 'sold' ||
      (e?.shop_id && e.shop_id !== '118608') || (e?.sku && e.sku !== car.sku) ||
      e?.direct === false || (e?.source_type != null && ![2, 8].includes(e.source_type))) return null

  const reasons: string[] = []
  if (car.sale_status === 'reserved' || car.product_status === 5) reasons.push('已锁单')
  else if (car.is_pre_sale) reasons.push('预售中')
  else if (!car.listed || car.sale_status !== 'on_sale' || car.product_status !== 1 ||
           car.is_pre_sale !== false || !e?.can_order) reasons.push('可订状态待核')
  if (!e?.direct || !e.source_type || !e.sku || !e.shop_id) reasons.push('自营来源待核')

  const { band } = target
  let tier: Tier | null = null
  const cash = e?.cash_yuan ?? 0
  const total = e?.total_yuan ?? 0
  if (!Number.isInteger(cash) || cash <= 0 || !Number.isInteger(total) || total < cash ||
      cash !== Math.round((car.cash_price_wan ?? 0) * 10000)) reasons.push('全款报价待核')
  else if (total > 60000) reasons.push('含费超过 6 万元')
  else if (cash > band.premium) reasons.push('超过精品车价上限')
  else if (cash <= band.good) tier = 'good'
  else if (cash <= band.fair) tier = 'fair'
  else tier = 'premium'

  const spec = car.specs
  const features = spec?.features
  if (spec?.verified !== true || spec.match_level !== 'exact_trim' ||
      !target.ids.includes(Number(spec.live_spec_id)) ||
      targetFor(spec.catalog_title ?? '') !== target ||
      !['esp', 'aeb', 'acc', 'camera_360'].every(k => features?.[k] === true) ||
      !(Number(features?.airbags) >= 6)) {
    const missingSeats = /瑞虎/.test(car.title) && !/[56]座/.test(car.title) && !spec?.verified
    reasons.push(missingSeats ? '座位数及标配待核' : '标配待核')
  }

  const flags = ['is_accident', 'is_burned', 'is_soaked', 'is_changed_mileage']
  if (!e?.report_id || !Array.isArray(e.defects) ||
      flags.some(k => ![0, '0'].includes(e.conclusion?.[k] ?? ''))) reasons.push('检测结论待核')
  else if (!meetsInspection(car, 90)) reasons.push('检测分项未达标')
  const risk = e?.defects?.find(d => /水渍|积水|泥沙|漏水|漏油|渗油|异常磨损|功能异常|(?:翼子板骨架|水箱框架).*(?:变形|切割|焊接)|(?:方向盘|排气管|发动机|制动|安全带|悬挂|线束).*改装/.test(d))
  if (risk) reasons.push(risk)
  if (car.veto_reasons?.length || car.recommendation_gate !== 'PASS' || car.condition_gate !== 'PASS' ||
      !car.plate_date || car.mileage_wan == null || car.mileage_wan < 0 || car.mileage_wan > 10) {
    const reason = car.veto_reasons?.[0]
    if (reason && !reasons.includes(reason)) reasons.push(reason)
    else if (!reasons.length) reasons.push('入库核验未通过')
  }
  if (tier === 'premium' && !reasons.length) {
    const missing = premiumChecks(car)
    if (missing.length) reasons.push('未满足溢价条件', ...missing)
  }
  // Only show alternatives when they qualify. The two priority models stay visible with blockers.
  if (target.alternative && reasons.length) return null
  return { car, band, tier: reasons.length ? null : tier, alternative: !!target.alternative, reasons }
}

export function selectPreferences(rows: Listing[]) {
  const matches = rows.map(checkPreference).filter((m): m is Preference => !!m)
  return { ready: matches.filter(m => !m.reasons.length), pending: matches.filter(m => m.reasons.length) }
}
