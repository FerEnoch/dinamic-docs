"""Adapter tests: v1 form columns -> engine marker values (synthetic data only)."""
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'proof'))
import run_adjudicacion as engine  # noqa: E402

import importlib.util  # noqa: E402
import subprocess  # noqa: E402
spec = importlib.util.spec_from_file_location('proof_helpers', ROOT / 'proof/test_adjudicacion.py')
proof_helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proof_helpers)

sys.path.insert(0, str(ROOT))
from app import adapter, draft, form_schema, generate  # noqa: E402


def synthetic_form(**overrides):
    """The engine fixture expressed as v1 form columns (synthetic values)."""
    form = {
        'tramite': 'adjudicacion',
        'B': 'DEMO-ADJ-0001 (NI)',
        'C': 'Regularización dominial Lote DEMO-999, Manzana FICCIÓN-EJEMPLO FICTICIA Luna.-',
        'E': 'no se registran antecedentes de adjudicación',
        'F': 'DEMO-02',
        'G': 'DEMO-03',
        'H': 'la Sra. ANTERIOR, Ficticia, L.C. N° FIC-000',
        'I': 'abonado ficticio',
        'J': '', 'K': '', 'AQ': '', 'AR': '',
        'L': 'Barrio Imaginario',
        'M': 'lote Nº DEMO-999 de la manzana Nº FICCIÓN',
        'N': 'PL-FIC-000',
        'O': 'mensura ficticia',
        'P': 'PAD-FIC-000',
        'Q': 'PART-FIC-000',
        'R': '$ 999 (simulado)',
        'S': 'DOM-FIC-000',
        'T': 'DEMO-07 y DEMO-08',
        'U': '1',
        'V': 'Femenino',
        'W': 'Ejemplo Ficticia, Luna',
        'X': 'FIC-000',
        'Y': 'FIC-C000',
        'Z': 'Modelo',
        'AA': 'soltera',
        'AB': 'Sí',
        'AC': 'Sí',
        'AD': '1',
        'AE': 'el Sr. SIMULADO, Eco, D.N.I. N° FIC-001',
        'AF': 'DEMO-04',
        'AG': '01/01/2099 (simulada)',
        'AH': 'DEMO-05',
        'AI': 'DEMO-12',
        'AJ': 'DEMO-13',
        'AK': 'DEMO-11',
        'AL': 'DEMO-10',
        'AM': 'DEMO-14',
        'AN': 'DEMO-06',
        'AO': 'DEMO-09',
        'AP': 'AF',
    }
    form.update(overrides)
    return form


def esc_form(**overrides):
    form = synthetic_form(
        tramite='escrituracion',
        B='DEMO-ESC-0001 (NI)',
        C='Regularización dominial Lote DEMO-999, Mz. FICCIÓN.-',
        E='se encuentra adjudicado por la Municipalidad de Santa Fe mediante resolución ficticia',
        H='la Sra. ANTERIOR, Ficticia, L.C. N° FIC-000',
    )
    form.update(overrides)
    return form


class AdapterParityTest(unittest.TestCase):
    """The adapter must reproduce the validated engine fixture for the synthetic form."""

    # The fixture bakes the word «ficticio» into the household clause; production
    # wording must not carry it, so this marker is asserted separately.
    SYNTHETIC_ONLY = {'GRUPO_FLIAR'}

    def assert_parity(self, tramite, form):
        fixture_values, _, fixture_entry = engine.fixture(
            'femenino', int(form['U']), False, tramite, engine.TRAMITE_CASES[tramite])
        values, _, entry = adapter.build(tramite, form)
        keys = set(fixture_values) - self.SYNTHETIC_ONLY
        for key in sorted(keys):
            self.assertEqual(values[key], fixture_values[key], key)
        household = ' junto a su grupo familiar ficticio'
        self.assertEqual(values['GRUPO_FLIAR'],
                         fixture_values['GRUPO_FLIAR'].replace(household, ' junto a su grupo familiar'))
        self.assertEqual(entry, fixture_entry)

    def test_adjudicacion_singular_matches_fixture(self):
        self.assert_parity('adjudicacion', synthetic_form())

    def test_adjudicacion_plural_matches_fixture(self):
        form = synthetic_form(
            U='2', W='Ejemplo Ficticia, Luna y Muestra Ficticia, Alba', X='FIC-000 y FIC-002',
            Y='FIC-C000 y FIC-C002', Z='Modelo y Ensayo', AA='soltera y soltera', AD='2',
            C='Regularización dominial Lote DEMO-999, Manzana FICCIÓN-EJEMPLO FICTICIA-MUESTRA FICTICIA.-')
        self.assert_parity('adjudicacion', form)

    def test_escrituracion_singular_matches_fixture(self):
        self.assert_parity('escrituracion', esc_form())


