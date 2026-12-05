import './style.css'
import { isConfigRoute, renderConfigPage } from './config-page'
import {
  coverImgHtml,
  esc,
  gearboxClass,
  miniMetersHtml,
  renderCompareDrawerBody,
  renderDetailDrawerBody,
  renderFilterSheetBody,
  renderMethodologyModalBody,
  scoreBarsHtml,
} from './drawer'
import {
  blankToday,
  fixtureBannerHtml,
  missingToday,
  normalizeToday,
  reconcileToday,
  renderTodayPanel,
  todayModeFromSearch,
  type TodayFilter,
  type TodayMode,
  type TodayUpdates,
} from './today'
import type { BoardKey, Listing, Meta, PresetKey, SortKey } from './types'

const app = document.querySelector<HTMLDivElement>('#app')!

let holidayListings: Listing[] = []
let valueListings: Listing[] = []
let meta: Meta | null = null
let todayData: TodayUpdates = missingToday('尚未加载')
let highlightSkus = new Set<string>()

const state = {
  board: 'holiday' as BoardKey,
  preset: 'all' as PresetKey,
  sort: 'recommend' as SortKey,
  q: '',
  priceMax: '',
  activeSku: null as string | null,
  drawerMode: null as null | 'detail' | 'today' | 'compare' | 'methodology' | 'filter',
  todayFilter: 'all' as TodayFilter,
  compareSkus: [] as string[],
}

function activeListings(): Listing[] {
  return state.board === 'holiday' ? holidayListings : valueListings
}

function findListingBySku(sku: string): Listing | undefined {
  return (
    activeListings().find((x) => x.sku === sku) ||
    holidayListings.find((x) => x.sku === sku) ||
    valueListings.find((x) => x.sku === sku)
  )
}

function boardFromSearch(search: string): BoardKey {
  const value = new URLSearchParams(search).get('board')
  return value === 'value' ? 'value' : 'holiday'
}

function setBoard(next: BoardKey) {
  if (state.board === next) return
  state.board = next
  const url = new URL(location.href)
  url.searchParams.set('board', next)
  history.replaceState(null, '', `${url.pathname}${url.search}${url.hash}`)
  renderApp()
}

function cashPrice(item: Listing): number {
  return Number(item.effective_price_wan ?? item.cash_price_wan ?? item.price)
}

function fmtTime(iso?: string): string {
  if (!iso) return '—'
  try {
    const d = new Date(iso)
    if (Number.isNaN(d.getTime())) return iso
    return d.toLocaleString('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      timeZone: 'Asia/Shanghai',
    })
  } catch {
    return iso
  }
}

function isSuv(item: Listing): boolean {
  if (typeof item.sort_scores?.is_suv === 'boolean') return item.sort_scores.is_suv
  return String(item.specs?.body_type || item.detailed_config?.body_type || '').toLowerCase().includes('suv')
}

function hasL2(item: Listing): boolean {
  const f = (item.specs?.features || {}) as Record<string, unknown>
  return Boolean(f.acc && f.aeb && (f.lka || f.lane_centering))
}

function matchesPreset(item: Listing, preset: PresetKey): boolean {
  const p = item.v3_profile
  const bt = String(item.specs?.body_type || '')
  switch (preset) {
    case 'at':
      return p?.gearbox_tier === 'AT' || p?.gearbox_tier === 'E_CVT'
    case 'under5':
      return cashPrice(item) <= 5.0
    case 'lowmile':
      return (item.mileage_wan ?? 99) <= 4.0
    case 'suv':
      return isSuv(item)
    case 'sedan':
      return bt.includes('车') && !bt.toUpperCase().includes('SUV') && !bt.toUpperCase().includes('MPV')
    case 'l2':
      return hasL2(item)
    default:
      return true
  }
}

