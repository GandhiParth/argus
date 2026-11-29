'use strict';

const dashboardData = JSON.parse(document.getElementById('dashboard-data').textContent);
const sectorData = dashboardData.sectors || [];
const longStocks = dashboardData.long || [];
const shortStocks = dashboardData.short || [];
const ipoStocks = dashboardData.ipo || [];
const $ = (id) => document.getElementById(id);

// Each watchlist owns an independent selection basket for this browser session.
const pageBaskets = {
  long: new Set(),
  short: new Set(),
  ipo: new Set(),
};
let activePage = 'overview';
let activeBasket = new Set();
let sectorSort = { key: 'sector_rank', ascending: true };

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char]);
}

function number(value, digits = 1) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed.toFixed(digits) : '—';
}

function signed(value, digits = 1) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return '—';
  return `${parsed > 0 ? '+' : ''}${parsed.toFixed(digits)}`;
}

function boolValue(value) {
  if (value === true || value === 1 || value === 'true' || value === 'True') return true;
  if (value === false || value === 0 || value === 'false' || value === 'False') return false;
  return null;
}

function flag(value) {
  const parsed = boolValue(value);
  if (parsed === null) return '<span class="flag no">—</span>';
  return `<span class="flag ${parsed ? 'yes' : 'no'}">${parsed ? '✓' : '—'}</span>`;
}

function checkbox(symbol) {
  const safeSymbol = escapeHtml(symbol);
  const checked = activeBasket.has(String(symbol)) ? 'checked' : '';
  return `<input type="checkbox" class="checkbox row-check" data-symbol="${safeSymbol}" ${checked} aria-label="Select ${safeSymbol}">`;
}

