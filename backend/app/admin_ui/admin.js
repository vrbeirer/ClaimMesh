const el = id => document.getElementById(id);
const number = new Intl.NumberFormat();
const timestamp = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'long' });
const day = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });
const chartDay = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', timeZone: 'UTC' });
const signin = el('signin');
const dashboard = el('dashboard');
const dialog = el('timeline');
const signOut = el('sign-out');
const refresh = el('refresh');
const trendSlider = el('trend-slider');
const seriesButtons = [...document.querySelectorAll('[data-series]')];
const surfaceButtons = [...document.querySelectorAll('[data-surface]')];
const surfaces = { web: 'Website', extension: 'Extension' };
const sources = { linkedin: 'LinkedIn', twitter: 'X', paste: 'Pasted text' };
const outcomes = { completed: 'Completed', partial: 'Partial', failed: 'Failed', timeout: 'Timed out', canceled: 'Canceled' };
let dailyActivity = [];
let checksByGroup = [];
let series = 'sign_ins';
let surface = '';
let accountPage = 1;
let timelinePage = 1;
let selectedAccount;
let overviewRequest = 0;
let timelineRequest = 0;
let lockTimer;

async function request(path, options = {}) {
  const response = await fetch(path, { cache: 'no-store', ...options });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw Object.assign(new Error(typeof body.detail === 'string' ? body.detail : 'Couldn’t complete the request.'), {
      status: response.status,
    });
  }
  return response.status === 204 ? null : response.json();
}

