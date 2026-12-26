import type { Listing, SortKey } from './types'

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
  const dims: { label: string; val: number | null | undefined; cls: string }[] = [
    { label: '耐静置/好修', val: ss?.powertrain_score, cls: 'dim-pt' },
    { label: '大空间装载', val: ss?.space_score, cls: 'dim-sp' },
    { label: '智驾舒适高配', val: ss?.config_score, cls: 'dim-cfg' },
    { label: '实车检测', val: ss?.condition_score, cls: 'dim-cond' },
    { label: '购置与能耗', val: ss?.value_price_score ?? ss?.price_score, cls: 'dim-val' },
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
  q: string
  priceMax: string
  sort: SortKey
  shownCount: number
  totalCount: number
}): string {
  const boardLbl = '节假日家庭用车榜'
  const hotKeywords = ['哈弗H6', '长安', '锐程CC', '标致408', '迈锐宝XL']
  const budgetOptions: [string, string][] = [
    ['', '不限预算(≤6万)'],
    ['4', '≤ 4万'],
    ['4.5', '≤ 4.5万'],
    ['5', '≤ 5万'],
    ['5.5', '≤ 5.5万'],
  ]
  const sortOptions: [SortKey, string][] = [
    ['recommend', 'V5 顾问综合排名'],
    ['powertrain', '维护便利优先'],
    ['config', '配置最丰富'],
    ['discount', '折旧最狠(折数低)'],
    ['price', '含费全款最低'],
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
        <label class="fs-label" for="sheet-pmax">武汉店含费全款上限（免异地物流费，万）</label>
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

export function renderDetailDrawerBody(item: Listing): string {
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

  const primaryBoardLabel = '家庭用车榜'
  return `
    <div class="drawer-hero">
      <div class="drawer-cover">${coverImgHtml(item)}</div>
      <div class="drawer-head-info">
        <div class="drawer-badges">
          <span class="rank-pill">${primaryBoardLabel} #${String(item.rank ?? '—').padStart(2, '0')}</span>
          <span class="origin-badge local">武汉本店现车</span>
          ${p?.archetype_badge ? `<span class="arch-pill">${esc(p.archetype_badge)}</span>` : ''}
          ${p?.gearbox_label ? `<span class="gb-pill ${gearboxClass(p.gearbox_tier)}">${esc(p.gearbox_label)}</span>` : ''}
        </div>
        <h2>${esc(item.title)}</h2>
        <div class="drawer-sub">${esc([item.manufacturer, yearStr, mileStr, '武汉本店直营'].filter(Boolean).join(' · '))} · SKU ${esc(item.sku)}</div>
        <div class="drawer-price-strip">
          <div class="dp-main">
            <span class="dp-label">武汉店含费全款（免物流直提）</span>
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
      <div class="lc-item"><span>含费全款</span><strong>${effWan.toFixed(2)} 万</strong></div>
      <div class="lc-item"><span>车辆标价</span><strong>${item.cash_price_wan?.toFixed(2) ?? '—'} 万</strong></div>
      <div class="lc-item"><span>过户服务费</span><strong>${plateYuan} 元（已计入）</strong></div>
    </div>

    ${p?.recommend_reason ? `<div class="drawer-callout"><strong>顾问推荐理由：</strong>${esc(p.recommend_reason)}</div>` : ''}

    <section class="drawer-sec">
      <h3>五维专业评分拆解</h3>
      ${scoreBarsHtml(item)}
      <p>加权分 · ${Object.entries(item.sort_scores?.contributions || {}).map(([k,v]) =>
        `${({condition:'车况', space:'空间', powertrain:'维护', config:'配置', value_price:'成本'} as Record<string,string>)[k]} ${v.toFixed(1)}`).join(' / ')}</p>
    </section>
    <section class="drawer-sec">
      <h3>平台检测与待核事项</h3>
      <p>骨架 ${item.evidence?.scores?.skeleton ?? '待核'} · 动力 ${item.evidence?.scores?.power ?? '待核'} · 底盘 ${item.evidence?.scores?.chassis ?? '待核'}</p>
      <p>出险 ${item.evidence?.claims ?? '未知'} · 过户 ${item.evidence?.transfer_count ?? '未知'} · 维保记录 ${item.evidence?.records ?? '未知'}</p>
      <p>${esc(item.score_warnings?.join('、') || '请独立复检')}</p>
      <details><summary>检测图片原注 · ${esc(String(item.evidence?.report_id || '编号待核'))}</summary>
        <p>${esc(item.evidence?.defects?.join('、') || '无图注，需核原报告')}</p></details>
    </section>

    <section class="drawer-sec">
      <h3>三大件、底盘与维护</h3>
      <div class="spec-kv-grid">
        <div><span>发动机</span><strong>${esc(p?.engine_summary || sp.engine || '—')} ${sp.engine_model ? `(${esc(sp.engine_model)})` : ''}</strong></div>
        <div><span>供油/进气</span><strong>${esc([p?.intake, p?.fuel_injection].filter(Boolean).join(' · ') || '—')}</strong></div>
        <div><span>变速箱</span><strong>${esc(sp.transmission_type || p?.gearbox_label || sp.transmission || '—')}</strong></div>
        <div><span>后悬架/驱动</span><strong>${esc([p?.rear_suspension, p?.drive_type].filter(Boolean).join(' · ') || '—')}</strong></div>
        <div><span>轴距/车身</span><strong>${esc([sp.wheelbase_mm ? `${sp.wheelbase_mm}mm` : '', sp.body_type || ''].filter(Boolean).join(' · ') || '—')}</strong></div>
        <div><span>油号/保养</span><strong>${esc([p?.fuel_grade, p?.maintenance_estimate].filter(Boolean).join(' · ') || '—')}</strong></div>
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
      <a class="btn-secondary" href="?sku=${encodeURIComponent(item.sku)}&amp;spec=${encodeURIComponent(item.specs?.live_spec_id ?? '')}">查看完整汽车之家参配</a>
      <a class="btn-primary" href="${esc(item.detail_url)}" target="_blank" rel="noopener noreferrer">打开懂车帝原车页 ↗</a>
    </div>
  `
}

export function renderCompareDrawerBody(items: Listing[]): string {
  if (!items.length) return '<div class="empty-state">请先在榜单卡片左下角勾选 2～3 台车进行对比。</div>'
  const cols = items.length
  const rows: { label: string; render: (x: Listing) => string }[] = [
    {
      label: '排名 / 定位',
      render: (x) => {
        const rankLbl = `#${x.rank ?? '—'}`
        return `<b>${esc(rankLbl)}</b> · ${esc(x.v3_profile?.archetype_badge || '严选')}`
      },
    },
    {
      label: '含费全款',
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
      label: '预估保养',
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
        V5 只比较武汉店自营、可订、非预售车辆。按全款方案含费不超过 6 万元筛选，保险另核。资料不完整、来源冲突、重大风险或需要复检的车不参加推荐。
      </div>
      <div class="method-grid">
        <div class="method-card weights"><h4>节假日家庭出游</h4>
          <p>实车车况 30% · 维护便利 22% · 乘坐装载 20% · 安全舒适 18% · 成本 10%</p>
          <p>车况综合骨架、机械、维保及出险记录、车龄里程与磨损。空间参考轴距、宽高、行李厢及后排放倒，建议现场试装。</p></div>
        <div class="method-card weights"><h4>如何核实</h4>
          <p>成本项中全款占 88%，能耗占 12%。选装不计标配。插混、纯电需核电池健康报告、底盘与质保。</p></div>
      </div>
      <p>排名仅供参考，表示约看顺序。检测分来自平台，图注反映检测时状态，未记录出险次数不代表零出险。成交前请独立复检，检查 12V 电瓶、轮胎、漏水和静态耗电。</p>
    </div>
  `
}
