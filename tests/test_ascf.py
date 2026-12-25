"""Synthetic layout tests, not a real 2026.4 import or a semantic pilot."""
import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/scf-mapping-translation/scripts'))
from scf_toolkit.catalog import extract
from scf_toolkit.cli import main
from scf_toolkit.common import DataError, digest, load, write_json
from scf_toolkit.ledger import COLUMNS, validate
from scf_toolkit.workbook import build_workbook, reference_layout

EXAMPLE = ROOT / 'examples/synthetic'


class PhaseOne(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.fa = self.root / 'fa.xlsx'
        self.template = self.root / 'reference.xlsx'
        self.en = self.root / 'en.xlsx'
        self.catalog_path = self.root / 'catalog.json'
        self.inventory_path = self.root / 'inventory.json'
        self.inventory = load(EXAMPLE / 'inventory.json')
        self.doc = load(EXAMPLE / 'ledger.json')
        self.meta = self.doc['metadata']
        self.meta['profile']['extension'] = 'ASCF'
        self.mapping = self.doc['mappings'][0]
        self.mapping.update(decision_reason='نمونهٔ ساختگی برای آزمون ثبت رویداد.',
                            weak_reason='نمونهٔ آزمون امتیاز پایین، نه ارزیابی واقعی.')
        self.doc['no_matches'][0]['reason'] = 'در نمونهٔ ساختگی شرط نگهداری ۹۰ روزه وجود ندارد.'
        self.doc['coverage_reviews'][0]['minimality_reason'] = 'برای این تکلیف یک کنترل کافی است.'
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = 'SCF 2026.4'
        sheet.append(['SCF #', 'SCF Control', 'Control Description'])
        ao = book.create_sheet('Assessment Objectives 2026.4')
        ao.append(['SCF #', 'AO #', 'Assessment Objective'])
        for c in load(EXAMPLE / 'catalog.json')['controls']:
            sheet.append([c['id'], c['title'], c['description']])
            for objective in c['assessment_objectives']:
                ao.append([c['id'], objective['id'], objective['text']])
        book.save(self.en)
        book.remove(ao)
        titles = ['ثبت و حفاظت رویدادها', 'پایش', 'دسترسی فیزیکی']
        descriptions = ['رویدادهای امنیتی را ثبت و از یکپارچگی آن‌ها محافظت کنید.',
                        'رویدادهای امنیتی ثبت‌شده را تحلیل کنید.', 'ورود فیزیکی را محدود کنید.']
        for i, (title, description) in enumerate(zip(titles, descriptions), 2):
            sheet.cell(i, 2).value = title
            sheet.cell(i, 3).value = description
        book.save(self.fa)
        book.close()
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = 'STRM Mapping'
        sheet.append(COLUMNS)
        sheet.append(['sample'] * 10)
        sheet.sheet_format.defaultRowHeight = 24
        sheet.sheet_format.defaultColWidth = 21
        sheet.column_dimensions.group('B', 'D', hidden=False)
        sheet.column_dimensions['B'].width = 45
        sheet.column_dimensions['H'].width = 65
        sheet['H2'].font = openpyxl.styles.Font(bold=True)
        sheet['C2'].alignment = openpyxl.styles.Alignment(wrap_text=True)
        sheet.row_dimensions[2].height = 64
        sheet.freeze_panes = 'A2'
        sheet.sheet_view.rightToLeft = True
        book.save(self.template)
        book.close()
        self.catalog = extract(self.en, '2026.4', self.catalog_path)
        write_json(self.inventory_path, self.inventory)
        self.meta.update(scf_version='2026.4', catalog_sha256=digest(self.catalog_path),
                         inventory_sha256=digest(self.inventory_path), persian_sha256=digest(self.fa),
                         template_sha256=digest(self.template), display_review=copy.deepcopy(self.mapping['semantic_review']))

    def check(self):
        return validate(self.doc, self.catalog, self.inventory, digest(self.catalog_path),
                        digest(self.inventory_path), self.fa)

    def blocked(self, message):
        result, rows = self.check()
        self.assertEqual(rows, [])
        self.assertIn(message, result['errors'][0])

    def strength(self, value):
        self.mapping['score'] = self.doc['search_reviews'][0]['candidates'][0]['score'] = value

    def test_version_and_exact_english_evidence(self):
        self.assertEqual(self.catalog['counts']['assessment_objectives'], 4)
        with self.assertRaises(DataError):
            extract(self.en, '2026.2', self.catalog_path)
        self.mapping['selection_review']['selected_evidence'][0]['quote'] = 'رویدادهای امنیتی'
        self.blocked('AO evidence')

    def test_unknown_id(self):
        self.mapping['scf_id'] = ''
        self.blocked('Unknown obligation/control')

    def test_frozen_display_and_version(self):
        self.meta['persian_sha256'] = '0' * 64
        self.blocked('fingerprint')
        self.meta['persian_sha256'] = digest(self.fa)
        self.meta['display_review']['status'] = 'PENDING'
        self.blocked('not approved')

    def test_duplicate_mismatched_or_missing_persian_controls(self):
        book = openpyxl.load_workbook(self.fa)
        sheet = book.active
        sheet.title = 'SCF 2026.2'
        for change, error in [('version', 'versioned'), ('duplicate', 'duplicate'), ('missing', 'Missing Persian')]:
            with self.subTest(change=change):
                if change == 'duplicate':
                    sheet.title = 'SCF 2026.4'
                    sheet['A2'] = sheet['A3'].value
                if change == 'missing':
                    sheet.delete_rows(2)
                book.save(self.fa)
                self.meta['persian_sha256'] = digest(self.fa)
                self.blocked(error)
        book.close()

    def test_documented_weak_relationships_only(self):
        for value in (1, '2.0', 3, 4, 5, 10):
            self.strength(value)
            report, rows = self.check()
            self.assertEqual(report['status'], 'READY_FOR_EXPORT', report)
            self.assertEqual(rows[0][COLUMNS[8]], float(value))
            self.assertEqual('رابطهٔ ضعیف' in rows[0]['Notes'], float(value) < 5)
        for invalid in (0, 11, 1.5, True):
            self.strength(invalid)
            self.assertEqual(self.check()[0]['status'], 'NOT_FINAL')
        self.strength(2)
        del self.mapping['weak_reason']
        self.blocked('weak relationship')
        del self.meta['profile']['extension']
        self.assertEqual(validate(self.doc, self.catalog, self.inventory)[0]['status'], 'NOT_FINAL')

    def test_no_match_cannot_hide_score_or_control(self):
        gap = self.doc['no_matches'][0]
        for field, value in [('score', 0), ('score', 1), ('scf_id', self.mapping['scf_id'])]:
            gap[field] = value
            self.blocked('No-match must')
            del gap[field]

    def test_evidence_and_partial_coverage(self):
        del self.mapping['relationship']
        self.blocked('relationship label')
        self.mapping['relationship'] = 'Intersects With'
        self.blocked('differences')
        self.mapping['fde_only_clauses'] = 'نمونه'
        self.blocked('residual gap')
        coverage = self.doc['coverage_reviews'][0]
        coverage['residual_clauses'] = ['بخش پوشش‌نیافته']
        self.assertIn('شکاف پوشش: بخش پوشش‌نیافته', self.check()[1][0]['Notes'])
        del coverage['minimality_reason']
        self.blocked('necessary')

    def test_preamble_is_not_an_obligation(self):
        preamble = self.inventory['requirements'][0]['preamble_exact']
        self.doc['obligations'][1].update(text_exact=preamble, source_fragments=[preamble])
        self.blocked('Preamble cannot consume')
        self.doc['obligations'][1].update(text_exact=preamble + ' ', source_fragments=[preamble + ' '])
        self.blocked('Preamble cannot consume')
        parent = self.inventory['requirements'][0]
        repeated = 'نگهداری کند.'
        parent['preamble_exact'] = repeated + ' ' + preamble
        parent['text_exact'] = repeated + ' ' + parent['text_exact']
        for ob in self.doc['obligations']:
            ob['applicable_parent_context'] = parent['preamble_exact']
        self.doc['obligations'][1].update(description_mode='composite', composite_rationale='آزمون',
                                          text_exact=repeated, source_fragments=[repeated, preamble])
        write_json(self.inventory_path, self.inventory)
        self.meta['inventory_sha256'] = digest(self.inventory_path)
        self.blocked('Preamble cannot consume')
        self.doc['obligations'][1].update(description_mode='verbatim_excerpt', source_fragments=[repeated])
        write_json(self.inventory_path, self.inventory)
        self.meta['inventory_sha256'] = digest(self.inventory_path)
        self.assertEqual(self.check()[0]['status'], 'READY_FOR_EXPORT')

    def test_persian_notes(self):
        self.mapping['decision_reason'] = 'English only'
        self.blocked('Persian decision')

    def cli(self, *args, success=True):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(list(map(str, args)))
        self.assertEqual(code, 0 if success else 1, output.getvalue())
        return json.loads(output.getvalue())

    def test_round_trip_and_template(self):
        self.strength(3)
        ledger, output = self.root / 'ledger.json', self.root / 'output.xlsx'
        write_json(ledger, self.doc)
        inputs = ['--catalog', self.catalog_path, '--inventory', self.inventory_path, '--ledger', ledger,
                  '--persian-xlsx', self.fa]
        self.cli('build-xlsx', *inputs, '--out', output, success=False)
        inputs.extend(['--template', self.template])
        self.cli('build-xlsx', *inputs, '--out', output)
        self.cli('check-xlsx', *inputs, '--xlsx', output)
        wb = openpyxl.load_workbook(output)
        sheet = wb.active
        self.assertEqual((sheet.max_column, sheet.max_row), (10, 3))
        self.assertEqual([c.value for c in sheet[1]], COLUMNS)
        for row in (2, 3):
            self.assertEqual(sheet.cell(row, 1).value, self.inventory['requirements'][0]['fde_id'])
            self.assertEqual(sheet.cell(row, 3).value, self.inventory['requirements'][0]['text_exact'])
            self.assertTrue(sheet.cell(row, 8).font.bold)
        self.assertEqual(sheet['I2'].value, 3)
        self.assertEqual(sheet['E3'].value, 'No Relationship')
        self.assertIsNone(sheet['I3'].value)
        self.assertTrue(sheet['H2'].value.startswith('رویدادهای امنیتی'))
        self.assertEqual(sheet.sheet_format.defaultRowHeight, 24)
        self.assertEqual(sheet.sheet_format.defaultColWidth, 21)
        self.assertEqual(sheet.column_dimensions['B'].max, 4)
        self.assertEqual(sheet.column_dimensions['B'].width, 45)
        self.assertEqual(sheet.column_dimensions['H'].width, 65)
        sheet.column_dimensions['H'].width = 30
        wb.save(output)
        wb.close()
        self.cli('check-xlsx', *inputs, '--xlsx', output, success=False)

    def test_separate_row_per_control(self):
        second = copy.deepcopy(self.mapping)
        control = self.catalog['controls'][1]
        second['scf_id'] = control['id']
        second['selection_review']['selected_evidence'] = [{'quote': control['description']}]
        second['selection_review']['alternatives'] = []
        self.doc['mappings'].append(second)
        self.doc['coverage_reviews'][0]['covered_by'].append(control['id'])
        self.doc['search_reviews'][0]['candidates'][1].update(score=second['score'], disposition='ACCEPTED')
        report, rows = self.check()
        self.assertFalse(report['semantic_correctness_verified_by_code'])
        self.assertEqual([row['SCF #'] for row in rows], [self.mapping['scf_id'], control['id'], ''])
        self.assertEqual({row['FDE Description'] for row in rows}, {self.inventory['requirements'][0]['text_exact']})

    def test_block_unreviewed_alternatives(self):
        self.doc['search_reviews'][0]['candidates'].pop(1)
        self.blocked('Competing control missing')

    def test_reject_changed_or_reordered_template(self):
        book = openpyxl.load_workbook(self.template)
        book.active['A1'], book.active['B1'] = COLUMNS[1], COLUMNS[0]
        book.save(self.template)
        book.close()
        with self.assertRaisesRegex(DataError, 'fingerprint'):
            reference_layout(self.template, self.meta)
        self.meta['template_sha256'] = digest(self.template)
        with self.assertRaisesRegex(DataError, 'ten-column'):
            reference_layout(self.template, self.meta)

    def test_protect_source_workbook(self):
        before = digest(self.fa)
        with self.assertRaisesRegex(DataError, 'replace Persian'):
            build_workbook(self.doc, self.catalog, self.inventory, self.fa, digest(self.catalog_path),
                           digest(self.inventory_path), self.template, self.fa)
        self.assertEqual(before, digest(self.fa))

    def test_checkpoint_resume_and_failed_batch(self):
        second = copy.deepcopy(self.doc)
        parent = copy.deepcopy(self.inventory['requirements'][0])
        parent['fde_id'] = '۲'
        self.inventory['requirements'].append(parent)
        write_json(self.inventory_path, self.inventory)
        self.meta['inventory_sha256'] = digest(self.inventory_path)
        second['metadata'] = self.meta
        for ob in second['obligations']:
            ob['fde_id'] = parent['fde_id']
            ob['id'] += '-۲'
        for key in ('search_reviews', 'mappings', 'no_matches', 'coverage_reviews'):
            for entry in second[key]:
                entry['obligation_id'] += '-۲'
        state, batch = self.root / 'state.json', self.root / 'batch.json'
        args = ['--catalog', self.catalog_path, '--inventory', self.inventory_path, '--persian-xlsx', self.fa]
        progress = ['checkpoint', *args, '--state', state, '--template', self.template]
        self.assertEqual(self.cli(*progress)['completed'], 0)
        write_json(batch, second)
        self.cli(*progress, '--ledger', batch, success=False)
        self.assertFalse(state.exists())
        write_json(batch, self.doc)
        self.cli(*progress, '--ledger', batch)
        before = digest(state)
        original = self.template.read_bytes()
        self.template.write_bytes(original + b' ')
        self.cli(*progress, success=False)
        self.template.write_bytes(original)
        self.cli(*progress[:-2], success=False)
        self.assertEqual(self.cli(*progress)['next']['fde_id'], '۲')
        self.cli('validate', *args, '--ledger', state, success=False)
        self.cli(*progress, '--ledger', batch, success=False)
        self.assertEqual(digest(state), before)
        write_json(batch, second)
        self.assertEqual(self.cli(*progress, '--ledger', batch)['status'], 'COMPLETE')
        self.cli('validate', *args, '--ledger', state)
        self.inventory_path.write_bytes(self.inventory_path.read_bytes() + b' ')
        self.cli(*progress, success=False)