function showPage(page) {
  activePage = page;
  activeBasket = pageBaskets[page] || new Set();
  document.querySelectorAll('.page').forEach((section) => {
    section.classList.toggle('hidden', section.id !== page);
  });
  document.querySelectorAll('.nav button').forEach((button) => {
    button.classList.toggle('active', button.dataset.page === page);
  });

  if (page === 'sectors') renderSectors();
  if (page === 'long') renderLong();
  if (page === 'short') renderShort();
  if (page === 'ipo') renderIpo();
  updateBasket();
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

document.querySelectorAll('.nav button').forEach((button) => {
  button.addEventListener('click', () => showPage(button.dataset.page));
});

function renderSectors() {
  const query = $('sectorSearch').value.trim().toLowerCase();
  const rows = sectorData.filter((sector) => String(sector.sector ?? '').toLowerCase().includes(query));
  rows.sort((a, b) => {
    const left = a[sectorSort.key];
    const right = b[sectorSort.key];
    const leftNumber = Number(left);
    const rightNumber = Number(right);
    let comparison;
    if (Number.isFinite(leftNumber) && Number.isFinite(rightNumber)) comparison = leftNumber - rightNumber;
    else comparison = String(left ?? '').localeCompare(String(right ?? ''));
    return sectorSort.ascending ? comparison : -comparison;
  });

  $('sectorRows').innerHTML = rows.map((sector) => {
    const change = Number(sector.rs_change);
    const pct = Number(sector.rs_pct_change);
    const changeClass = Number.isFinite(change) && change >= 0 ? 'green' : 'red';
    const pctClass = Number.isFinite(pct) && pct >= 0 ? 'green' : 'red';
    return `<tr>
      <td>${escapeHtml(sector.sector_rank)}</td>
      <td class="symbol">${escapeHtml(sector.sector)}</td>
      <td>${escapeHtml(sector.stock_count)}</td>
      <td>${number(sector.rs)}</td>
      <td class="muted">${number(sector.rs_prev_week)}</td>
      <td class="${changeClass}">${signed(sector.rs_change)}</td>
      <td class="${pctClass}">${signed(sector.rs_pct_change)}%</td>
      <td>${number(sector.score, 1)}</td>
    </tr>`;
  }).join('') || '<tr><td colspan="8" class="empty">No matching sectors.</td></tr>';
}

function renderLong() {
  const top = $('topN').value;
  const sma = $('sma').value;
  const high = $('high').value;
  const fno = $('fno').value;
  const selectedSectors = [...$('sectorMulti').selectedOptions].map((option) => option.value);
  const query = $('longSearch').value.trim().toLowerCase();

  const rows = longStocks.filter((stock) => {
    const sectorRank = Number(stock.sector_rank);
    const matchesTop = top === 'all' || (Number.isFinite(sectorRank) && sectorRank <= Number(top));
    const matchesManual = selectedSectors.length === 0 || selectedSectors.includes(String(stock.sector));
    const matchesSma = sma === 'all' || String(boolValue(stock.close_sma_200_flag)) === sma;
    const matchesHigh = high === 'all' || String(boolValue(stock['52w_high_flag'])) === high;
    const matchesFno = fno === 'all' || String(boolValue(stock.fno_flag)) === fno;
    const searchText = [stock.symbol, stock.sector, stock.industry].join(' ').toLowerCase();
    return matchesTop && matchesManual && matchesSma && matchesHigh && matchesFno && searchText.includes(query);
  });

  // Sort by sector rank ascending, then RS descending.
  rows.sort((a, b) => {
    const rankA = a.sector_rank == null ? NaN : Number(a.sector_rank);
    const rankB = b.sector_rank == null ? NaN : Number(b.sector_rank);

    // First: sector rank ascending, nulls last.
    if (Number.isFinite(rankA) && Number.isFinite(rankB)) {
      if (rankA !== rankB) return rankA - rankB;
    } else if (Number.isFinite(rankA)) {
      return -1;
    } else if (Number.isFinite(rankB)) {
      return 1;
    }

    // Second: RS descending, nulls last.
    const rsA = a.rs == null ? NaN : Number(a.rs);
    const rsB = b.rs == null ? NaN : Number(b.rs);

    if (Number.isFinite(rsA) && Number.isFinite(rsB)) {
      if (rsA !== rsB) return rsB - rsA;
    } else if (Number.isFinite(rsA)) {
      return -1;
    } else if (Number.isFinite(rsB)) {
      return 1;
    }

    // Final tie-breaker: symbol alphabetically.
    return String(a.symbol ?? '').localeCompare(String(b.symbol ?? ''));
  });
  $('longCount').textContent = `${rows.length} / ${longStocks.length}`;
  $('longRows').innerHTML = rows.map((stock) => {
    const rankChange = Number(stock.change_in_rank);
    const rankClass = Number.isFinite(rankChange) && rankChange >= 0 ? 'green' : 'red';
    return `<tr>
      <td>${checkbox(stock.symbol)}</td>
      <td class="symbol">${escapeHtml(stock.symbol)}</td>
      <td>${number(stock.rs)}</td>
      <td class="muted">${number(stock.rs_prev_week)}</td>
      <td class="${rankClass}">${signed(stock.change_in_rank, 0)}</td>
      <td>${escapeHtml(stock.sector)}</td>
      <td class="muted">${escapeHtml(stock.industry)}</td>
      <td>${flag(stock.close_sma_200_flag)}</td>
      <td>${flag(stock['52w_high_flag'])}</td>
      <td>${flag(stock.fno_flag)}</td>
    </tr>`;
  }).join('') || '<tr><td colspan="10" class="empty">No stocks match these filters.</td></tr>';
  updateSelectVisible('longRows', 'selectVisibleLong');
}

function renderShort() {
  const sort = $('shortSort').value;
  const scanFlag = $('shortScanFlag').value;
  const query = $('shortSearch').value.trim().toLowerCase();
  const rows = shortStocks.filter((stock) => {
    const matchesSymbol = String(stock.symbol ?? '').toLowerCase().includes(query);
    const parsedFlag = boolValue(stock.scan_flag);
    const matchesFlag = scanFlag === 'all'
      || (parsedFlag !== null ? String(parsedFlag) === scanFlag : String(stock.scan_flag ?? '') === scanFlag);
    return matchesSymbol && matchesFlag;
  });
  rows.sort((a, b) => {
    if (sort === 'rank') return Number(a.change_in_rank) - Number(b.change_in_rank);
    if (sort === 'symbol') return String(a.symbol).localeCompare(String(b.symbol));
    return Number(a.rs) - Number(b.rs);
  });

  $('shortCount').textContent = rows.length;
  $('shortRows').innerHTML = rows.map((stock) => {
    return `<tr>
      <td>${checkbox(stock.symbol)}</td>
      <td class="symbol">${escapeHtml(stock.symbol)}</td>
      <td>${number(stock.rs)}</td>
      <td class="muted">${number(stock.rs_prev_week)}</td>
      <td class="red">${signed(stock.change_in_rank, 0)}</td>
    </tr>`;
  }).join('') || '<tr><td colspan="5" class="empty">No matching stocks.</td></tr>';
  updateSelectVisible('shortRows', 'selectVisibleShort');
}

function renderIpo() {
  const query = $('ipoSearch').value.trim().toLowerCase();
  const rows = ipoStocks.filter((stock) => String(stock.symbol ?? '').toLowerCase().includes(query));
  $('ipoCount').textContent = rows.length;
  $('ipoRows').innerHTML = rows.map((stock) => `<tr><td>${checkbox(stock.symbol)}</td><td class="symbol">${escapeHtml(stock.symbol)}</td></tr>`).join('')
    || '<tr><td colspan="2" class="empty">No matching stocks.</td></tr>';
  updateSelectVisible('ipoRows', 'selectVisibleIpo');
}

function updateSelectVisible(tableBodyId, selectAllId) {
  const visibleChecks = [...document.querySelectorAll(`#${tableBodyId} .row-check`)];
  $(selectAllId).checked = visibleChecks.length > 0 && visibleChecks.every((input) => input.checked);
  $(selectAllId).indeterminate = visibleChecks.some((input) => input.checked) && !$(selectAllId).checked;
}

function updateBasket() {
  const items = [...activeBasket];
  const labels = { long: 'LONG CLIPBOARD', short: 'SHORT CLIPBOARD', ipo: 'IPO CLIPBOARD' };
  $('basketPage').textContent = labels[activePage] || 'PAGE CLIPBOARD';
  $('basketCount').textContent = `${items.length} selected`;
  $('basketPreview').textContent = items.length ? items.join(', ')
    : (labels[activePage] ? 'Select stocks on this page to build your list…' : 'Open a watchlist page to select stocks.');
  $('copyPlain').disabled = items.length === 0;
  $('copyNse').disabled = items.length === 0;
  $('clearBasket').disabled = items.length === 0;
}

document.addEventListener('change', (event) => {
  if (event.target.classList.contains('row-check')) {
    const symbol = event.target.dataset.symbol;
    if (event.target.checked) activeBasket.add(symbol);
    else activeBasket.delete(symbol);
    updateBasket();
    const tableBodyId = { long: 'longRows', short: 'shortRows', ipo: 'ipoRows' }[activePage];
    const selectAllId = { long: 'selectVisibleLong', short: 'selectVisibleShort', ipo: 'selectVisibleIpo' }[activePage];
    if (tableBodyId) updateSelectVisible(tableBodyId, selectAllId);
  }
});

function selectVisible(tableBodyId, checked, selectAllId) {
  document.querySelectorAll(`#${tableBodyId} .row-check`).forEach((input) => {
    input.checked = checked;
    if (checked) activeBasket.add(input.dataset.symbol);
    else activeBasket.delete(input.dataset.symbol);
  });
  $(selectAllId).indeterminate = false;
  updateBasket();
}

$('selectVisibleLong').addEventListener('change', (event) => selectVisible('longRows', event.target.checked, 'selectVisibleLong'));
$('selectVisibleShort').addEventListener('change', (event) => selectVisible('shortRows', event.target.checked, 'selectVisibleShort'));
$('selectVisibleIpo').addEventListener('change', (event) => selectVisible('ipoRows', event.target.checked, 'selectVisibleIpo'));

['topN', 'sectorMulti', 'sma', 'high', 'fno'].forEach((id) => $(id).addEventListener('change', renderLong));
$('longSearch').addEventListener('input', renderLong);
$('resetLong').addEventListener('click', () => {
  ['topN', 'sma', 'high', 'fno'].forEach((id) => { $(id).value = 'all'; });
  [...$('sectorMulti').options].forEach((option) => { option.selected = false; });
  $('longSearch').value = '';
  renderLong();
});
$('shortSort').addEventListener('change', renderShort);
$('shortScanFlag').addEventListener('change', renderShort);
$('shortSearch').addEventListener('input', renderShort);
$('ipoSearch').addEventListener('input', renderIpo);
$('sectorSearch').addEventListener('input', renderSectors);

document.querySelectorAll('#sectorTable thead th[data-sort]').forEach((header) => {
  header.addEventListener('click', () => {
    const key = header.dataset.sort;
    sectorSort = { key, ascending: sectorSort.key === key ? !sectorSort.ascending : true };
    renderSectors();
  });
});

$('clearBasket').addEventListener('click', () => {
  activeBasket.clear();
  if (activePage === 'long') renderLong();
  if (activePage === 'short') renderShort();
  if (activePage === 'ipo') renderIpo();
  updateBasket();
});

async function copyList(useNsePrefix) {
  const items = [...activeBasket];
  if (!items.length) return;
  const value = items.map((symbol) => useNsePrefix ? `NSE:${symbol}` : symbol).join(',');
  try {
    await navigator.clipboard.writeText(value);
    const button = useNsePrefix ? $('copyNse') : $('copyPlain');
    const originalText = button.textContent;
    button.textContent = `Copied ${items.length}`;
    window.setTimeout(() => { button.textContent = originalText; }, 1400);
  } catch (error) {
    window.prompt('Copy your symbols:', value);
  }
}

$('copyPlain').addEventListener('click', () => copyList(false));
$('copyNse').addEventListener('click', () => copyList(true));

// Initial render. Selections are kept independently per watchlist until the page is reloaded.
renderSectors();
renderLong();
renderShort();
renderIpo();
updateBasket();

