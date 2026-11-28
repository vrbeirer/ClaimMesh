const el = id => document.getElementById(id);
const number = new Intl.NumberFormat();
const timestamp = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'long' });
const day = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });
const signin = el('signin');
const dashboard = el('dashboard');
const dialog = el('timeline');
const signOut = el('sign-out');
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
  signOut.hidden = true;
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
    accountCell.append(button, text(account.email_confirmed_at ? 'Email verified' : 'Email unverified', 'div'));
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

function renderOverview(data) {
  const { summary, activity, accounts } = data;
  el('total-accounts').textContent = number.format(summary.accounts);
  el('active-accounts').textContent = number.format(summary.signed_in_accounts);
  el('sign-ins').textContent = number.format(summary.sign_ins);
  el('all-sign-ins').textContent = `${number.format(summary.all_sign_ins)} recorded total`;
  el('checks').textContent = number.format(activity.reduce((total, item) => total + item.checks, 0));
  const signInCoverage = summary.earliest_sign_in
    ? `Earliest recorded sign-in: ${day.format(new Date(summary.earliest_sign_in))}.`
    : 'No sign-in history recorded. Enable database audit logging in Supabase to start collecting it.';
  const tracking = summary.check_tracking_since ? ` Check tracking provisioned ${day.format(new Date(summary.check_tracking_since))}.` : '';
  el('history-note').textContent = signInCoverage + tracking;
  el('engagement').textContent = `${number.format(summary.checking_accounts)} signed-in users checked. ` +
    `${number.format(summary.returning_accounts)} checked on multiple days (UTC).`;

  const surfaces = { web: 'Website', extension: 'Extension' };
  const sources = { linkedin: 'LinkedIn', twitter: 'X', paste: 'Pasted text' };
  const outcomes = { completed: 'Completed', partial: 'Partial', failed: 'Failed', timeout: 'Timed out', canceled: 'Canceled' };
  el('activity').replaceChildren(...activity.map(item => {
    const row = document.createElement('tr');
    row.append(text(surfaces[item.surface]), text(sources[item.input_kind]), text(outcomes[item.outcome]), text(number.format(item.checks)));
    return row;
  }));
  el('activity-empty').hidden = activity.length !== 0;
  renderAccounts(accounts);
}

async function loadOverview() {
  const current = ++overviewRequest;
  const params = new URLSearchParams({ period: el('period').value, page: String(accountPage) });
  status('Loading dashboard…');
  try {
    const result = await post(`/admin/data?${params}`, { search: el('search').value.trim() });
    if (current !== overviewRequest) return;
    renderOverview(result);
    clearTimeout(lockTimer);
    lockTimer = setTimeout(() => { locked(); status('Your dashboard session expired. Sign in again.'); },
      Math.max(0, result.session_seconds) * 1000);
    signin.hidden = true;
    dashboard.hidden = false;
    signOut.hidden = false;
    status();
  } catch (error) {
    if (current !== overviewRequest) return;
    if (error.status === 401) { locked(); status(); }
    else status(error.message, true);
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
  const button = event.currentTarget.querySelector('button');
  const password = el('password');
  button.disabled = true;
  status('Signing in…');
  try {
    await post('/admin/session', { password: password.value });
    signin.hidden = true;
    signOut.hidden = false;
    await loadOverview();
  } catch (error) {
    status(error.message, true);
    password.focus();
  } finally {
    password.value = '';
    button.disabled = false;
  }
});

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
