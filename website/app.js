'use strict';
const element = (id) => document.getElementById(id);
const form = element('route-search');
let settings = null;
let pending = null;
let csvUrl = null;
const historyCache = new Map();

function today() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}
function validDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value || '')) return false;
  const parsed = new Date(`${value}T12:00:00`);
  return !Number.isNaN(parsed.getTime()) && parsed.getFullYear() >= 2000 && parsed.getFullYear() <= 2100 &&
    `${parsed.getFullYear()}-${String(parsed.getMonth() + 1).padStart(2, '0')}-${String(parsed.getDate()).padStart(2, '0')}` === value;
}
function formatDate(value, weekday = false) {
  return new Intl.DateTimeFormat('en-US', { ...(weekday ? { weekday: 'short' } : {}), month: weekday ? 'short' : 'long', day: 'numeric', year: 'numeric' }).format(new Date(`${value}T12:00:00`));
}
function setStatus(text, isError = false) {
  element('status').textContent = text;
  element('status').hidden = !text;
  element('status').classList.toggle('is-error', isError);
}
function fillSelect(id, options) {
  element(id).replaceChildren(...options.map(({ value, label }) => new Option(label, value)));
}
function readFilters() {
  return { origin: element('origin').value, destination: element('destination').value,
    date: element('travel-date').value, window: element('window').value, sort: element('ranking').value };
}
function applyUrl() {
  const query = new URLSearchParams(location.search);
  for (const [id, values, fallback] of [ ['origin', settings.origins, 'LAX'], ['destination', settings.destinations, 'JFK'], ['window', settings.windows.map(w => w.value), 'Any time'] ]) {
    const value = query.get(id);
    element(id).value = values.includes(value) ? value : values.includes(fallback) ? fallback : values[0];
  }
  element('travel-date').value = validDate(query.get('date')) ? query.get('date') : today();
  element('ranking').value = query.get('sort') === 'cancellation_rate' ? 'cancellation_rate' : 'delay_probability';
  showRoute(readFilters());
}
function showRoute(filters) {
  element('route-heading').textContent = `${filters.origin} / ${filters.destination}`;
  element('route-heading').setAttribute('aria-label', `${filters.origin} to ${filters.destination}`);
  element('selected-date').textContent = formatDate(filters.date, true);
  element('selected-window').textContent = settings.windows.find(w => w.value === filters.window)?.label || filters.window;
  element('leading-option').hidden = true;
}
function resetResults() {
  element('results').hidden = true;
  element('results-table').replaceChildren();
  element('carrier-notes').replaceChildren();
  if (csvUrl) URL.revokeObjectURL(csvUrl);
  csvUrl = null;
  element('download').removeAttribute('href');
}
async function compare(pushUrl) {
  if (!settings || !form.reportValidity()) return;
  const filters = readFilters();
  if (pending) pending.abort();
  const controller = new AbortController();
  pending = controller;
  const query = new URLSearchParams(filters);
  if (pushUrl) history.pushState(null, '', `?${query}`);
  resetResults();
  showRoute(filters);
  element('empty-state').hidden = true;
  element('compare-button').disabled = true;
  element('compare-button').textContent = 'Comparing…';
  element('results').setAttribute('aria-busy', 'true');
  setStatus('Comparing historical options…');
  try {
    let historyRows = historyCache.get(filters.origin);
    if (!historyRows) {
      const file = settings.shards[filters.origin];
      if (!file) throw new Error('No history is available for this origin.');
      const response = await fetch(`./data/${file}`, { signal: controller.signal });
      if (!response.ok) throw new Error('Flight history could not be loaded. Please try again.');
      const payload = await response.json();
      if (!Array.isArray(payload)) throw new Error('Flight history has an invalid format. Reload the page.');
      historyRows = payload.map(values => {
        if (!Array.isArray(values)) return values;
        if (!Array.isArray(settings.columns)) throw new Error('Website files are out of sync. Reload the page after deployment finishes.');
        return Object.fromEntries(settings.columns.map((key,i)=>[key,values[i]]));
      });
      if (historyRows.some(row => !row || typeof row.Origin !== 'string' || typeof row.Dest !== 'string' || !Number.isFinite(row.completed_samples))) {
        throw new Error('Website data and code are out of sync. Reload the page after deployment finishes.');
      }
      historyCache.set(filters.origin, historyRows);
    }
    if (controller.signal.aborted) return;
    const rows = FlightScoring.rank(settings, historyRows, filters);
    if (!rows.length) {
      setStatus(`Insufficient data for this route or window. Each option needs at least ${settings.metadata.min_samples} completed flights. Try another window or route.`, true);
      return;
    }
    const notes = [...new Set(rows.slice(0,3).map(r=>r.Reporting_Airline))].flatMap(code=>{
      const airline=settings.airlines[code];
      return airline?.note ? [{text:airline.note, partners:code==='YX'?['AA','DL','UA'].map(c=>({name:settings.airlines[c].name,url:settings.airlines[c].website})):[]}] : [];
    });
    const data = {rows, notes, table_html:FlightScoring.render(settings,rows), csv:FlightScoring.csv(rows)};
    const best = data.rows[0];
    const cancellationRanking = filters.sort === 'cancellation_rate';
    element('best-probability').textContent = `${((cancellationRanking ? best.cancellation_rate : best.delay_probability) * 100).toFixed(1)}%`;
    element('best-metric-label').textContent = cancellationRanking ? 'Lowest historical cancellation rate' : 'Lowest estimated delay chance';
    element('best-airline').textContent = best.airline_name;
    element('best-window').textContent = best.departure_label;
    element('leading-option').hidden = false;
    element('results-heading').textContent = `${filters.origin} to ${filters.destination}`;
    element('results-date').textContent = `For ${formatDate(filters.date)}. ${cancellationRanking ? "Lowest historical cancellation rate" : "Lowest estimated delay chance"} first.`;
    // The browser renderer escapes all exported table values and links.
    element('results-table').innerHTML = data.table_html;
    for (const note of data.notes) {
      const paragraph = document.createElement('p');
      paragraph.textContent = note.text;
      for (const partner of note.partners) {
        paragraph.append(' ');
        const link = document.createElement('a');
        link.textContent = partner.name;
        link.href = partner.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        paragraph.append(link);
      }
      element('carrier-notes').append(paragraph);
    }
    csvUrl = URL.createObjectURL(new Blob([data.csv], { type: 'text/csv;charset=utf-8' }));
    element('download').href = csvUrl;
    element('results').hidden = false;
    setStatus('');
  } catch (error) {
    if (error.name !== 'AbortError') setStatus(error.message || 'Flight history could not be loaded. Please try again.', true);
  } finally {
    if (pending === controller) {
      pending = null;
      element('compare-button').disabled = false;
      element('compare-button').textContent = 'Compare options';
      element('results').setAttribute('aria-busy', 'false');
    }
  }
}
async function initialize() {
  element('search-fields').disabled = true;
  element('retry').hidden = true;
  setStatus('Loading flight history…');
  try {
    const response = await fetch('./data/manifest.json', { cache: 'no-cache' });
    const data = await response.json();
    if (!response.ok || data.status !== 'ready') throw new Error(data.message || 'Flight history could not be loaded.');
    settings = data;
    fillSelect('origin', data.origins.map(value => ({ value, label: value })));
    fillSelect('destination', data.destinations.map(value => ({ value, label: value })));
    fillSelect('window', data.windows);
    element('history-coverage').textContent = `History: ${data.metadata.history_start} to ${data.metadata.history_end}. Times are origin-local.`;
    element('training-rows').textContent = data.metadata.training_rows.toLocaleString('en-US');
    element('search-fields').disabled = false;
    applyUrl();
    setStatus('');
    if (new URLSearchParams(location.search).has('origin')) await compare(false);
  } catch (error) {
    setStatus(error.message || 'Flight history could not be loaded. Try again.', true);
    element('retry').hidden = false;
  }
}
form.addEventListener('submit', (event) => { event.preventDefault(); compare(true); });
element('ranking').addEventListener('change', () => compare(true));
element('retry').addEventListener('click', initialize);
window.addEventListener('popstate', () => {
  if (!settings) return;
  if (pending) { pending.abort(); pending = null; }
  resetResults();
  applyUrl();
  if (new URLSearchParams(location.search).has('origin')) compare(false);
  else { element('empty-state').hidden = false; setStatus(''); element('compare-button').disabled = false; element('compare-button').textContent = 'Compare options'; }
});
initialize();
