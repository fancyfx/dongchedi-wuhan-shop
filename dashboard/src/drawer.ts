import type { BoardKey, Listing, SortKey } from './types'

function cashPrice(item: Listing): number {
  return Number(item.effective_price_wan ?? item.cash_price_wan ?? item.price)
}

export function esc(s: unknown): string {
  return String(s ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}

export function coverUrl(item: Listing): string {
  return `/images/${encodeURIComponent(item.sku)}.jpg`
}

export function coverImgHtml(item: Listing, cls = ''): string {
  const local = coverUrl(item)
  const fallback = item.cover ? esc(item.cover) : ''
  const onErr = fallback
    ? `if(!this.dataset.fb){this.dataset.fb='1';this.src='${fallback}';}else{this.style.display='none';this.nextElementSibling.style.display='grid';}`
    : `this.style.display='none';this.nextElementSibling.style.display='grid';`
  return `
    <img class="${cls}" src="${local}" alt="${esc(item.title)}" loading="lazy" onerror="${onErr}" />
    <div class="cover-placeholder" style="display:none">
      <span>暂无实拍图</span>
      <small>SKU ${esc(item.sku)}</small>
    </div>`
}

export function gearboxClass(tier?: string): string {
  if (tier === 'E_CVT') return 'gb-ecvt'
  if (tier === 'AT') return 'gb-at'
  if (tier === 'CVT') return 'gb-cvt'
  if (tier === 'WET_DCT') return 'gb-dct'
  return 'gb-other'
}

export function miniMetersHtml(item: Listing): string {
  const ss = item.sort_scores
  const dims: { label: string; val: number | null | undefined; cls: string }[] = [
    { label: '三大件', val: ss?.powertrain_score, cls: 'dim-pt' },
    { label: '空间', val: ss?.space_score, cls: 'dim-sp' },
    { label: '配置', val: ss?.config_score, cls: 'dim-cfg' },
    { label: '车况', val: ss?.condition_score, cls: 'dim-cond' },
    { label: '性价比', val: ss?.value_price_score ?? ss?.price_score, cls: 'dim-val' },
  ]
  return `
    <div class="mini-meters">
      ${dims
        .map((d) => {
          const v = typeof d.val === 'number' && Number.isFinite(d.val) ? Math.max(0, Math.min(100, d.val)) : 0
          return `
            <div class="mm-cell">
              <span class="mm-lbl">${d.label}</span>
              <strong class="mm-num">${typeof d.val === 'number' ? d.val.toFixed(0) : '—'}</strong>
              <span class="mm-track"><span class="mm-fill ${d.cls}" style="width:${v.toFixed(0)}%"></span></span>
            </div>`
        })
        .join('')}
    </div>`
}

export function scoreBarsHtml(item: Listing, compact = false): string {
  const ss = item.sort_scores
  const isValue = item.board_scope === 'value' || ss?.mode === 'value'
  const dims: { label: string; val: number | null | undefined; cls: string }[] = [
    { label: isValue ? '三大件/保值' : '耐静置/好修', val: ss?.powertrain_score, cls: 'dim-pt' },
    { label: isValue ? '均衡空间' : '大空间装载', val: ss?.space_score, cls: 'dim-sp' },
    { label: isValue ? '实用配置' : '智驾舒适高配', val: ss?.config_score, cls: 'dim-cfg' },
    { label: '里程车况', val: ss?.condition_score, cls: 'dim-cond' },
    { label: isValue ? '价格/油耗值' : '全款折旧值', val: ss?.value_price_score ?? ss?.price_score, cls: 'dim-val' },
  ]
  return `
    <div class="dim-bars ${compact ? 'compact' : ''}">
      ${dims
        .map((d) => {
          const v = typeof d.val === 'number' && Number.isFinite(d.val) ? Math.max(0, Math.min(100, d.val)) : 0
          return `
            <div class="dim-row">
              <span class="dim-lbl">${d.label}</span>
              <span class="dim-track"><span class="dim-fill ${d.cls}" style="width:${v.toFixed(0)}%"></span></span>
              <span class="dim-num">${typeof d.val === 'number' ? d.val.toFixed(0) : '—'}</span>
            </div>`
        })
        .join('')}
    </div>`
}

export function renderFilterSheetBody(opts: {
  board: BoardKey
  q: string
  priceMax: string
  sort: SortKey
  shownCount: number
  totalCount: number
}): string {
  const boardLbl = opts.board === 'holiday' ? '节假日大空间高配榜' : '日常保值硬通货榜'
  const hotKeywords =
    opts.board === 'holiday'
      ? ['探界者', '哈弗H6', '长安CS75', '瑞虎8', '传祺GS4', '迈锐宝XL', '君威', '传祺M6']
      : ['昂克赛拉', '迈锐宝XL', '途铠', '伊兰特', '雷凌', '君威', '捷达VS5', '秦PLUS']
  const budgetOptions: [string, string][] = [
    ['', '不限预算(≤6万)'],
    ['4', '≤ 4万'],
    ['4.5', '≤ 4.5万'],
    ['5', '≤ 5万'],
    ['5.5', '≤ 5.5万'],
  ]
  const sortOptions: [SortKey, string][] = [
    ['recommend', 'V4 顾问综合排名'],
    ['powertrain', '三大件/保值最稳'],
    ['config', '配置最丰富'],
    ['discount', '折旧最狠(折数低)'],
    ['price', '全款现金价最低'],
    ['mileage', '实表里程最低'],
  ]

  return `
    <div class="filter-sheet-body">
      <div class="fs-group">
        <label class="fs-label" for="sheet-q">搜索武汉本店现车（车型 / 品牌 / SKU）</label>
        <input id="sheet-q" class="fs-input" type="search" placeholder="输入关键词，如 探界者、长安CS75、昂克赛拉…" value="${esc(opts.q)}" />
        <div class="fs-chips">
          ${hotKeywords
            .map(
              (kw) =>
                `<button type="button" class="fs-chip ${opts.q.trim() === kw ? 'active' : ''}" data-sheet-kw="${esc(kw)}">${esc(kw)}</button>`,
            )
            .join('')}
        </div>
      </div>

      <div class="fs-group">
        <label class="fs-label" for="sheet-pmax">武汉店全款现金价上限（免异地物流费，万）</label>
        <div class="fs-chips">
          ${budgetOptions
            .map(
              ([val, lbl]) =>
                `<button type="button" class="fs-chip ${opts.priceMax === val ? 'active' : ''}" data-sheet-pmax="${esc(val)}">${esc(lbl)}</button>`,
            )
            .join('')}
        </div>
        <input id="sheet-pmax" class="fs-input fs-input-num" type="number" inputmode="decimal" min="0" max="6" step="0.1" placeholder="自定义上限，例如 5.0" value="${esc(opts.priceMax)}" />
      </div>

      <div class="fs-group">
        <div class="fs-label">排序方式</div>
        <div class="fs-sort-grid">
          ${sortOptions
            .map(
              ([val, lbl]) =>
                `<button type="button" class="fs-sort-btn ${opts.sort === val ? 'active' : ''}" data-sheet-sort="${val}">${esc(lbl)}</button>`,
            )
            .join('')}
        </div>
      </div>

      <div class="fs-footer">
        <button type="button" class="btn-secondary" id="btn-sheet-reset">重置条件</button>
        <button type="button" class="btn-primary" id="btn-sheet-apply">查看 ${opts.shownCount} / ${opts.totalCount} 台（${boardLbl}）</button>
      </div>
    </div>`
}

export function renderDetailDrawerBody(item: Listing, board: BoardKey = 'holiday'): string {
  const p = item.v3_profile
  const sp = item.specs || item.detailed_config || {}
  const feat = (sp.features || {}) as Record<string, unknown>
  const or = item.owner_reviews
  const total = item.total_score ?? item.sort_scores?.total_score
  const cons = or?.cons || or?.drawbacks || []
  const pros = or?.pros || []
  const sources = or?.sources || []

  const boolMark = (v: unknown) => (v === true ? '● 标配' : v === false ? '— 无' : '未明示')
  const boolCls = (v: unknown) => (v === true ? 'yes' : 'no')

  const featMatrix: [string, string, string][] = [
    [
      '主被动气囊',
      (sp.airbags ?? feat.airbags) != null ? `${sp.airbags ?? feat.airbags} 气囊` : '未明示',
      Number(sp.airbags ?? feat.airbags ?? 0) >= 6 ? 'yes' : 'no',
    ],
    ['AEB 主动刹车', boolMark(feat.aeb), boolCls(feat.aeb)],
    ['自适应巡航', feat.cruise ? String(feat.cruise) : boolMark(feat.acc), feat.acc ? 'yes' : 'no'],
    ['车道保持/居中', boolMark(Boolean(feat.lka || feat.lane_centering)), boolCls(Boolean(feat.lka || feat.lane_centering))],
    ['并线/开门预警', boolMark(Boolean(feat.bsd || feat.dow)), boolCls(Boolean(feat.bsd || feat.dow))],
    ['360 全景影像', boolMark(feat.camera_360), boolCls(feat.camera_360)],
    ['前排座椅加热', boolMark(feat.seat_heating), boolCls(feat.seat_heating)],
    ['前排座椅通风', boolMark(feat.seat_ventilation), boolCls(feat.seat_ventilation)],
    [
      '电动座椅调节',
      feat.power_driver_seat ? (feat.power_passenger_seat ? '主/副驾双电调' : '主驾电调') : '手动调节',
      feat.power_driver_seat ? 'yes' : 'no',
    ],
    ['CarPlay/互联', feat.carplay ? '● CarPlay' : boolMark(feat.phone_link), feat.carplay || feat.phone_link ? 'yes' : 'no'],
    ['全景天窗', boolMark(feat.panoramic_sunroof), boolCls(feat.panoramic_sunroof)],
    ['电动尾门', boolMark(feat.power_tailgate), boolCls(feat.power_tailgate)],
  ]

  const yearStr = item.plate_year ? `${item.plate_year}年上牌` : item.year || ''
  const mileStr = item.mileage_wan != null ? `${item.mileage_wan.toFixed(2)}万公里` : ''
  const effWan = cashPrice(item)
  const plateYuan = Math.round(item.plate_service_fee_yuan ?? 500)

  const isHolidayBoard = board === 'holiday'
  const primaryBoardLabel = isHolidayBoard ? '假日大空间榜' : '日常保值榜'
  const secondaryRankBadge = isHolidayBoard
    ? item.value_rank
      ? `<span class="cross-rank-pill">保值榜 #${String(item.value_rank).padStart(2, '0')}</span>`
      : ''
    : item.holiday_rank
      ? `<span class="cross-rank-pill">假日榜 #${String(item.holiday_rank).padStart(2, '0')}</span>`
      : ''

  return `
    <div class="drawer-hero">
      <div class="drawer-cover">${coverImgHtml(item)}</div>
      <div class="drawer-head-info">
        <div class="drawer-badges">
          <span class="rank-pill">${primaryBoardLabel} #${String(item.rank ?? '—').padStart(2, '0')}</span>
          ${secondaryRankBadge}
          <span class="origin-badge local">武汉本店现车</span>
          ${p?.archetype_badge ? `<span class="arch-pill">${esc(p.archetype_badge)}</span>` : ''}
          ${p?.gearbox_label ? `<span class="gb-pill ${gearboxClass(p.gearbox_tier)}">${esc(p.gearbox_label)}</span>` : ''}
        </div>
        <h2>${esc(item.title)}</h2>
        <div class="drawer-sub">${esc([item.manufacturer, yearStr, mileStr, '武汉本店直营'].filter(Boolean).join(' · '))} · SKU ${esc(item.sku)}</div>
        <div class="drawer-price-strip">
          <div class="dp-main">
            <span class="dp-label">武汉店全款现金价（免物流直提）</span>
            <span class="dp-num">${effWan.toFixed(2)}<small>万</small></span>
          </div>
          ${p?.msrp_wan ? `
            <div class="dp-meta">
              <div>原指导价 <del>${p.msrp_wan.toFixed(2)}万</del></div>
              <div><b>${p.discount_fold}折</b> · 比新车省 <b>${p.saved_wan?.toFixed(2)}万</b></div>
            </div>` : ''}
          <div class="dp-score">
            <span>顾问综合分</span>
            <strong>${total != null ? total.toFixed(1) : '—'}</strong>
          </div>
        </div>
      </div>
    </div>

    <div class="landed-cost-box">
      <div class="lc-item"><span>车源门店</span><strong>懂车帝汽车商城·武汉店</strong></div>
      <div class="lc-item"><span>全款现金价</span><strong>${effWan.toFixed(2)} 万</strong></div>
      <div class="lc-item"><span>物流与看车</span><strong>0 元（本店现车上架实看）</strong></div>
      <div class="lc-item"><span>本地上牌服务费</span><strong>${plateYuan} 元（武汉标准）</strong></div>
    </div>

    ${p?.recommend_reason ? `<div class="drawer-callout"><strong>顾问推荐理由：</strong>${esc(p.recommend_reason)}</div>` : ''}

    <section class="drawer-sec">
      <h3>五维专业评分拆解</h3>
      ${scoreBarsHtml(item)}
    </section>

    <section class="drawer-sec">
      <h3>三大件、底盘与年养车成本</h3>
      <div class="spec-kv-grid">
        <div><span>发动机</span><strong>${esc(p?.engine_summary || sp.engine || '—')} ${sp.engine_model ? `(${esc(sp.engine_model)})` : ''}</strong></div>
        <div><span>供油/进气</span><strong>${esc([p?.intake, p?.fuel_injection].filter(Boolean).join(' · ') || '—')}</strong></div>
        <div><span>变速箱</span><strong>${esc(sp.transmission_type || p?.gearbox_label || sp.transmission || '—')}</strong></div>
        <div><span>后悬架/驱动</span><strong>${esc([p?.rear_suspension, p?.drive_type].filter(Boolean).join(' · ') || '—')}</strong></div>
        <div><span>轴距/车身</span><strong>${esc([sp.wheelbase_mm ? `${sp.wheelbase_mm}mm` : '', sp.body_type || ''].filter(Boolean).join(' · ') || '—')}</strong></div>
        <div><span>油号/年保养</span><strong>${esc([p?.fuel_grade, p?.maintenance_estimate].filter(Boolean).join(' · ') || '—')}</strong></div>
      </div>
      ${p?.reliability_notes?.length ? `<ul class="note-list">${p.reliability_notes.map((n) => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}
    </section>

    <section class="drawer-sec">
      <h3>核心配置核验（来自汽车之家实测树）</h3>
      <div class="feat-matrix">
        ${featMatrix.map(([k, v, cls]) => `<div class="fm-cell ${cls}"><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join('')}
      </div>
    </section>

    ${p?.inspection_checklist?.length ? `
    <section class="drawer-sec inspect-box">
      <h3>武汉店现场看车 &amp; 提车必检清单</h3>
      <ul>${p.inspection_checklist.map((c) => `<li>${esc(c)}</li>`).join('')}</ul>
    </section>` : ''}

    ${or && (or.summary || pros.length || cons.length) ? `
    <section class="drawer-sec">
      <h3>真实车主口碑与通病排查</h3>
      ${or.summary ? `<p class="review-text">${esc(or.summary)}</p>` : ''}
      ${pros.length ? `<div class="review-pros"><strong>车主好评：</strong>${esc(pros.join('；'))}</div>` : ''}
      ${cons.length ? `<div class="review-cons"><strong>高频槽点 / 通病警示：</strong><ul>${cons.map((c) => `<li>${esc(c)}</li>`).join('')}</ul></div>` : ''}
      ${sources.length ? `<div class="review-links">参考来源：${sources.slice(0, 3).map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a>`).join(' · ')}</div>` : ''}
    </section>` : ''}

    <div class="drawer-footer-actions">
      <a class="btn-secondary" href="?sku=${encodeURIComponent(item.sku)}">查看完整汽车之家参配</a>
      <a class="btn-primary" href="${esc(item.detail_url)}" target="_blank" rel="noopener noreferrer">打开懂车帝原车页 ↗</a>
    </div>
  `
}

export function renderCompareDrawerBody(items: Listing[]): string {
  if (!items.length) return '<div class="empty-state">请先在榜单卡片左下角勾选 2～3 台车进行对比。</div>'
  const cols = items.length
  const rows: { label: string; render: (x: Listing) => string }[] = [
    {
      label: '双榜排名 / 定位',
      render: (x) => {
        const rankBits: string[] = []
        if (x.holiday_rank) rankBits.push(`假日榜#${x.holiday_rank}`)
        if (x.value_rank) rankBits.push(`保值榜#${x.value_rank}`)
        const rankLbl = rankBits.length ? rankBits.join(' / ') : `#${x.rank ?? '—'}`
        return `<b>${esc(rankLbl)}</b> · ${esc(x.v3_profile?.archetype_badge || '严选')}`
      },
    },
    {
      label: '全款现金价',
      render: (x) =>
        `<strong class="cmp-price">${cashPrice(x).toFixed(2)}万</strong>${x.v3_profile?.discount_fold ? ` <small>(${x.v3_profile.discount_fold}折 / 原${x.v3_profile.msrp_wan}万)</small>` : ''}`,
    },
    {
      label: '上牌 / 里程',
      render: (x) => `${x.plate_year || x.model_year || '—'}年 · ${x.mileage_wan != null ? `${x.mileage_wan.toFixed(2)}万km` : '—'}`,
    },
    {
      label: '当前榜单得分',
      render: (x) => `<strong class="cmp-score">${(x.total_score ?? 0).toFixed(1)}</strong>`,
    },
    {
      label: '分项得分',
      render: (x) => {
        const s = x.sort_scores
        return `三大件 ${s?.powertrain_score?.toFixed(0) ?? '—'} / 空间 ${s?.space_score?.toFixed(0) ?? '—'} / 配置 ${s?.config_score?.toFixed(0) ?? '—'} / 车况 ${s?.condition_score?.toFixed(0) ?? '—'}`
      },
    },
    {
      label: '三大件总成',
      render: (x) => esc(x.v3_profile?.powertrain_summary || '—'),
    },
    {
      label: '预估年保养',
      render: (x) => esc(x.v3_profile?.maintenance_estimate || '—'),
    },
    {
      label: '核心高配',
      render: (x) => (x.v3_profile?.feature_highlights?.length ? esc(x.v3_profile.feature_highlights.join(' · ')) : '—'),
    },
    {
      label: '尺寸 / 级别',
      render: (x) => {
        const sp = x.specs || {}
        return `${sp.length_mm ? `${sp.length_mm}mm` : '—'} / 轴距${sp.wheelbase_mm ? `${sp.wheelbase_mm}mm` : '—'} · ${esc(sp.body_type || '—')}`
      },
    },
    {
      label: '现场验车重点',
      render: (x) => esc(x.v3_profile?.inspection_checklist?.[0] || '—'),
    },
  ]

  return `
    <div class="cmp-table-wrap">
      <table class="cmp-table" style="--cmp-cols:${cols}">
        <thead>
          <tr>
            <th class="sticky-col">对比维度</th>
            ${items
              .map(
                (x) => `
              <th>
                <div class="cmp-head">
                  <div class="cmp-thumb">${coverImgHtml(x)}</div>
                  <div class="cmp-title">${esc(x.title)}</div>
                  <button type="button" class="cmp-remove" data-cmp-remove="${esc(x.sku)}">移出</button>
                </div>
              </th>`,
              )
              .join('')}
          </tr>
        </thead>
        <tbody>
          ${rows
            .map(
              (r) => `
            <tr>
              <th class="sticky-col">${esc(r.label)}</th>
              ${items.map((x) => `<td>${r.render(x)}</td>`).join('')}
            </tr>`,
            )
            .join('')}
        </tbody>
      </table>
    </div>
  `
}

