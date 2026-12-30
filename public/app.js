const $ = id => document.getElementById(id);
let reviewKind = 'mail';

async function api(url, body) {
  const response = await fetch(url, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Request failed.');
  return result;
}

function message(text) { $('status').textContent = text; }

function readPhoto(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error('Could not read the photo.'));
    reader.readAsDataURL(file);
  });
}

$('capture').addEventListener('submit', async event => {
  event.preventDefault();
  const button = event.submitter;
  button.disabled = true;
  $('review').hidden = true;
  message('Analyzing photo…');
  try {
    const file = $('photo').files[0];
    if (!file || file.size > 10 * 1024 * 1024) throw new Error('Choose a photo under 10 MB.');
    reviewKind = $('kind').value;
    const result = await api('/api/analyze', { kind: reviewKind, image: await readPhoto(file) });
    $('category').value = result.category || '';
    $('summary').value = result.summary || '';
    $('actions').value = (result.actions || []).map(action => `${action.due_date || ''} | ${action.description || ''}`).join('\n');
    $('meter-fields').hidden = reviewKind !== 'meter';
    $('meter-type').value = ['electricity', 'gas', 'water', 'heat', 'other'].includes(result.meter?.type) ? result.meter.type : 'other';
    $('meter-value').value = result.meter?.value ?? '';
    $('meter-unit').value = result.meter?.unit || '';
    $('review').hidden = false;
    message('Review and correct the results below.');
  } catch (error) { message(error.message); }
  finally { button.disabled = false; }
});

$('review').addEventListener('submit', async event => {
  event.preventDefault();
  const button = event.submitter;
  button.disabled = true;
  try {
    const actions = $('actions').value.split('\n').filter(line => line.trim()).map(line => {
      const separator = line.indexOf('|');
      if (separator < 0) return { due_date: '', description: line.trim() };
      return { due_date: line.slice(0, separator).trim(), description: line.slice(separator + 1).trim() };
    });
    await api('/api/records', {
      kind: reviewKind, category: $('category').value, summary: $('summary').value, actions,
      meter: reviewKind === 'meter' ? { type: $('meter-type').value, value: $('meter-value').value, unit: $('meter-unit').value } : null
    });
    $('review').hidden = true;
    $('capture').reset();
    message('Record saved. Sync it to Home Assistant below.');
    await loadRecords();
  } catch (error) { message(error.message); }
  finally { button.disabled = false; }
});

function addText(parent, tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  parent.append(element);
  return element;
}

async function loadRecords() {
  const records = await api('/api/records');
  $('records').replaceChildren();
  if (!records.length) addText($('records'), 'p', 'No records yet.');
  for (const record of records) {
    const card = document.createElement('article');
    addText(card, 'h3', `${record.category} · ${record.kind}`);
    addText(card, 'p', record.summary);
    if (record.meter) addText(card, 'p', `Reading: ${record.meter.value} ${record.meter.unit} (${record.meter.type})`);
    if (record.actions.length) {
      const list = document.createElement('ul');
      record.actions.forEach((action, index) => addText(list, 'li', `${action.due_date || 'No date'}: ${action.description}${record.syncedActions.includes(index) ? ' (synced)' : ''}`));
      card.append(list);
    }
    const button = addText(card, 'button', record.meterSynced ? 'Sync / retry remaining actions' : 'Sync to Home Assistant');
    button.addEventListener('click', async () => {
      button.disabled = true;
      try {
        await api(`/api/records/${record.id}/sync`, {});
        message('Sync complete.');
      } catch (error) { message(`Sync incomplete: ${error.message}`); }
      finally {
        button.disabled = false;
        try { await loadRecords(); } catch (error) { message(error.message); }
      }
    });
    $('records').append(card);
  }
}

loadRecords().catch(error => message(error.message));