class AdapterValidationTest(unittest.TestCase):
    def test_missing_required_columns_are_listed(self):
        form = synthetic_form()
        for column in ('B', 'C', 'M', 'U', 'V', 'W', 'AP'):
            broken = dict(form, **{column: '  '})
            with self.assertRaises(ValueError) as ctx:
                adapter.build('adjudicacion', broken)
            self.assertIn(column, str(ctx.exception))

    def test_person_count_must_match_listed_data(self):
        form = synthetic_form(U='2', W='Ejemplo Ficticia, Luna y Muestra Ficticia, Alba',
                              X='FIC-000', Y='FIC-C000', Z='Modelo', AA='soltera')
        with self.assertRaises(ValueError) as ctx:
            adapter.build('adjudicacion', form)
        self.assertIn('X', str(ctx.exception))

    def test_unavailable_columns_reject_values(self):
        form = synthetic_form(J='dato que no aplica')
        with self.assertRaises(ValueError) as ctx:
            adapter.build('adjudicacion', form)
        self.assertIn('J', str(ctx.exception))

    def test_conformidad_no_makes_signer_columns_unavailable(self):
        form = synthetic_form(AC='No', AD='', AE='', AF='')
        for column in ('AD', 'AE', 'AF'):
            broken = dict(form, **{column: 'valor'})
            with self.assertRaises(ValueError) as ctx:
                adapter.build('adjudicacion', broken)
            self.assertIn(column, str(ctx.exception))
        values, _, _ = adapter.build('adjudicacion', form)
        self.assertEqual(values['CONFOR_PFO_RESOL'], '')
        self.assertEqual(values['CONFOR_FS'], '')

    def test_unsupported_person_count(self):
        with self.assertRaises(ValueError):
            adapter.build('adjudicacion', synthetic_form(U='4'))

    def test_schema_matches_prototype_contract(self):
        self.assertEqual(form_schema.REQUIRED, {'B', 'C', 'M', 'U', 'V', 'W', 'AP'})
        self.assertEqual(form_schema.OPTIONS['V'], ['Femenino', 'Masculino'])
        self.assertEqual(form_schema.OPTIONS['AB'], ['Sí', 'No'])
        self.assertEqual(form_schema.OPTIONS['AC'], ['Sí', 'No'])
        self.assertEqual(sorted(form_schema.ALWAYS_OFF), ['AQ', 'AR', 'J', 'K'])
        self.assertEqual(sorted(form_schema.CONDITIONAL_ON_AC), ['AD', 'AE', 'AF'])
        self.assertIn('H', form_schema.NOTES)