function filteredListings(): Listing[] {
  const source = activeListings()
  const q = state.q.trim().toLowerCase()
  const pMax = state.priceMax === '' ? null : Number(state.priceMax)
  let rows = source.filter((item) => {
    if (!matchesPreset(item, state.preset)) return false
    if (pMax != null && !Number.isNaN(pMax) && cashPrice(item) > pMax) return false
    if (q) {
      const hay = [
        item.sku,
        item.title,
        item.brand || '',
        item.manufacturer || '',
        item.v3_profile?.gearbox_label || '',
        item.v3_profile?.archetype_badge || '',
      ]
        .join(' ')
        .toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })

  rows = [...rows]
  switch (state.sort) {
    case 'price':
      rows.sort((a, b) => cashPrice(a) - cashPrice(b) || (a.rank ?? 99) - (b.rank ?? 99))
      break
    case 'discount':
      rows.sort(
        (a, b) =>
          (a.v3_profile?.discount_fold ?? 99) - (b.v3_profile?.discount_fold ?? 99) ||
          (a.rank ?? 99) - (b.rank ?? 99),
      )
      break
    case 'mileage':
      rows.sort((a, b) => (a.mileage_wan ?? 99) - (b.mileage_wan ?? 99) || (a.rank ?? 99) - (b.rank ?? 99))
      break
    case 'config':
      rows.sort(
        (a, b) =>
          (b.sort_scores?.config_score ?? 0) - (a.sort_scores?.config_score ?? 0) ||
          (a.rank ?? 99) - (b.rank ?? 99),
      )
      break
    case 'powertrain':
      rows.sort(
        (a, b) =>
          (b.sort_scores?.powertrain_score ?? 0) - (a.sort_scores?.powertrain_score ?? 0) ||
          (a.rank ?? 99) - (b.rank ?? 99),
      )
      break
    case 'recommend':
    default:
      rows.sort((a, b) => (a.rank ?? 999) - (b.rank ?? 999))
  }
  return rows
}

function isDefaultView(): boolean {
  return state.preset === 'all' && state.sort === 'recommend' && !state.q.trim() && !state.priceMax
}

function presetCounts(): Record<PresetKey, number> {
  const source = activeListings()
  return {
    all: source.length,
    at: source.filter((x) => matchesPreset(x, 'at')).length,
    under5: source.filter((x) => matchesPreset(x, 'under5')).length,
    lowmile: source.filter((x) => matchesPreset(x, 'lowmile')).length,
    suv: source.filter((x) => matchesPreset(x, 'suv')).length,
    sedan: source.filter((x) => matchesPreset(x, 'sedan')).length,
    l2: source.filter((x) => matchesPreset(x, 'l2')).length,
  }
}

function cardInnerHtml(item: Listing, hero = false): string {
  const p = item.v3_profile
  const rankNo = String(item.rank ?? '—').padStart(2, '0')
  const total = item.total_score ?? item.sort_scores?.total_score
  const compared = state.compareSkus.includes(item.sku)
  const isNewTop = highlightSkus.has(item.sku)
  const topClass = item.rank && item.rank <= 3 ? `top-card-${item.rank}` : ''
  const effWan = cashPrice(item)
  const yearMile = [
    item.plate_year ? `${item.plate_year}年` : '',
    item.mileage_wan != null ? `${item.mileage_wan.toFixed(2)}万km` : '',
    item.specs?.body_type || '',
  ]
    .filter(Boolean)
    .join(' · ')
  const mechLine = [p?.engine_summary, p?.rear_suspension_short, p?.drive_short, p?.fuel_grade]
    .filter(Boolean)
    .join(' · ')
  const feats = (p?.feature_highlights || []).slice(0, hero ? 7 : 6)

  const crossRankBadge =
    state.board === 'holiday'
      ? item.value_rank
        ? `<span class="cross-rank-chip">保值榜#${item.value_rank}</span>`
        : ''
      : item.holiday_rank
        ? `<span class="cross-rank-chip">假日榜#${item.holiday_rank}</span>`
        : ''

  return `
    <article class="car-card ${hero ? 'hero-card' : ''} ${topClass} ${compared ? 'is-compared' : ''}" data-sku="${esc(item.sku)}">
      <div class="card-media" data-open-detail="${esc(item.sku)}">
        ${coverImgHtml(item)}
        <div class="media-top">
          <span class="rank-chip ${item.rank && item.rank <= 3 ? `top-${item.rank}` : ''}">#${rankNo}</span>
          ${crossRankBadge}
          ${p?.archetype_badge ? `<span class="media-arch">${esc(p.archetype_badge)}</span>` : ''}
          ${isNewTop ? `<span class="today-new-chip">新进前10</span>` : ''}
          ${p?.discount_fold ? `<span class="fold-chip">${p.discount_fold}折</span>` : ''}
        </div>
        <div class="media-bottom">
          <button type="button" class="cmp-toggle ${compared ? 'active' : ''}" data-cmp-toggle="${esc(item.sku)}" aria-pressed="${compared ? 'true' : 'false'}">
            ${compared ? '✓ 已选对比' : '+ 对比'}
          </button>
          <span class="media-score">顾问分 <strong>${total != null ? total.toFixed(1) : '—'}</strong></span>
        </div>
      </div>
      <div class="card-body">
        <div class="card-head-meta">
          <div class="head-meta-left">
            <span class="origin-badge local">武汉本店</span>
            <span class="card-sub">${esc(yearMile)}</span>
          </div>
          <span class="head-score-desktop">顾问分 <strong>${total != null ? total.toFixed(1) : '—'}</strong></span>
        </div>
        <h3 class="card-title" data-open-detail="${esc(item.sku)}" title="${esc(item.title)}">${esc(item.title)}</h3>

        <div class="price-block">
          <span class="cash-price">${effWan.toFixed(2)}<small>万</small></span>
          <span class="price-tag-mini">全款现金价</span>
          ${p?.msrp_wan ? `<span class="msrp-info"><del>${p.msrp_wan.toFixed(2)}万</del>${p.saved_wan ? `<b class="saved-badge">省${p.saved_wan.toFixed(1)}万</b>` : ''}</span>` : ''}
        </div>
        <div class="cost-breakdown local">武汉本店现车直提 · 免物流费（可现场举升验底盘）</div>

        <div class="mech-bar">
          <span class="gb-badge ${gearboxClass(p?.gearbox_tier)}">${esc(p?.gearbox_label || '自动')}</span>
          <span class="mech-text">${esc(mechLine)}</span>
        </div>

        ${feats.length ? `<div class="feat-pills">${feats.map((f) => `<span>${esc(f)}</span>`).join('')}</div>` : ''}

        ${hero ? `<div class="hero-only-bars">${scoreBarsHtml(item)}</div>` : ''}
        <div class="card-meters">${miniMetersHtml(item)}</div>

        <p class="advisor-line" title="${esc(p?.recommend_reason || item.evaluation || '')}">${esc(p?.recommend_reason || item.evaluation || '')}</p>

        <div class="card-actions">
          <button type="button" class="btn-report" data-open-detail="${esc(item.sku)}">顾问报告 &amp; 验车</button>
          <a class="btn-ghost" href="?sku=${encodeURIComponent(item.sku)}">参配</a>
          <a class="btn-ghost" href="${esc(item.detail_url)}" target="_blank" rel="noopener noreferrer">原车 ↗</a>
        </div>
      </div>
    </article>`
}

function mastheadHtml(): string {
  const isHoliday = state.board === 'holiday'
  const bMeta = isHoliday ? meta?.boards?.holiday : meta?.boards?.value

  const activeOnSale = bMeta?.on_sale_count ?? meta?.on_sale_count ?? '—'
  const activeVetoed = bMeta?.vetoed_count ?? meta?.vetoed_count ?? '—'
  const activeReserved = bMeta?.reserved_count ?? meta?.reserved_count ?? 0
  const activeEligible = bMeta?.eligible_count ?? meta?.library_scored_count
  const currentList = activeListings()
  const rankedCnt = currentList.length
  const floor = bMeta?.display_score_floor
  const todayBadge = todayData.has_snapshot
    ? todayData.counts.added + todayData.counts.updated_price + todayData.counts.removed_sold
    : 0

  const eyebrow = 'DONGCHEDI WUHAN STORE (118608) · DUAL ADVISOR BOARDS'
  const heading = isHoliday
    ? `视角一 · 节假日长停大空间高配榜 Top ${rankedCnt || 30}`
    : `视角二 · 日常通勤保值硬通货榜 Top ${rankedCnt || 30}`
  const lead = isHoliday
    ? '仅收录懂车帝武汉本店现车。针对“只在节假日开 + 大空间 + 高配置 + 维修省心”定制：禁纯电插混与冷门豪车，重奖 6AT/多点电喷耐静置总成与 L2/360/电尾门长途高配。'
    : '仅收录懂车帝武汉本店现车。针对“日常高频通勤 + 零故障省油 + 三年后高残值”定制：轿/SUV同台竞技，优选创驰蓝天/TNGA/爱信6AT/通用9AT及准新DM-i流通硬通货。'

  return `
    <header class="masthead">
      <div class="masthead-top">
        <div class="brand-lockup">
          <div class="eyebrow">${eyebrow}</div>
          <h1>${heading}</h1>
          <p class="lead">${lead}</p>
        </div>
        <div class="masthead-actions">
          <button type="button" class="action-pill" id="btn-open-methodology">双榜逻辑</button>
          <button type="button" class="action-pill accent" id="btn-open-today">
            今日变动${todayBadge > 0 ? `<span class="action-count">${todayBadge}</span>` : ''}
          </button>
        </div>
      </div>

      <nav class="board-switcher" role="tablist" aria-label="切换选车视角榜单">
        <button
          type="button"
          role="tab"
          aria-selected="${isHoliday ? 'true' : 'false'}"
          class="board-tab ${isHoliday ? 'active' : ''}"
          data-board="holiday"
        >
          <span class="bt-main">
            <strong>节假日大空间高配榜</strong>
            <span class="bt-count">Top ${holidayListings.length}</span>
          </span>
          <span class="bt-sub">大空间 · 高配智驾 · 耐长停好修</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected="${!isHoliday ? 'true' : 'false'}"
          class="board-tab ${!isHoliday ? 'active' : ''}"
          data-board="value"
        >
          <span class="bt-main">
            <strong>日常保值硬通货榜</strong>
            <span class="bt-count">Top ${valueListings.length}</span>
          </span>
          <span class="bt-sub">三大件稳 · 低耗省心 · 高残值流通</span>
        </button>
      </nav>

      <div class="funnel-strip" aria-label="武汉本店清洗漏斗">
        <span class="funnel-chip">武汉本店在售 <b>${activeOnSale}</b></span>
        <span class="funnel-sep">→</span>
        <span class="funnel-chip veto">专项否决 <b>-${activeVetoed}</b></span>
        ${activeReserved > 0 ? `<span class="funnel-sep">→</span><span class="funnel-chip muted">锁单藏 <b>${activeReserved}</b></span>` : ''}
        ${activeEligible != null ? `<span class="funnel-sep">→</span><span class="funnel-chip">合格参评 <b>${activeEligible}</b></span>` : ''}
        <span class="funnel-sep">→</span>
        <span class="funnel-chip final">${isHoliday ? '假日榜' : '保值榜'} <b>Top ${rankedCnt}</b>${floor != null ? `（≥${Number(floor).toFixed(1)}分）` : ''}</span>
        <span class="funnel-time">更新 ${esc(fmtTime(meta?.ranked_at))}</span>
      </div>
    </header>`
}

function stickyBarHtml(shown: Listing[]): string {
  const source = activeListings()
  const counts = presetCounts()
  const presets: [PresetKey, string][] = [
    ['all', `全部 ${counts.all}`],
    ['suv', `SUV ${counts.suv}`],
    ['sedan', `轿车 ${counts.sedan}`],
    ['at', `AT/电混 ${counts.at}`],
    ['l2', `L2智驾 ${counts.l2}`],
    ['lowmile', `4万km内 ${counts.lowmile}`],
    ['under5', `5万内 ${counts.under5}`],
  ]
  const avgPrice = shown.length ? (shown.reduce((a, b) => a + cashPrice(b), 0) / shown.length).toFixed(2) : '—'
  const activeFilterCount = (state.q.trim() ? 1 : 0) + (state.priceMax ? 1 : 0)

  return `
    <section class="sticky-bar" aria-label="筛选与排序">
      <div class="preset-row">
        ${presets
          .map(
            ([k, label]) =>
              `<button type="button" class="preset-chip ${state.preset === k ? 'active' : ''}" data-preset="${k}">${esc(label)}</button>`,
          )
          .join('')}
      </div>
      <div class="bar-ctrl-row">
        <div class="bar-stats">
          <strong>${shown.length}</strong><span class="bar-total">/${source.length}台</span>
          <span class="bar-avg">全款均价 <b>${avgPrice}万</b></span>
          ${state.q.trim() ? `<button type="button" class="active-chip" id="btn-clear-q">${esc(state.q.trim())} ×</button>` : ''}
          ${state.priceMax ? `<button type="button" class="active-chip" id="btn-clear-pmax">≤${esc(state.priceMax)}万 ×</button>` : ''}
        </div>

        <div class="desktop-only-inputs">
          <input id="ctrl-q" type="search" placeholder="搜武汉本店车型 / 品牌" value="${esc(state.q)}" />
          <input id="ctrl-pmax" type="number" min="0" max="6" step="0.1" placeholder="全款上限(万)" value="${esc(state.priceMax)}" />
        </div>

        <div class="bar-actions">
          <select id="ctrl-sort" aria-label="排序方式">
            <option value="recommend" ${state.sort === 'recommend' ? 'selected' : ''}>顾问综合排名</option>
            <option value="powertrain" ${state.sort === 'powertrain' ? 'selected' : ''}>三大件最稳</option>
            <option value="config" ${state.sort === 'config' ? 'selected' : ''}>高配优先</option>
            <option value="discount" ${state.sort === 'discount' ? 'selected' : ''}>折数最低</option>
            <option value="price" ${state.sort === 'price' ? 'selected' : ''}>现金价最低</option>
            <option value="mileage" ${state.sort === 'mileage' ? 'selected' : ''}>里程最低</option>
          </select>
          <button type="button" class="filter-sheet-btn ${activeFilterCount > 0 ? 'has-active' : ''}" id="btn-open-filter">
            筛选${activeFilterCount > 0 ? `<span class="fs-badge">${activeFilterCount}</span>` : ''}
          </button>
        </div>
      </div>
    </section>`
}

function compareBarHtml(): string {
  if (!state.compareSkus.length) return ''
  const selected = state.compareSkus
    .map((sku) => findListingBySku(sku))
    .filter((x): x is Listing => Boolean(x))
  return `
    <div class="compare-dock">
      <div class="cmp-dock-list">
        <span class="cmp-dock-label">对比 (${selected.length}/3)</span>
        ${selected.map((x) => `<span class="cmp-chip">#${x.rank} ${esc(x.series || x.title.slice(0, 8))} <button type="button" data-cmp-remove="${esc(x.sku)}">×</button></span>`).join('')}
      </div>
      <div class="cmp-dock-actions">
        <button type="button" class="btn-clear-cmp" id="btn-clear-cmp">清空</button>
        <button type="button" class="btn-open-cmp" id="btn-open-cmp" ${selected.length < 2 ? 'disabled' : ''}>
          ${selected.length < 2 ? '再选1台' : `对比 ${selected.length} 台`}
        </button>
      </div>
    </div>`
}

function drawerHostHtml(shownCount: number): string {
  if (!state.drawerMode) return ''
  let title = ''
  let body = ''
  let extraCls = ''
  const source = activeListings()

  if (state.drawerMode === 'detail' && state.activeSku) {
    const item = findListingBySku(state.activeSku)
    if (item) {
      const boardLbl = state.board === 'holiday' ? '节假日大空间榜' : '日常保值硬通货榜'
      title = `顾问深度报告 · ${boardLbl} #${String(item.rank ?? '—').padStart(2, '0')}`
      body = renderDetailDrawerBody(item, state.board)
      extraCls = 'wide'
    }
  } else if (state.drawerMode === 'compare') {
    const selected = state.compareSkus
      .map((sku) => findListingBySku(sku))
      .filter((x): x is Listing => Boolean(x))
    title = `武汉店严选现车横向对比（${selected.length} 台）`
    body = renderCompareDrawerBody(selected)
    extraCls = 'extra-wide'
  } else if (state.drawerMode === 'filter') {
    title = state.board === 'holiday' ? '节假日大空间榜筛选与排序' : '日常保值硬通货榜筛选与排序'
    body = renderFilterSheetBody({
      board: state.board,
      q: state.q,
      priceMax: state.priceMax,
      sort: state.sort,
      shownCount,
      totalCount: source.length,
    })
    extraCls = 'compact-sheet'
  } else if (state.drawerMode === 'methodology') {
    title = 'V4 武汉本店双视角选车方法论'
    body = renderMethodologyModalBody()
    extraCls = 'wide'
  } else if (state.drawerMode === 'today') {
    const allBoardSkus = new Set([...holidayListings.map((x) => x.sku), ...valueListings.map((x) => x.sku)])
    title = '武汉店每日库存与价格对账日志'
    body = renderTodayPanel({
      data: todayData,
      filter: state.todayFilter,
      fixtureMode: todayModeFromSearch(location.search) === 'fixture',
      onBoard: allBoardSkus,
      highlightCardsHtml: '',
    })
    extraCls = 'wide'
  }

  if (!body) return ''
  return `
    <div class="drawer-backdrop" id="drawer-backdrop">
      <aside class="drawer-panel ${extraCls}" role="dialog" aria-modal="true" aria-label="${esc(title)}">
        <div class="sheet-handle" aria-hidden="true"><span></span></div>
        <div class="drawer-top">
          <strong>${esc(title)}</strong>
          <button type="button" class="drawer-close" id="btn-close-drawer" aria-label="关闭">✕</button>
        </div>
        <div class="drawer-scroll">${body}</div>
      </aside>
    </div>`
}

