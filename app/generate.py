"""Generate drafts from a saved form via the real proof engine functions.

The orchestration mirrors the engine CLI: validate every template before
writing, refuse partial output, keep revisions and the history consistent.
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import adapter, draft  # noqa: E402
from app.engine_loader import engine  # noqa: E402


def run(data_path, catalog_path, output, label=None):
    try:
        form = draft.load(data_path)
        tramite = form.get('tramite', 'adjudicacion')
    except ValueError as error:
        print(f'error: {error}', file=sys.stderr)
        return 1
    if tramite not in ('adjudicacion', 'escrituracion'):
        print(f'error: trámite desconocido: {tramite}', file=sys.stderr)
        return 1
    try:
        values, bare_names, acta_entry = adapter.build(tramite, form)
    except ValueError as error:
        print(f'error: {error}', file=sys.stderr)
        return 1

    case = form['B']
    label_text = label or f'BORRADOR — {case}'
    optional = {} if form.get('AC') == 'Sí' else {
        'informe': 'CONFOR_FS', 'resolucion': 'CONFOR_PFO_RESOL'}
    contract_de_el = form.get('V') == 'Masculino'

    drafts, report = {}, []
    digest = hashlib.sha256()
    try:
        kinds = engine.templates(Path(catalog_path), tramite)
    except engine.ProofError as error:
        print(f'error: {error}', file=sys.stderr)
        return 1
    for kind, path in sorted(kinds.items()):
        variants = values
        if kind == 'notificacion':  # An independent honorific precedes the bare names.
            variants = dict(values, ADJ_NyA=bare_names)
        try:
            template_bytes, rendered = engine.render(
                path, kind, variants, acta_entry, optional.get(kind),
                contract_de_el=contract_de_el, label_text=label_text)
        except engine.ProofError as error:
            report.append(f'error: {kind}: {error}')
        else:
            drafts[f'{kind}.odt'] = rendered
            digest.update(template_bytes)
            report.append(f'ok: {kind}')
    if len(drafts) != len(report):
        print(*report, sep='\n', file=sys.stderr)
        return 1

    acta = drafts.pop(engine.ACTA) if tramite == 'adjudicacion' else None
    plantillas = digest.hexdigest()
    output = Path(output).absolute()
    try:
        number, old_acta, old_history = engine.next_revision(
            output, case, acta, drafts, plantillas)
        folder = output / engine.revision_name(number)
        output.mkdir(exist_ok=True)
        folder.mkdir()
        for name, raw in drafts.items():
            with (folder / name).open('xb') as file:
                file.write(raw)
        pending = [(engine.HISTORY, old_history, engine.history_record(case, plantillas, acta))]
        if acta is not None:
            pending.insert(0, (engine.ACTA, old_acta, acta))
        for name, old, raw in pending:
            if old != raw:
                with (output / name).open('xb' if old is None else 'wb') as file:
                    file.write(raw)
    except (engine.ProofError, OSError) as error:
        print(f'error: {error if isinstance(error, engine.ProofError) else "no se pudo usar la carpeta de salida"}',
              file=sys.stderr)
        return 1
    print(*report, sep='\n')
    summary = f'{label_text}\nRevisión: {folder}\n'
    if acta is not None:
        summary += f'Acta: {output / engine.ACTA}\n'
    print(summary + f'Historial: {output / engine.HISTORY}')
    return 0


def parse(argv):
    parser = argparse.ArgumentParser(description='Genera borradores desde un formulario guardado.')
    parser.add_argument('--data', required=True, type=Path, help='Borrador JSON del formulario.')
    parser.add_argument('--catalog', required=True, type=Path, help='Catálogo de plantillas locales.')
    parser.add_argument('--output', required=True, type=Path, help='Carpeta de salida del expediente.')
    parser.add_argument('--label', default=None, help='Rótulo de borrador; por defecto BORRADOR — expediente.')
    return parser.parse_args(argv)


def main_for_tests(argv):
    args = parse(argv)
    return run(args.data, args.catalog, args.output, args.label)


def main():
    sys.exit(main_for_tests(sys.argv[1:]))


if __name__ == '__main__':
    main()
