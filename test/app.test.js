const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { createApp, normalize } = require('../server');

test('validates reviewed dates and meter readings', () => {
  const mail = { kind: 'mail', summary: 'Bill', actions: [{ description: 'Pay', due_date: '2026-02-28' }] };
  assert.equal(normalize(mail).actions[0].due_date, '2026-02-28');
  assert.throws(() => normalize({ ...mail, actions: [{ description: 'Pay', due_date: '2026-02-30' }] }));
  assert.throws(() => normalize({ ...mail, actions: [{ description: 'Pay', due_date: '2026-02-28extra' }] }));
  assert.throws(() => normalize({ kind: 'meter', summary: 'Reading', meter: { type: 'water', value: '' } }));
  assert.equal(normalize({ kind: 'meter', summary: 'Reading', meter: { type: 'water', value: '0' } }).meter.value, 0);
});

test('analyzes, saves and retries partially synced records without duplicating successful events', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'scanbox-'));
  const calls = [];
  let failSecond = true;
  const fakeFetch = async (url, options) => {
    const body = JSON.parse(options.body);
    calls.push({ url, body });
    if (url.includes('openai.com')) return new Response(JSON.stringify({ choices: [{ message: { content: JSON.stringify({ category: 'Bill', summary: 'Payment due', actions: [{ description: 'Pay', due_date: '2026-04-01' }] }) } }] }));
    if (body.summary === 'Call' && failSecond) return new Response('', { status: 500 });
    return new Response('', { status: 200 });
  };
  const server = createApp({
    env: { OPENAI_API_KEY: 'test', HA_URL: 'http://homeassistant.local:8123', HA_TOKEN: 'test', HA_CALENDAR: 'calendar.mail' },
    dataFile: path.join(dir, 'records.json'), fetch: fakeFetch
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(async () => { await new Promise(resolve => server.close(resolve)); await fs.rm(dir, { recursive: true, force: true }); });
  const base = `http://127.0.0.1:${server.address().port}`;
  const post = (url, body) => fetch(base + url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

  const analyzed = await post('/api/analyze', { kind: 'mail', image: 'data:image/png;base64,iVBORw0KGgo=' });
  assert.equal((await analyzed.json()).summary, 'Payment due');
  const badImage = await post('/api/analyze', { kind: 'mail', image: 'data:image/png;base64,YWJj' });
  assert.equal(badImage.status, 400);
  const saved = await post('/api/records', { kind: 'mail', category: 'Bill', summary: 'Payment due', actions: [
    { description: 'Pay', due_date: '2026-04-01' }, { description: 'Call', due_date: '2026-04-02' }, { description: 'Review', due_date: '' }
  ] });
  const record = await saved.json();
  const first = await post(`/api/records/${record.id}/sync`, {});
  assert.equal(first.status, 400);
  const persisted = await (await fetch(base + '/api/records')).json();
  assert.deepEqual(persisted[0].syncedActions, [0]);
  failSecond = false;
  const retry = await post(`/api/records/${record.id}/sync`, {});
  assert.equal(retry.status, 200);
  assert.deepEqual((await retry.json()).syncedActions, [0, 1]);
  assert.equal(calls.filter(call => call.body.summary === 'Pay').length, 1);
  assert.equal(calls.find(call => call.body.summary === 'Pay').body.end_date, '2026-04-02');
  assert.equal(calls.filter(call => call.body.summary === 'Review').length, 0);
});

test('syncs meter readings and refuses to replace a newer synced reading', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'scanbox-'));
  const calls = [];
  const server = createApp({ env: { HA_URL: 'http://homeassistant.local:8123', HA_TOKEN: 'test' }, dataFile: path.join(dir, 'records.json'), fetch: async (url, options) => {
    calls.push({ url, body: JSON.parse(options.body) });
    return new Response('{}');
  } });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(async () => { await new Promise(resolve => server.close(resolve)); await fs.rm(dir, { recursive: true, force: true }); });
  const base = `http://127.0.0.1:${server.address().port}`;
  const post = (url, body) => fetch(base + url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const make = async value => (await post('/api/records', { kind: 'meter', summary: 'Water', meter: { type: 'water', value, unit: 'm³' } })).json();
  const old = await make(100);
  await new Promise(resolve => setTimeout(resolve, 5));
  const latest = await make(101);
  assert.equal((await post(`/api/records/${latest.id}/sync`, {})).status, 200);
  assert.equal((await post(`/api/records/${old.id}/sync`, {})).status, 400);
  assert.equal(calls.length, 1);
  assert.match(calls[0].url, /sensor\.scanbox_water$/);
  assert.equal(calls[0].body.state, '101');
});