class DraftTest(unittest.TestCase):
    def test_roundtrip_keeps_form_unchanged(self):
        form = synthetic_form()
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'borrador.json'
            draft.save(path, form)
            self.assertEqual(draft.load(path), form)

    def test_load_rejects_foreign_json(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'borrador.json'
            path.write_text(json.dumps({'otra': 'cosa'}), encoding='utf-8')
            with self.assertRaises(ValueError):
                draft.load(path)


class EscrituracionDifferentialTest(proof_helpers.AdjudicacionTest):
    """The app path must reproduce the escrituración CLI, clause for clause."""

    @staticmethod
    def content_xml(path):
        import zipfile
        with zipfile.ZipFile(path) as archive:
            return archive.read('content.xml')

    def test_generate_matches_cli_except_household_clause(self):
        self.escrituracion_catalog()
        cli = self.run_proof(flags=('--tramite', 'escrituracion'))
        self.assertEqual((cli.returncode, cli.stderr), (0, ''))
        gen_out = self.root / 'gen'
        form_path = self.root / 'form.json'
        form_path.write_text(json.dumps(esc_form(), ensure_ascii=False), encoding='utf-8')
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'app/generate.py'),
                              '--data', str(form_path), '--catalog', str(self.catalog),
                              '--output', str(gen_out), '--label', engine.draft_label(engine.ESC_CASE)],
                             capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stderr), (0, ''))
        # No acta, no notificación; the history keys differ by the (NI) suffix.
        cli_history = (self.output / 'historial.json').read_bytes()
        gen_history = (gen_out / 'historial.json').read_bytes().replace(
            '"DEMO-ESC-0001 (NI)"'.encode(), '"DEMO-ESC-0001"'.encode())
        self.assertEqual(gen_history, cli_history, 'historial.json')
        self.assertFalse((gen_out / 'acta_consejo.odt').exists(), 'escrituración must not write an acta file')
        self.assertEqual(sorted(p.name for p in (gen_out / 'revision-001').iterdir()),
                         ['appe.odt', 'informe.odt', 'resolucion.odt'])
        self.assertEqual((gen_out / 'revision-001' / 'appe.odt').read_bytes(),
                         (self.output / 'revision-001' / 'appe.odt').read_bytes(), 'appe.odt')
        for name in ('informe.odt', 'resolucion.odt'):
            cli_xml = self.content_xml(self.output / 'revision-001' / name)
            gen_xml = self.content_xml(gen_out / 'revision-001' / name).replace(
                ' junto a su grupo familiar'.encode(), b' junto a su grupo familiar ficticio')
            self.assertEqual(gen_xml, cli_xml, name)


class RegenerationSafetyTest(proof_helpers.AdjudicacionTest):
    """Reruns keep revisions safe and never duplicate the acta entry."""

    def test_rerun_creates_revision_and_keeps_single_acta_entry(self):
        form_path = self.root / 'form.json'
        form_path.write_text(json.dumps(synthetic_form(), ensure_ascii=False), encoding='utf-8')
        out = self.root / 'gen'
        for expected in ('revision-001', 'revision-002'):
            run = subprocess.run([sys.executable, '-B', str(ROOT / 'app/generate.py'),
                                  '--data', str(form_path), '--catalog', str(self.catalog),
                                  '--output', str(out)], capture_output=True, text=True)
            self.assertEqual((run.returncode, run.stderr), (0, ''), expected)
            self.assertIn(f'{out}{__import__("os").sep}{expected}', run.stdout.replace('/', __import__("os").sep))
        first, second = out / 'revision-001', out / 'revision-002'
        for folder in (first, second):
            self.assertEqual(sorted(p.name for p in folder.iterdir()),
                             ['appe.odt', 'informe.odt', 'notificacion.odt', 'resolucion.odt'])
        self.assertEqual((first / 'informe.odt').read_bytes(), (second / 'informe.odt').read_bytes())
        entry_count = '\n'.join(adapter.extract_text(out / 'acta_consejo.odt')).count('Expte:')
        self.assertEqual(entry_count, 1, 'la entrada del acta no debe duplicarse al regenerar')
        history = json.loads((out / 'historial.json').read_text())
        self.assertEqual(list(history), ['DEMO-ADJ-0001 (NI)'])
        self.assertEqual(set(history['DEMO-ADJ-0001 (NI)']), {'estado', 'plantillas', 'acta'})

    def test_acta_changing_data_is_rejected_and_folder_stays_intact(self):
        out = self.root / 'gen'
        form_path = self.root / 'form.json'
        form_path.write_text(json.dumps(synthetic_form(), ensure_ascii=False), encoding='utf-8')
        first = subprocess.run([sys.executable, '-B', str(ROOT / 'app/generate.py'),
                                '--data', str(form_path), '--catalog', str(self.catalog),
                                '--output', str(out)], capture_output=True, text=True)
        self.assertEqual((first.returncode, first.stderr), (0, ''))
        snapshot = {str(p.relative_to(out)): p.read_bytes() for p in out.rglob('*') if p.is_file()}
        changed = synthetic_form(W='Ejemplo Ficticia, Estrella')
        form_path.write_text(json.dumps(changed, ensure_ascii=False), encoding='utf-8')
        second = subprocess.run([sys.executable, '-B', str(ROOT / 'app/generate.py'),
                                 '--data', str(form_path), '--catalog', str(self.catalog),
                                 '--output', str(out)], capture_output=True, text=True)
        self.assertEqual(second.returncode, 1)
        self.assertIn('la salida no es una carpeta de esta prueba', second.stderr)
        self.assertEqual({str(p.relative_to(out)): p.read_bytes() for p in out.rglob('*') if p.is_file()}, snapshot,
                         'la carpeta rechazada debe quedar intacta')