function renderCatalogSection(shown: Listing[]): string {
  const isHoliday = state.board === 'holiday'
  const boardName = isHoliday ? '节假日大空间高配榜' : '日常保值硬通货榜'
  const totalInBoard = activeListings().length
  if (!shown.length) {
    return `
      <div class="empty-state">
        <p>当前筛选条件下没有入围${boardName} Top ${totalInBoard || 30} 车源</p>
        <button type="button" class="btn-report" id="btn-empty-reset">恢复${boardName}全部 ${totalInBoard} 台</button>
      </div>`
  }
  const usePodium = isDefaultView() && shown.length >= 3
  if (!usePodium) {
    return `<section class="cards-grid">${shown.map((x) => cardInnerHtml(x, false)).join('')}</section>`
  }
  const top1 = shown[0]
  const top23 = shown.slice(1, 3)
  const rest = shown.slice(3)
  return `
    <section class="podium-section">
      <div class="sec-head">
        <h2>${isHoliday ? '假日大空间高配榜 · 顾问头号三甲' : '日常保值硬通货榜 · 顾问头号三甲'}</h2>
        <span>${isHoliday ? '武汉店现车 × 大空间高配 × 耐长期静置好修' : '武汉店现车 × 零故障三大件 × 二手高残值硬通货'}</span>
      </div>
      <div class="podium-lead">${cardInnerHtml(top1, true)}</div>
      <div class="podium-runners">${top23.map((x) => cardInnerHtml(x, false)).join('')}</div>
    </section>
    ${
      rest.length
        ? `
    <section class="catalog-section">
      <div class="sec-head">
        <h2>${boardName}严选阵容 · 第 4 – ${shown.length} 名</h2>
        <span>点击卡片查看针对性现场验车清单与真实口碑</span>
      </div>
      <div class="cards-grid">${rest.map((x) => cardInnerHtml(x, false)).join('')}</div>
    </section>`
        : ''
    }`
}