export function renderMethodologyModalBody(): string {
  return `
    <div class="method-body">
      <div class="method-lead">
        V4.0 彻底移除一切外地异地调拨车源，<strong>100% 锁定懂车帝汽车商城·武汉店（shop_id=118608）本地现车</strong>，并针对两类截然不同的真实买家需求提供两份独立专业榜单。
      </div>
      <div class="method-grid">
        <div class="method-card veto">
          <h4>视角一：节假日长停 · 大空间高配省心榜</h4>
          <ul>
            <li><strong>适用人群</strong>：平时停地库两三周不开，只在节假日/周末全家自驾或返乡跑高速；追求大空间、高配置与外地随处好修。</li>
            <li><strong>专属排雷</strong>：一票否决纯电与全部插混（防长停亏电与绿牌保费倒贴）、三缸、干式双离合、手动挡、高零整比老豪车及微型/小型车。</li>
            <li><strong>权重（28%空间 + 28%耐静置好修 + 24%智驾舒适高配 + 12%车况 + 8%全款折旧）</strong>：对市区油耗脱敏，重奖 6AT/9AT、多点电喷、国民保有量神车及 L2 巡航/360全景/电尾门，严罚停产冷门与高暗电流车型。</li>
          </ul>
        </div>
        <div class="method-card weights">
          <h4>视角二：日常通勤 · 保值省心硬通货榜</h4>
          <ul>
            <li><strong>适用人群</strong>：每日上下班高频代步或家庭首台全能车；看重三大件零故障、低油耗与三年后再出手的高残值流通性。</li>
            <li><strong>专属排雷</strong>：否决纯电、老架构/疑似营运插混、三缸、干式双离合与老豪车；<strong>对准新低里程 E-CVT 电混（如秦PLUS DM-i）开放参评</strong>。</li>
            <li><strong>权重（35%三大件与二手保值率 + 22%低里程车况 + 18%全款与油耗经济性 + 15%实用安全配置 + 10%均衡空间）</strong>：取消反轿车偏见，让马自达/丰田/大众AT/通用B级车与省心SUV同台公平竞技。</li>
          </ul>
        </div>
      </div>
      <div class="method-tips">
        <h4>武汉本店现场验车与节假日长停必做事项</h4>
        <ol>
          <li><strong>现场上架验底盘 + 实测 12V 电瓶</strong>：所有上榜车源均在武汉本店，务必举升看底盘防尘套/水泵油底壳，并用蓄电池仪测 12V 电瓶 SOH（低于 65% 直接谈免费换新）。</li>
          <li><strong>排查私接常电与待机耗电</strong>：拆掉前车主私接的 24 小时停车监控常电线；带车联网国产 SUV 长停超 20 天建议备百元锂电搭电宝。</li>
        </ol>
      </div>
    </div>
  `
}
