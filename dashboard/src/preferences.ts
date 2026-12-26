import type { Listing } from './types'

// Only these exact trims have verified front and rear curtain airbags.
// Dongchedi calls the 1.5T H6 1.5GDIT and omits 两驱. Never inherit across trims.
const targets = [
  { pattern: /^哈弗H62021款第三代1\.5(?:T|GDIT)自动(?:两驱)?MAX版?$/, ids: [47113], limit: 51000 },
  { pattern: /^哈弗H62021款第三代2\.0T自动两驱MAX版?$/, ids: [49472], limit: 53000 },
  { pattern: /^哈弗H62021款第三代2\.0T自动四驱MAX版?$/, ids: [49471], limit: 53000 },
  { pattern: /^(?:奇瑞)?瑞虎8PLUS2021款290TGDIDCT豪享版(?:[56]座)?$/, ids: [47693, 51712], limit: 53000 },
  { pattern: /^(?:奇瑞)?瑞虎8PLUS2021款290TGDIDCT豪耀版(?:[56]座)?$/, ids: [47431, 51713], limit: 53000 },
  // The store uses both brand names and often omits DCT. The two trims have distinct spec IDs.
  { pattern: /^(?:哈弗|长城)大狗2021款1\.5T(?:DCT|自动)?两驱边牧版$/, ids: [47476], limit: 51000, alternative: true },
  { pattern: /^(?:哈弗|长城)大狗2021款1\.5T(?:DCT|自动)?两驱边牧[-—·]?旺财版$/, ids: [49336], limit: 51000, alternative: true },
  { pattern: /^长安CS75PLUS2020款2\.0T自动旗舰型$/, ids: [38163], limit: 53000, alternative: true },
  { pattern: /^长安CS75PLUS2021款2\.0T自动旗舰型$/, ids: [47187], limit: 53000, alternative: true },
  { pattern: /^(?:吉利)?(?:博越2022款博越X|博越X2022款)1\.8TDDCT智尊型$/, ids: [53092], limit: 53000, alternative: true },
  { pattern: /^(?:吉利)?(?:博越2022款博越X|博越X2022款)1\.8TDDCT智领型$/, ids: [52928], limit: 53000, alternative: true },
]

function targetFor(title: string) {
  const key = title.replace(/\s/g, '').toUpperCase()
  return targets.find(t => t.pattern.test(key))
}

export type Preference = { car: Listing; limit: number; alternative: boolean; reasons: string[] }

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

  const cash = e?.cash_yuan ?? 0
  const total = e?.total_yuan ?? 0
  if (!Number.isInteger(cash) || cash <= 0 || !Number.isInteger(total) || total < cash ||
      cash !== Math.round((car.cash_price_wan ?? 0) * 10000)) reasons.push('全款报价待核')
  else if (cash > target.limit || total > 60000) reasons.push('超过目标价')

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

  const scores = e?.scores
  const flags = ['is_accident', 'is_burned', 'is_soaked', 'is_changed_mileage']
  if (!e?.report_id || !Array.isArray(e.defects) ||
      flags.some(k => ![0, '0'].includes(e.conclusion?.[k] ?? ''))) reasons.push('检测结论待核')
  else if (!['skeleton', 'power', 'chassis'].every(k => {
    const n = scores?.[k]
    return typeof n === 'number' && n >= 90 && n <= 100
  })) reasons.push('检测分项未达标')
  const risk = e?.defects?.find(d => /水渍|积水|泥沙|漏水|漏油|渗油|异常磨损|功能异常|(?:翼子板骨架|水箱框架).*(?:变形|切割|焊接)|(?:方向盘|排气管|发动机|制动|安全带|悬挂|线束).*改装/.test(d))
  if (risk) reasons.push(risk)
  if (car.veto_reasons?.length || car.recommendation_gate !== 'PASS' || car.condition_gate !== 'PASS' ||
      !car.plate_date || car.mileage_wan == null || car.mileage_wan < 0 || car.mileage_wan > 10) {
    const reason = car.veto_reasons?.[0]
    if (reason && !reasons.includes(reason)) reasons.push(reason)
    else if (!reasons.length) reasons.push('入库核验未通过')
  }
  // Only show alternatives when they qualify. The two priority models stay visible with blockers.
  if (target.alternative && reasons.length) return null
  return { car, limit: target.limit, alternative: !!target.alternative, reasons }
}

export function selectPreferences(rows: Listing[]) {
  const matches = rows.map(checkPreference).filter((m): m is Preference => !!m)
  return { ready: matches.filter(m => !m.reasons.length), pending: matches.filter(m => m.reasons.length) }
}