function renderApp() {
  const shown = filteredListings()
  document.body.classList.toggle('no-scroll', Boolean(state.drawerMode))
  app.innerHTML = `
    <div class="page-shell">
      ${mastheadHtml()}
      ${todayModeFromSearch(location.search) === 'fixture' ? fixtureBannerHtml() : ''}
      ${stickyBarHtml(shown)}
      <main id="catalog-main">${renderCatalogSection(shown)}</main>
      <footer class="site-footer">
        <span>懂车帝汽车商城·武汉店（118608）本地现车双视角严选 + 汽车之家实测参配</span>
        <span class="footer-links">
          <a href="/data/listings-ranked-holiday.json" target="_blank" rel="noopener noreferrer">假日大空间榜 JSON</a>
          <a href="/data/listings-ranked-value.json" target="_blank" rel="noopener noreferrer">日常保值榜 JSON</a>
          <a href="/data/meta.json" target="_blank" rel="noopener noreferrer">Meta</a>
          <a href="/data/today-updates.json" target="_blank" rel="noopener noreferrer">今日变动 JSON</a>
        </span>
      </footer>
    </div>
    ${compareBarHtml()}
    ${drawerHostHtml(shown.length)}
  `
  bindEvents()
}

function toggleCompare(sku: string) {
  const idx = state.compareSkus.indexOf(sku)
  if (idx >= 0) {
    state.compareSkus.splice(idx, 1)
  } else {
    if (state.compareSkus.length >= 3) state.compareSkus.shift()
    state.compareSkus.push(sku)
  }
  renderApp()
}

