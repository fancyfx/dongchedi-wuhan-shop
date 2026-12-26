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

function setPrice(x, cash, total = cash + 500) {
  x.cash_price_wan = cash / 10000
  Object.assign(x.evidence, { cash_yuan: cash, total_yuan: total })
  return x
}

function premiumCar() {
  const x = car()
  Object.assign(x, { plate_date: '2021-07-01', mileage_wan: 4 })
  Object.assign(x.evidence, {
    transfer_count: 1, claims: 0, records: 3,
    scores: { skeleton: 95, power: 95, chassis: 95 },
  })
  return setPrice(x, 53900)
}

test('inclusive thresholds by trim, with a one-yuan boundary on each side', () => {
  for (const [title, id, alt, good, fair, premium] of [
    ['哈弗H6 2021款 第三代 1.5T 自动两驱Max', 47113, false, 49000, 53000, 55000],
    ['哈弗H6 2021款 第三代 2.0T 自动两驱Max版', 49472, false, 51000, 55000, 57000],
    ['哈弗H6 2021款 第三代 2.0T 自动四驱Max版', 49471, false, 51000, 55000, 57000],
    ['瑞虎8 PLUS 2021款 290TGDI DCT豪享版', 47693, false, 51000, 55000, 57000],
    ['瑞虎8 PLUS 2021款 290TGDI DCT豪耀版 6座', 51713, false, 53000, 56000, 58000],
    ['长安CS75 PLUS 2021款 2.0T 自动旗舰型', 47187, true, 51000, 54000, 56000],
    ['博越 2022款 博越X 1.8TD DCT智尊型', 53092, true, 49000, 52000, 54000],
    ['哈弗大狗 2021款 1.5T 两驱边牧版', 47476, true, 49000, 52000, 54000],
  ]) {
    const x = premiumCar()
    x.title = x.specs.catalog_title = title
    x.specs.live_spec_id = id
    for (const [price, tier] of [[good - 1, 'good'], [good, 'good'], [good + 1, 'fair'],
      [fair, 'fair'], [fair + 1, 'premium'], [premium, 'premium']]) {
      const result = selectPreferences([setPrice(x, price)]).ready[0]
      assert.equal(result.alternative, alt)
      assert.equal(result.tier, tier, title + ' ' + price)
    }
    const { ready, pending } = selectPreferences([setPrice(x, premium + 1)])
    assert.equal(ready.length, 0)
    assert.equal(pending.length, alt ? 0 : 1)
    if (!alt) assert.equal(pending[0].tier, null)
  }
})

test('the fee-inclusive ceiling and ordinary safety checks apply in every band', () => {
  for (const cash of [48000, 51000, 54000]) {
    const x = premiumCar()
    assert.equal(selectPreferences([setPrice(x, cash, 60000)]).ready.length, 1)
    assert.equal(checkPreference(setPrice(x, cash, 60001)).tier, null)
    x.evidence.defects = ['行李舱底板水渍']
    assert.equal(checkPreference(setPrice(x, cash)).tier, null)
  }
})

test('premium requires affirmative evidence, falling into fair territory restores eligibility', () => {
  for (const patch of [
    { mileage_wan: 4.01 }, { mileage_wan: 0 },
    ...[{transfer_count:2}, {transfer_count:null}, {claims:1}, {claims:null}, {records:2}, {records:null},
      {scores:{skeleton:94,power:99,chassis:99}}, {defects:['左前悬挂锈蚀']}, {defects:['顶棚改装']}]
      .map(e => ({evidence:{ ...premiumCar().evidence, ...e }})),
  ]) {
    const x = { ...premiumCar(), ...patch }
    assert.equal(checkPreference(x).tier, null)
    assert.equal(checkPreference(setPrice(x, 53000)).tier, 'fair')
  }
  assert.equal(checkPreference(setPrice(car(), 52900)).tier, 'fair')
  assert.equal(checkPreference({ ...premiumCar(), plate_date: '2021-06-30' }).tier, 'premium')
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
    assert.equal(checkPreference(x).band.fair, 52000)
    for (const defect of ['水箱框架变形（非拆卸）', '右前翼子板骨架变形']) {
      assert.equal(checkPreference({ ...x, evidence: { ...x.evidence, defects: [defect] } }), null)
    }
    assert.equal(checkPreference({ ...x, title: title.replace('两驱', '四驱') }), null)
    assert.equal(checkPreference({ ...x, title: title.replace('边牧', '拉布拉多') }), null)
    assert.equal(checkPreference(setPrice(x, 51100)).tier, 'fair')
    setPrice(x, 52001)
    assert.equal(checkPreference(x), null)
  }
})