class GenerateDifferentialTest(proof_helpers.AdjudicacionTest):
    """generate.py must reproduce the CLI for the synthetic form, clause for clause."""

    @staticmethod
    def content_xml(path):
        import zipfile
        with zipfile.ZipFile(path) as archive:
            return archive.read('content.xml')

    def test_generate_matches_cli_except_household_clause(self):
        cli = self.run_proof()
        self.assertEqual((cli.returncode, cli.stderr), (0, ''))
        gen_out = self.root / 'gen'
        form_path = self.root / 'form.json'
        form_path.write_text(json.dumps(synthetic_form(), ensure_ascii=False), encoding='utf-8')
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'app/generate.py'),
                               '--data', str(form_path), '--catalog', str(self.catalog),
                               '--output', str(gen_out), '--label', engine.LABEL],
                              capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stderr), (0, ''))
        for name in ('acta_consejo.odt',):
            self.assertEqual((self.output / name).read_bytes(), (gen_out / name).read_bytes(), name)
        # The CLI keys the history by the bare case; production keys it by the full
        # expediente the operator typed (B, including its (NI)/(VS) suffix).
        cli_history = (self.output / 'historial.json').read_bytes()
        gen_history = (gen_out / 'historial.json').read_bytes().replace(
            '"DEMO-ADJ-0001 (NI)"'.encode(), '"DEMO-ADJ-0001"'.encode())
        self.assertEqual(gen_history, cli_history, 'historial.json')
        for name in ('appe.odt', 'notificacion.odt'):
            self.assertEqual((self.output / 'revision-001' / name).read_bytes(),
                             (gen_out / 'revision-001' / name).read_bytes(), name)
        # informe/resolución carry the household clause: compare the XML part,
        # normalizing the one production wording change.
        for name in ('informe.odt', 'resolucion.odt'):
            cli_xml = self.content_xml(self.output / 'revision-001' / name)
            gen_xml = self.content_xml(gen_out / 'revision-001' / name).replace(
                ' junto a su grupo familiar'.encode(), b' junto a su grupo familiar ficticio')
            self.assertEqual(gen_xml, cli_xml, name)
        # The default production label differs from the proof label.
        prod_out = self.root / 'prod'
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'app/generate.py'),
                               '--data', str(form_path), '--catalog', str(self.catalog),
                               '--output', str(prod_out)], capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stderr), (0, ''))
        informe = adapter.extract_text(prod_out / 'revision-001' / 'informe.odt')
        self.assertIn('BORRADOR — DEMO-ADJ-0001 (NI)', informe)
        self.assertNotIn('SINTÉTICO', informe)


if __name__ == '__main__':
    unittest.main()