function bindEvents() {
  document.querySelectorAll<HTMLButtonElement>('[data-board]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const next = btn.dataset.board === 'value' ? 'value' : 'holiday'
      setBoard(next)
    })
  })

  document.querySelectorAll<HTMLButtonElement>('[data-preset]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.preset = (btn.dataset.preset as PresetKey) || 'all'
      renderApp()
    })
  })

  const qInput = document.getElementById('ctrl-q') as HTMLInputElement | null
  if (qInput) {
    qInput.addEventListener('input', () => {
      state.q = qInput.value
      const pos = qInput.selectionStart
      renderApp()
      const nextEl = document.getElementById('ctrl-q') as HTMLInputElement | null
      if (nextEl) {
        nextEl.focus()
        if (pos != null) nextEl.setSelectionRange(pos, pos)
      }
    })
  }

  const pMaxInput = document.getElementById('ctrl-pmax') as HTMLInputElement | null
  pMaxInput?.addEventListener('change', () => {
    state.priceMax = pMaxInput.value
    renderApp()
  })

  const sortSel = document.getElementById('ctrl-sort') as HTMLSelectElement | null
  sortSel?.addEventListener('change', () => {
    state.sort = (sortSel.value as SortKey) || 'recommend'
    renderApp()
  })

  document.getElementById('btn-clear-q')?.addEventListener('click', () => {
    state.q = ''
    renderApp()
  })
  document.getElementById('btn-clear-pmax')?.addEventListener('click', () => {
    state.priceMax = ''
    renderApp()
  })
  document.getElementById('btn-empty-reset')?.addEventListener('click', () => {
    state.preset = 'all'
    state.q = ''
    state.priceMax = ''
    state.sort = 'recommend'
    renderApp()
  })

  document.getElementById('btn-open-filter')?.addEventListener('click', () => {
    state.drawerMode = 'filter'
    renderApp()
  })

  const sheetBoardLbl = state.board === 'holiday' ? '假日榜' : '保值榜'
  const sheetQ = document.getElementById('sheet-q') as HTMLInputElement | null
  sheetQ?.addEventListener('input', () => {
    state.q = sheetQ.value
    const applyBtn = document.getElementById('btn-sheet-apply')
    if (applyBtn) {
      applyBtn.textContent = `查看 ${filteredListings().length} / ${activeListings().length} 台（${sheetBoardLbl}）`
    }
  })
  const sheetPmax = document.getElementById('sheet-pmax') as HTMLInputElement | null
  sheetPmax?.addEventListener('input', () => {
    state.priceMax = sheetPmax.value
    const applyBtn = document.getElementById('btn-sheet-apply')
    if (applyBtn) {
      applyBtn.textContent = `查看 ${filteredListings().length} / ${activeListings().length} 台（${sheetBoardLbl}）`
    }
  })
  document.querySelectorAll<HTMLButtonElement>('[data-sheet-kw]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const kw = btn.dataset.sheetKw || ''
      state.q = state.q.trim() === kw ? '' : kw
      renderApp()
    })
  })
  document.querySelectorAll<HTMLButtonElement>('[data-sheet-pmax]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.priceMax = btn.dataset.sheetPmax ?? ''
      renderApp()
    })
  })
  document.querySelectorAll<HTMLButtonElement>('[data-sheet-sort]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.sort = (btn.dataset.sheetSort as SortKey) || 'recommend'
      renderApp()
    })
  })
  document.getElementById('btn-sheet-reset')?.addEventListener('click', () => {
    state.preset = 'all'
    state.q = ''
    state.priceMax = ''
    state.sort = 'recommend'
    renderApp()
  })
  document.getElementById('btn-sheet-apply')?.addEventListener('click', () => {
    state.drawerMode = null
    renderApp()
  })

  document.querySelectorAll<HTMLElement>('[data-open-detail]').forEach((el) => {
    el.addEventListener('click', (e) => {
      if ((e.target as HTMLElement).closest('[data-cmp-toggle]')) return
      const sku = el.dataset.openDetail
      if (!sku) return
      state.activeSku = sku
      state.drawerMode = 'detail'
      renderApp()
    })
  })

  document.querySelectorAll<HTMLButtonElement>('[data-cmp-toggle]').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation()
      const sku = btn.dataset.cmpToggle
      if (sku) toggleCompare(sku)
    })
  })

  document.querySelectorAll<HTMLButtonElement>('[data-cmp-remove]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const sku = btn.dataset.cmpRemove
      if (!sku) return
      state.compareSkus = state.compareSkus.filter((s) => s !== sku)
      if (state.drawerMode === 'compare' && state.compareSkus.length === 0) {
        state.drawerMode = null
      }
      renderApp()
    })
  })

  document.getElementById('btn-clear-cmp')?.addEventListener('click', () => {
    state.compareSkus = []
    renderApp()
  })

  document.getElementById('btn-open-cmp')?.addEventListener('click', () => {
    if (state.compareSkus.length >= 2) {
      state.drawerMode = 'compare'
      renderApp()
    }
  })

  document.getElementById('btn-open-methodology')?.addEventListener('click', () => {
    state.drawerMode = 'methodology'
    renderApp()
  })

  document.getElementById('btn-open-today')?.addEventListener('click', () => {
    state.drawerMode = 'today'
    renderApp()
  })

  document.getElementById('btn-close-drawer')?.addEventListener('click', () => {
    state.drawerMode = null
    renderApp()
  })

  document.getElementById('drawer-backdrop')?.addEventListener('click', (e) => {
    if ((e.target as HTMLElement).id === 'drawer-backdrop') {
      state.drawerMode = null
      renderApp()
    }
  })

  document.getElementById('today-use-fixture')?.addEventListener('click', () => {
    void setTodayMode('fixture')
  })
  document.getElementById('today-use-live')?.addEventListener('click', () => {
    void setTodayMode('live')
  })
  document.querySelectorAll<HTMLButtonElement>('[data-today-filter]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.todayFilter = (btn.dataset.todayFilter as TodayFilter) || 'all'
      renderApp()
    })
  })
  document.querySelectorAll<HTMLButtonElement>('[data-jump-sku]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const sku = btn.dataset.jumpSku || ''
      state.activeSku = sku
      state.drawerMode = 'detail'
      renderApp()
    })
  })
}

