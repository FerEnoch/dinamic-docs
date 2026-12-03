"""Local drafts: save and reopen the form as JSON, without any network."""
import json
from pathlib import Path

from app import form_schema

DRAFT_KEYS = set(form_schema.COLUMNS) | {'tramite'}


def save(path, form):
    """Write the draft to disk. The form may be incomplete: no validation here."""
    if not isinstance(form, dict):
        raise ValueError('el borrador debe ser un objeto con las columnas del formulario')
    unknown = set(form) - DRAFT_KEYS
    if unknown:
        raise ValueError(f'columnas desconocidas: {", ".join(sorted(unknown))}')
    tramite = form.get('tramite')
    if tramite is not None and tramite not in form_schema.TRAMITES:
        raise ValueError(f'trámite desconocido: {tramite}')
    if any(not isinstance(form[key], str) for key in form if key != 'tramite'):
        raise ValueError('los valores del borrador deben ser texto')
    Path(path).write_text(json.dumps(form, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load(path):
    """Read a draft saved by save()."""
    try:
        form = json.loads(Path(path).read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        raise ValueError('el archivo no es un borrador válido') from None
    if not isinstance(form, dict) or set(form) - DRAFT_KEYS:
        raise ValueError('el archivo no es un borrador de este formulario')
    if 'tramite' in form and form['tramite'] not in form_schema.TRAMITES:
        raise ValueError(f'trámite desconocido: {form["tramite"]}')
    loaded = {column: str(form.get(column, '')) for column in form_schema.COLUMNS}
    if 'tramite' in form:
        loaded['tramite'] = form['tramite']
    return loaded