function post(path, body) {
  return request(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
}

function status(message = '', error = false) {
  el('status').textContent = message;
  el('status').toggleAttribute('data-error', error);
}

function locked() {
  clearTimeout(lockTimer);
  ++overviewRequest;
  ++timelineRequest;
  if (dialog.open) dialog.close();
  selectedAccount = undefined;
  accountPage = 1;
  for (const id of ['accounts', 'activity', 'timeline-rows', 'timeline-account', 'search']) {
    const field = el(id);
    field.replaceChildren();
    if (field instanceof HTMLInputElement) field.value = '';
  }
  dashboard.hidden = true;
  el('top-actions').hidden = true;
  dailyActivity = [];
  checksByGroup = [];
  surface = '';
  el('trend-plot').replaceChildren();
  signin.hidden = false;
  el('password').focus();
}

function text(value, tag = 'td') {
  const node = document.createElement(tag);
  node.textContent = value;
  return node;
}

function timeCell(value) {
  const cell = document.createElement('td');
  if (value) {
    const time = text(timestamp.format(new Date(value)), 'time');
    time.dateTime = value;
    cell.append(time);
  } else {
    cell.textContent = '—';
  }
  return cell;
}

function renderAccounts({ rows, has_more }) {
  el('accounts').replaceChildren(...rows.map(account => {
    const row = document.createElement('tr');
    const accountCell = document.createElement('td');
    const button = text(account.email || 'Account without email', 'button');
    button.type = 'button';
    button.className = 'account-link';
    button.addEventListener('click', () => {
      selectedAccount = account;
      timelinePage = 1;
      dialog.showModal();
      void loadTimeline();
    });
    const accountDetails = document.createElement('div');
    const verification = text(account.email_confirmed_at ? 'Verified' : 'Unverified', 'span');
    verification.className = `verification${account.email_confirmed_at ? ' verified' : ''}`;
    accountDetails.append(verification);
    accountCell.append(button, accountDetails);
    const signIns = text(number.format(account.sign_ins));
    signIns.append(text(`${number.format(account.all_sign_ins)} recorded total`, 'div'));
    row.append(accountCell, signIns, timeCell(account.last_sign_in_at), text(number.format(account.checks)));
    return row;
  }));
  el('accounts-empty').hidden = rows.length !== 0;
  el('accounts-previous').disabled = accountPage === 1;
  el('accounts-next').disabled = !has_more || accountPage === 10000;
  el('accounts-page').textContent = `Page ${accountPage}`;
}

function svgElement(tag, attributes) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function selectChartDay(index) {
  const row = dailyActivity[index];
  if (!row) return;
  const value = number.format(row[series]);
  const date = chartDay.format(new Date(row.date));
  const label = series === 'sign_ins' ? 'sign-ins' : 'fact-checks';
  el('trend-value').textContent = value;
  el('trend-date').textContent = `${label} on ${date} (UTC)`;
  trendSlider.value = index;
  trendSlider.setAttribute('aria-valuetext', `${date}, ${value} ${label}`);
  el('trend-plot').querySelector('.selected')?.classList.remove('selected');
  el('trend-plot').querySelector(`[data-day="${index}"]`)?.classList.add('selected');
}

function renderTrend() {
  const plot = el('trend-plot');
  const dates = dailyActivity.length;
  for (const button of seriesButtons) button.setAttribute('aria-pressed', button.dataset.series === series);
  plot.replaceChildren();
  trendSlider.hidden = dates < 2;
  el('trend-empty').hidden = dailyActivity.some(row => row[series] > 0);
  if (!dates) return;
  const width = 600;
  const height = 116;
  const baseline = height - 2;
  const spacing = width / dates;
  const barWidth = Math.min(spacing * .68, 40);
  const maximum = Math.max(1, ...dailyActivity.map(row => row[series]));
  const svg = svgElement('svg', { viewBox: `0 0 ${width} ${height}`, preserveAspectRatio: 'none' });
  for (const y of [12, 46, 80, baseline]) {
    svg.append(svgElement('line', { x1: 0, x2: width, y1: y, y2: y }));
  }
  dailyActivity.forEach((row, index) => {
    const x = spacing * index;
    const barHeight = row[series] ? Math.max(5, (baseline - 12) * row[series] / maximum) : 2;
    const group = svgElement('g', { 'data-day': index });
    group.append(
      svgElement('rect', { class: 'chart-bar', x: x + (spacing - barWidth) / 2, y: baseline - barHeight,
        width: barWidth, height: barHeight, rx: 3 }),
      svgElement('rect', { class: 'chart-target', x, y: 0, width: spacing, height }),
    );
    group.addEventListener('pointerenter', () => selectChartDay(index));
    group.addEventListener('click', () => selectChartDay(index));
    svg.append(group);
  });
  plot.append(svg);
  trendSlider.max = dates - 1;
  el('trend-first').textContent = chartDay.format(new Date(dailyActivity[0].date));
  el('trend-last').textContent = chartDay.format(new Date(dailyActivity[dates - 1].date));
  el('trend-range').textContent = `Latest ${dates} calendar days in the selected range`;
  selectChartDay(dates - 1);
}

function renderActivity() {
  const activeRows = checksByGroup.filter(item => !surface || item.surface === surface);
  for (const button of surfaceButtons) button.setAttribute('aria-pressed', button.dataset.surface === surface);
  el('clear-surface').hidden = !surface;
  el('activity-filter').textContent = surface ? surfaces[surface] : 'All sources';
  el('activity').replaceChildren(...activeRows.map(item => {
    const row = document.createElement('tr');
    row.append(text(surfaces[item.surface]), text(sources[item.input_kind]), text(outcomes[item.outcome]), text(number.format(item.checks)));
    return row;
  }));
  el('activity-empty').hidden = activeRows.length !== 0;
}

function renderOverview(data) {
  const { summary, activity, accounts, daily_activity = [] } = data;
  dailyActivity = daily_activity;
  checksByGroup = activity;
  el('total-accounts').textContent = number.format(summary.accounts);
  el('active-accounts').textContent = number.format(summary.signed_in_accounts);
  el('sign-ins').textContent = number.format(summary.sign_ins);
  el('all-sign-ins').textContent = `${number.format(summary.all_sign_ins)} recorded total`;
  const totalChecks = activity.reduce((total, item) => total + item.checks, 0);
  el('checks').textContent = number.format(totalChecks);
  for (const channel of Object.keys(surfaces)) {
    const total = activity.filter(item => item.surface === channel).reduce((sum, item) => sum + item.checks, 0);
    el(`${channel}-total`).textContent = number.format(total);
    el(`${channel}-share`).value = totalChecks ? total / totalChecks : 0;
  }
  const signInCoverage = summary.earliest_sign_in
    ? `Earliest recorded sign-in: ${day.format(new Date(summary.earliest_sign_in))}.`
    : 'No sign-in events have been recorded yet.';
  const tracking = summary.check_tracking_since ? ` Check tracking provisioned ${day.format(new Date(summary.check_tracking_since))}.` : '';
  el('history-note').textContent = signInCoverage + tracking;
  el('engagement').textContent = `${number.format(summary.checking_accounts)} signed-in users checked. ` +
    `${number.format(summary.returning_accounts)} checked on multiple days (UTC).`;

  renderTrend();
  renderActivity();
  renderAccounts(accounts);
}

async function loadOverview() {
  const current = ++overviewRequest;
  const params = new URLSearchParams({ period: el('period').value, page: String(accountPage) });
  status('Loading dashboard…');
  refresh.disabled = true;
  try {
    const result = await post(`/admin/data?${params}`, { search: el('search').value.trim() });
    if (current !== overviewRequest) return;
    renderOverview(result);
    clearTimeout(lockTimer);
    lockTimer = setTimeout(() => { locked(); status('Your dashboard session expired. Sign in again.'); },
      Math.max(0, result.session_seconds) * 1000);
    signin.hidden = true;
    dashboard.hidden = false;
    el('top-actions').hidden = false;
    status();
  } catch (error) {
    if (current !== overviewRequest) return;
    if (error.status === 401) { locked(); status(); }
    else status(error.message, true);
  } finally {
    if (current === overviewRequest) refresh.disabled = false;
  }
}

async function loadTimeline() {
  const current = ++timelineRequest;
  const account = selectedAccount;
  el('timeline-account').textContent = account.email || 'Account without email';
  el('timeline-details').textContent = `Joined ${day.format(new Date(account.created_at))}. ` +
    'All recorded sign-ins. Times use your browser’s time zone.';
  el('timeline-rows').replaceChildren();
  el('timeline-status').textContent = 'Loading sign-ins…';
  el('timeline-previous').disabled = true;
  el('timeline-next').disabled = true;
  try {
    const result = await post(`/admin/sign-ins?page=${timelinePage}`, { account: account.id });
    if (current !== timelineRequest || !dialog.open) return;
    const methods = { google: 'Google', email: 'Email', password: 'Password' };
    el('timeline-rows').replaceChildren(...result.rows.map(event => {
      const row = document.createElement('tr');
      row.append(timeCell(event.created_at), text(methods[event.provider] ?? event.provider ?? 'Unavailable'));
      return row;
    }));
    el('timeline-status').textContent = result.rows.length ? '' : 'No recorded sign-ins for this account.';
    el('timeline-previous').disabled = timelinePage === 1;
    el('timeline-next').disabled = !result.has_more || timelinePage === 10000;
    el('timeline-page').textContent = `Page ${timelinePage}`;
  } catch (error) {
    if (current !== timelineRequest) return;
    if (error.status === 401) { locked(); status('Your dashboard session expired. Sign in again.'); }
    else el('timeline-status').textContent = error.message;
  }
}

el('signin-form').addEventListener('submit', async event => {
  event.preventDefault();
  const button = event.currentTarget.querySelector('button[type="submit"]');
  const password = el('password');
  button.disabled = true;
  status('Signing in…');
  try {
    await post('/admin/session', { password: password.value });
    signin.hidden = true;
    el('top-actions').hidden = false;
    await loadOverview();
  } catch (error) {
    status(error.message, true);
    password.focus();
  } finally {
    password.value = '';
    password.type = 'password';
    el('show-password').setAttribute('aria-pressed', 'false');
    el('show-password').textContent = 'Show password';
    button.disabled = false;
  }
});

el('show-password').addEventListener('click', event => {
  const input = el('password');
  const show = input.type === 'password';
  input.type = show ? 'text' : 'password';
  event.currentTarget.setAttribute('aria-pressed', show);
  event.currentTarget.textContent = show ? 'Hide password' : 'Show password';
});
refresh.addEventListener('click', () => void loadOverview());
trendSlider.addEventListener('input', () => selectChartDay(Number(trendSlider.value)));
for (const button of seriesButtons) button.addEventListener('click', () => {
  series = button.dataset.series;
  renderTrend();
});
for (const button of surfaceButtons) button.addEventListener('click', () => {
  surface = surface === button.dataset.surface ? '' : button.dataset.surface;
  renderActivity();
});
el('clear-surface').addEventListener('click', () => { surface = ''; renderActivity(); });

signOut.addEventListener('click', async () => {
  signOut.disabled = true;
  try {
    await request('/admin/session', { method: 'DELETE' });
    locked();
    status();
  } catch (error) {
    status(error.message, true);
  } finally {
    signOut.disabled = false;
  }
});
el('search-form').addEventListener('submit', event => { event.preventDefault(); accountPage = 1; void loadOverview(); });
el('period').addEventListener('change', () => { accountPage = 1; void loadOverview(); });
el('accounts-previous').addEventListener('click', () => { --accountPage; void loadOverview(); });
el('accounts-next').addEventListener('click', () => { ++accountPage; void loadOverview(); });
el('timeline-previous').addEventListener('click', () => { --timelinePage; void loadTimeline(); });
el('timeline-next').addEventListener('click', () => { ++timelinePage; void loadTimeline(); });
window.addEventListener('pageshow', event => { if (event.persisted) { locked(); void loadOverview(); } });
void loadOverview();