async function pullToday(): Promise<TodayUpdates> {
  const mode = todayModeFromSearch(location.search)
  if (mode === 'missing') return missingToday('未加载今日快照。')
  if (mode === 'blank') return blankToday()
  const path = mode === 'fixture' ? '/data/today-updates.fixture.json' : '/data/today-updates.json'
  try {
    const res = await fetch(path)
    if (!res.ok) return missingToday(`暂无今日更新数据（HTTP ${res.status}）`)
    return normalizeToday(await res.json())
  } catch (err) {
    return missingToday(`今日更新读取失败：${err instanceof Error ? err.message : String(err)}`)
  }
}

function applyToday(next: TodayUpdates) {
  todayData = reconcileToday(next, holidayListings, [])
  highlightSkus = new Set(todayData.highlights.map((item) => item.sku))
}

async function setTodayMode(mode: TodayMode) {
  const url = new URL(location.href)
  if (mode === 'live') url.searchParams.delete('today')
  else url.searchParams.set('today', mode)
  history.replaceState(null, '', `${url.pathname}${url.search}${url.hash}`)
  applyToday(await pullToday())
  renderApp()
}

window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && state.drawerMode) {
    state.drawerMode = null
    renderApp()
  }
})

async function boot() {
  if (isConfigRoute()) {
    await renderConfigPage(app)
    return
  }
  app.innerHTML = `<div class="loading-screen">正在加载武汉本店双视角严选展厅…</div>`
  try {
    const params = new URLSearchParams(location.search)
    state.board = boardFromSearch(location.search)
    const tabParam = params.get('tab')
    if (tabParam === 'today') state.drawerMode = 'today'
    const todayPromise = pullToday()
    const [holRes, valRes, metaRes] = await Promise.all([
      fetch('/data/listings-ranked-holiday.json').then((r) => (r.ok ? r : fetch('/data/listings-ranked.json'))),
      fetch('/data/listings-ranked-value.json').then((r) => (r.ok ? r : fetch('/data/listings-ranked-wuhan.json'))),
      fetch('/data/meta.json'),
    ])
    if (!holRes.ok) throw new Error(`listings-ranked-holiday.json HTTP ${holRes.status}`)
    if (!metaRes.ok) throw new Error(`meta.json HTTP ${metaRes.status}`)
    holidayListings = (await holRes.json()).slice(0, 30)
    valueListings = valRes.ok ? (await valRes.json()).slice(0, 30) : holidayListings
    meta = await metaRes.json()
    applyToday(await todayPromise)
    renderApp()
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err)
    app.innerHTML = `<div class="error-screen">数据加载失败：${esc(msg)}</div>`
  }
}

boot()
