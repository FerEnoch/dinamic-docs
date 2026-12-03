const { invoke } = window.__TAURI__.core;
const status = document.getElementById('status');
const generate = document.getElementById('generate');
const folder = document.getElementById('folder');
const writer = document.getElementById('writer');
const save = document.getElementById('save');
const openDraft = document.getElementById('open');
const groups = document.getElementById('field-groups');
const groupLinks = document.getElementById('group-links');

let schema = null;

const control = column => document.getElementById(`field-${column}`);
const valueOf = column => control(column) ? control(column).value.trim() : '';

function currentTramite() {
  return document.querySelector('input[name="tramite"]:checked').value;
}

function unavailable() {
  const blocked = Object.fromEntries(schema.alwaysOff.map(column => [column, true]));
  const conformidad = valueOf('AC') !== 'Sí';
  for (const column of schema.conditionalOnAc) blocked[column] = conformidad;
  return blocked;
}

function updateAvailability() {
  const blocked = unavailable();
  for (const [column, off] of Object.entries(blocked)) {
    const input = control(column);
    if (!input) continue;
    input.disabled = off;
    const note = document.getElementById(`note-${column}`);
    if (note) note.hidden = !off;
  }
}

function inputFor(column) {
  let input;
  if (schema.options[column]) {
    input = document.createElement('select');
    for (const choice of schema.options[column]) {
      const option = document.createElement('option');
      option.value = option.textContent = choice;
      input.append(option);
    }
  } else if (schema.multiline.includes(column)) {
    input = document.createElement('textarea');
  } else {
    input = document.createElement('input');
    input.type = schema.numeric.includes(column) ? 'number' : 'text';
  }
  input.id = `field-${column}`;
  if (schema.required.includes(column)) input.required = true;
  input.addEventListener('change', updateAvailability);
  return input;
}

function renderForm() {
  for (const group of schema.groups) {
    const section = document.createElement('section');
    section.className = 'form-group';
    section.id = `group-${group.id}`;
    const title = document.createElement('h3');
    title.textContent = group.title;
    section.append(title);
    const fields = document.createElement('div');
    fields.className = 'fields';
    for (const column of group.columns) {
      const label = document.createElement('label');
      label.className = schema.wide.includes(column) ? 'field wide' : 'field';
      const caption = document.createElement('span');
      caption.textContent = schema.labels[column];
      label.append(caption);
      if (schema.required.includes(column)) {
        const tag = document.createElement('em');
        tag.textContent = 'Obligatorio';
        label.append(tag);
      }
      const input = inputFor(column);
      if (schema.notes[column]) {
        const note = document.createElement('small');
        note.id = `note-${column}`;
        note.textContent = schema.notes[column];
        note.hidden = true;
        label.append(input, note);
      } else {
        label.append(input);
      }
      fields.append(label);
    }
    section.append(fields);
    groups.append(section);
    const link = document.createElement('button');
    link.type = 'button';
    link.textContent = group.title;
    link.addEventListener('click', () =>
      document.getElementById(`group-${group.id}`).scrollIntoView({ behavior: 'smooth' }));
    const item = document.createElement('li');
    item.append(link);
    groupLinks.append(item);
  }
  updateAvailability();
}

function collectForm() {
  const form = { tramite: currentTramite() };
  for (const column of schema.columns) form[column] = valueOf(column);
  return form;
}

function populate(form) {
  if (form.tramite) {
    const radio = document.querySelector(`input[name="tramite"][value="${form.tramite}"]`);
    if (radio) radio.checked = true;
  }
  for (const column of schema.columns) {
    const input = control(column);
    if (input && form[column] !== undefined) input.value = form[column];
  }
  updateAvailability();
}

async function init() {
  schema = JSON.parse(await invoke('schema'));
  renderForm();
  for (const radio of document.querySelectorAll('input[name="tramite"]')) {
    radio.addEventListener('change', updateAvailability);
  }
  generate.addEventListener('click', async () => {
    generate.disabled = true;
    folder.disabled = writer.disabled = true;
    status.textContent = 'Completá el catálogo y la carpeta de salida…';
    try {
      const result = await invoke('generate_from_form', { form: collectForm() });
      status.textContent = result;
      folder.disabled = writer.disabled = false;
    } catch (error) {
      status.textContent = String(error);
    } finally {
      generate.disabled = false;
    }
  });
  save.addEventListener('click', async () => {
    try {
      const path = await invoke('save_draft', { form: collectForm() });
      status.textContent = `Borrador guardado en ${path}`;
    } catch (error) {
      status.textContent = String(error);
    }
  });
  openDraft.addEventListener('click', async () => {
    try {
      populate(await invoke('load_draft'));
      status.textContent = 'Borrador cargado.';
    } catch (error) {
      status.textContent = String(error);
    }
  });
  for (const [button, command] of [[folder, 'open_folder'], [writer, 'open_writer']]) {
    button.addEventListener('click', async () => {
      try { await invoke(command); } catch (error) { status.textContent = String(error); }
    });
  }
}

init().catch(error => { status.textContent = `No se pudo iniciar: ${error}`; });
