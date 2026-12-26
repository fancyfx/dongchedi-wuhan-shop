// Run with node --experimental-strip-types --test tests/preferences.test.mjs
import test from 'node:test'
import assert from 'node:assert/strict'
import { checkPreference, selectPreferences } from '../src/preferences.ts'

function car() {
  return {
    sku: '42', shop_id: '118608', is_self_trade_car: true, listed: true,
    title: '哈弗H6 2021款 第三代 1.5GDIT 自动Max版',
    plate_date: '2021-05-11', mileage_wan: 5.59, cash_price_wan: 5.1,
    sale_status: 'on_sale', product_status: 1, is_pre_sale: false,
    condition_gate: 'PASS', recommendation_gate: 'PASS', rank: null,
    specs: {
      catalog_title: '哈弗H6 2021款 第三代 1.5T 自动两驱Max',
      verified: true, live_spec_id: 47113, match_level: 'exact_trim',
      features: { esp: true, airbags: 6, acc: true, aeb: true, camera_360: true },
    },
    evidence: {
      sku: '42', shop_id: '118608', direct: true, source_type: 2, can_order: true,
      report_id: 'abc', cash_yuan: 51000, total_yuan: 51500, defects: [],
      scores: { skeleton: 90, power: 90, chassis: 90 },
      conclusion: { is_accident: 0, is_burned: 0, is_changed_mileage: 0, is_soaked: 0 },
    },
  }
}

test('unranked exact trims, both drivetrains and price thresholds', () => {
  const x = car()
  assert.equal(selectPreferences([x]).ready.length, 1)
  for (const [title, id, alt] of [
    ['哈弗H6 2021款 第三代 2.0T 自动两驱Max版', 49472, false],
    ['哈弗H6 2021款 第三代 2.0T 自动四驱Max版', 49471, false],
    ['瑞虎8 PLUS 2021款 290TGDI DCT豪享版', 47693, false],
    ['瑞虎8 PLUS 2021款 290TGDI DCT豪耀版 6座', 51713, false],
    ['长安CS75 PLUS 2021款 2.0T 自动旗舰型', 47187, true],
    ['博越 2022款 博越X 1.8TD DCT智尊型', 53092, true],
  ]) {
    x.title = x.specs.catalog_title = title
    x.specs.live_spec_id = id
    x.cash_price_wan = 5.3
    Object.assign(x.evidence, { cash_yuan: 53000, total_yuan: 53500 })
    assert.equal(selectPreferences([x]).ready[0].alternative, alt)
    x.cash_price_wan = 5.31
    x.evidence.cash_yuan = 53100
    assert.equal(selectPreferences([x]).ready.length, 0)
    assert.equal(selectPreferences([x]).pending.length, alt ? 0 : 1)
  }
})

test('do not infer eligibility from the series or an unrelated SKU', () => {
  for (const title of ['哈弗H6 2021款 国潮版 1.5T 自动冠军版','哈弗H6 2021款 第三代 1.5GDIT 自动Pro版',
    '长城大狗 2021款 1.5T 两驱 边牧-旺财版','哈弗大狗 2021款 1.5T 两驱 边牧版',
    '博越 2022款 博越X 1.8TD DCT智慧型','长安CS75 PLUS 2021款 1.5T 自动豪华型',
    '瑞虎8 PLUS 2021款 290TGDI DCT豪情版']) assert.equal(checkPreference({ ...car(), title }), null)
  for (const patch of [{sale_status:'sold'}, {is_self_trade_car:false}, {shop_id:'999'}, {source_type_name:'寄售'}]) {
    assert.equal(checkPreference({ ...car(), ...patch }), null)
  }
})

test('incomplete, risky or unavailable priority cars cannot trigger', () => {
  for (const patch of [
    { listed:false }, { sale_status:'reserved' }, { is_pre_sale:true }, { recommendation_gate:'REVIEW' },
    { evidence:undefined }, { specs:{} }, { specs:{ ...car().specs, live_spec_id:49471 } },
    { specs:{ ...car().specs, features:{ ...car().specs.features, acc:false } } },
    ...[{report_id:null}, {can_order:false}, {scores:{}}, {conclusion:{}}, {total_yuan:60001},
        {cash_yuan:48000}, {defects:['行李舱底板水渍']}, {defects:['方向盘改装']},
        {scores:{skeleton:89,power:99,chassis:99}}].map(e => ({evidence:{ ...car().evidence, ...e }})),
  ]) assert.equal(selectPreferences([{ ...car(), ...patch }]).pending.length, 1)
})

test('Tiggo trim with no verified seat count stays pending', () => {
  const x = { ...car(), title: '瑞虎8 PLUS 2021款 290TGDI DCT豪享版', specs: {} }
  assert.deepEqual(checkPreference(x).reasons, ['座位数及标配待核'])
})

test('only verified 2021 1.5T front-drive Border Collie trims qualify as alternatives', () => {
  for (const [title, id, grade] of [
    ['长城大狗 2021款 1.5T 两驱 边牧-旺财版', 49336, '边牧-旺财版'],
    ['哈弗大狗 2021款 1.5T DCT两驱边牧版', 47476, '边牧版'],
  ]) {
    const x = car()
    x.title = title
    x.specs.catalog_title = '长城大狗 2021款 1.5T DCT两驱' + grade
    x.specs.live_spec_id = id
    assert.equal(checkPreference(x).alternative, true)
    assert.equal(checkPreference(x).limit, 51000)
    for (const defect of ['水箱框架变形（非拆卸）', '右前翼子板骨架变形']) {
      assert.equal(checkPreference({ ...x, evidence: { ...x.evidence, defects: [defect] } }), null)
    }
    assert.equal(checkPreference({ ...x, title: title.replace('两驱', '四驱') }), null)
    assert.equal(checkPreference({ ...x, title: title.replace('边牧', '拉布拉多') }), null)
    x.cash_price_wan = 5.11
    x.evidence.cash_yuan = 51100
    assert.equal(checkPreference(x), null)
  }
})
