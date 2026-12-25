"""Canonical single-sheet XLSX export and independent saved-file reconciliation."""
from copy import copy
import os
from pathlib import Path
import re
import tempfile
from .common import digest, require
from .ledger import COLUMNS, validate


def cell_style(cell):
    return {key: copy(getattr(cell, key)) for key in
            ('font', 'fill', 'border', 'alignment', 'number_format', 'protection')}


def reference_layout(template, metadata):
    """Copy only layout, never the sample values, comments, links or formulas."""
    import openpyxl
    require(template is not None, 'ASCF requires --template')
    fingerprint = metadata.get('template_sha256')
    require(digest(template) == fingerprint, 'Reference template fingerprint mismatch')
    book = openpyxl.load_workbook(template, keep_links=False)
    try:
        sheet = book.active
        require(book.sheetnames == ['STRM Mapping'] and sheet.max_column == 10
                and [c.value for c in sheet[1]] == COLUMNS, 'Expected one ten-column STRM Mapping template')
        require(not sheet.merged_cells.ranges and not sheet.conditional_formatting and not sheet.tables
                and not sheet.sheet_format.zeroHeight, 'Unsupported template layout')
        require(all(not d.hidden for d in [*sheet.column_dimensions.values(), *sheet.row_dimensions.values()]),
                'Hidden template dimensions')
        styles = [[cell_style(c) for c in row] for row in sheet.iter_rows(max_row=max(2, sheet.max_row))]
        for row in styles:
            for style in row:
                require(style['number_format'] in ('General', '@', '0'), 'Unsupported template number format')
        require(digest(template) == fingerprint, 'Template changed during import')
        return {'styles': styles,
                'widths': {key: (d.min, d.max, d.width) for key, d in sheet.column_dimensions.items()},
                'defaults': {k: getattr(sheet.sheet_format, k) for k in
                             ('baseColWidth', 'defaultColWidth', 'defaultRowHeight', 'customHeight')},
                'heights': [sheet.row_dimensions[i].height for i in range(1, len(styles) + 1)],
                'rtl': sheet.sheet_view.rightToLeft, 'freeze': sheet.freeze_panes,
                'grid': sheet.sheet_view.showGridLines, 'theme': book.loaded_theme}
    finally:
        book.close()


def apply_layout(ws, layout, *, verify=False):
    def apply(obj, name, value):
        if verify:
            require(getattr(obj, name) == value, 'Template mismatch: ' + name)
        else:
            setattr(obj, name, value)

    if verify:
        require(set(ws.column_dimensions) == set(layout['widths']), 'Template columns differ')
    if layout['theme'] is not None:
        apply(ws.parent, 'loaded_theme', layout['theme'])
    apply(ws.sheet_view, 'rightToLeft', layout['rtl'])
    apply(ws.sheet_view, 'showGridLines', layout['grid'])
    apply(ws, 'freeze_panes', layout['freeze'])
    for key, value in layout['defaults'].items():
        apply(ws.sheet_format, key, value)
    for key, (start, end, width) in layout['widths'].items():
        dimension = ws.column_dimensions[key]
        apply(dimension, 'min', start)
        apply(dimension, 'max', end)
        apply(dimension, 'width', width)
    for i, row in enumerate(ws.rows):
        index = min(i, len(layout['styles']) - 1)
        apply(ws.row_dimensions[i + 1], 'height', layout['heights'][index])
        for cell, style in zip(row, layout['styles'][index], strict=True):
            for name, value in style.items():
                apply(cell, name, value)


def verify_workbook(filename, expected_rows, layout=None):
    import openpyxl
    wb = openpyxl.load_workbook(filename, read_only=False, data_only=False, keep_links=False)
    try:
        require(wb.sheetnames == ['STRM Mapping'], 'Workbook must contain exactly one STRM Mapping sheet')
        ws = wb.active
        require(ws.sheet_state == 'visible' and not ws.merged_cells.ranges, 'Hidden/merged output is not supported')
        require(ws.max_column == 10 and ws.max_row == len(expected_rows) + 1, 'Workbook dimensions differ from canonical output')
        require(not ws.sheet_format.zeroHeight, 'Default row visibility is hidden')
        for dimension in ws.column_dimensions.values():
            if (dimension.min or 1) <= 10:
                require(not dimension.hidden and (dimension.width is None or dimension.width > 0), 'Hidden or zero-width output column')
        for rowno in range(1, len(expected_rows) + 2):
            dimension = ws.row_dimensions[rowno]
            require(not dimension.hidden and (dimension.height is None or dimension.height > 0), 'Hidden or zero-height output row')
        require([cell.value for cell in ws[1]] == COLUMNS, 'Workbook column names/order differ')
        require(len(ws.conditional_formatting) == 0, 'Conditional formatting can obscure canonical output')
        if layout:
            apply_layout(ws, layout, verify=True)
        else:
            for cell in ws[1]:
                require(cell.font.color is not None and cell.font.color.type == 'rgb'
                        and cell.font.color.rgb[-6:].upper() == 'FFFFFF'
                        and cell.fill.fgColor.type == 'rgb' and cell.fill.fgColor.rgb[-6:].upper() == '173B53',
                        'Header style differs from readable canonical style')
        for rowno, expected in enumerate(expected_rows, 2):
            for colno, name in enumerate(COLUMNS, 1):
                cell = ws.cell(rowno, colno)
                value = cell.value
                require(cell.data_type != 'f' and cell.hyperlink is None, 'Formula/hyperlink in literal mapping data')
                if not layout:
                    require(cell.font.color is not None and cell.font.color.type == 'rgb'
                            and cell.font.color.rgb[-6:].upper() == '172F42', 'Output text color differs from readable canonical style')
                    require(cell.number_format == ('0' if name == 'Strength of Relationship' else 'General'),
                            'Cell display format differs from canonical output')
                target = expected[name]
                if target == '':
                    require(value in (None, ''), 'Nonblank no-match cell: ' + name)
                else:
                    require(type(value) is not bool and value == target, 'Saved cell differs at ' + cell.coordinate)
                    if name == 'Strength of Relationship':
                        require(type(value) in (int, float), 'Strength must be numeric')
                    else:
                        require(isinstance(value, str), 'Text/ID cell was coerced: ' + cell.coordinate)
        return {'status': 'SAVED_XLSX_VERIFIED', 'sheets': 1, 'columns': 10, 'rows': len(expected_rows),
                'formulas': 0, 'source_values_preserved': True}
    finally:
        wb.close()


def build_workbook(doc, catalog, inventory, filename, catalog_hash, inventory_hash, template=None, persian_xlsx=None):
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    result, rows = validate(doc, catalog, inventory, catalog_hash, inventory_hash, persian_xlsx)
    require(result['status'] == 'READY_FOR_EXPORT', 'Ledger blocked: ' + '; '.join(result['errors']))
    target = Path(filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    require(target.suffix.lower() == '.xlsx', 'Output must be .xlsx')
    layout = reference_layout(template, doc['metadata']) if persian_xlsx else None
    if persian_xlsx:
        require(Path(persian_xlsx).resolve() != target.resolve(), 'Output must not replace Persian source')
    if template:
        require(Path(template).resolve() != target.resolve(), 'Output must not overwrite its source template')
    if template and not layout:
        wb = openpyxl.load_workbook(template, keep_links=False)
        ws = wb.active
        require([ws.cell(1, i).value for i in range(1, 11)] == COLUMNS, 'Template must have the canonical ten headers on row 1')
        require(ws.max_column == 10 and not ws.merged_cells.ranges, 'Template must be ten unmerged columns')
        for other in list(wb.worksheets):
            if other is not ws:
                wb.remove(other)
        ws.delete_rows(2, ws.max_row)
        for table in list(ws.tables):
            del ws.tables[table]
        ws.title = 'STRM Mapping'
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'STRM Mapping'
    temporary = None
    try:
        from openpyxl.formatting.formatting import ConditionalFormattingList
        ws.conditional_formatting = ConditionalFormattingList()
        ws.sheet_format.zeroHeight = False
        for dimension in ws.row_dimensions.values():
            dimension.hidden = False
            dimension.collapsed = False
            dimension.outlineLevel = 0
        for dimension in ws.column_dimensions.values():
            dimension.hidden = False
            dimension.collapsed = False
            dimension.outlineLevel = 0
        ws.sheet_view.rightToLeft = True
        if not layout:
            ws.freeze_panes = 'A2'
        ws.sheet_view.showGridLines = False
        ws.print_title_rows = '1:1'
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.paperSize = ws.PAPERSIZE_A3
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.row_dimensions[1].height = 34
        widths = [17, 29, 64, 18, 22, 36, 17, 76, 20, 78]
        for i, name in enumerate(COLUMNS, 1):
            cell = ws.cell(1, i, name)
            cell.font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='173B53')
            cell.alignment = Alignment(wrap_text=True, vertical='center')
            if not layout:
                ws.column_dimensions[get_column_letter(i)].width = widths[i-1]
        for rowno, record in enumerate(rows, 2):
            maximum = 1
            for colno, name in enumerate(COLUMNS, 1):
                value = record[name]
                cell = ws.cell(rowno, colno)
                if isinstance(value, str):
                    require(len(value) <= 32767, 'Excel text length exceeded; no silent truncation: ' + name)
                    cell.value = value
                    # Strings beginning '=', '+', '-' or '@' remain literal, not executable formulas.
                    cell.data_type = 's'
                else:
                    cell.value = value
                if layout:
                    continue
                cell.font = Font(name='Calibri', size=11, color='172F42')
                cell.fill = PatternFill('solid', fgColor='F1F5F8' if rowno % 2 == 0 else 'FFFFFF')
                rtl = isinstance(value, str) and bool(re.search('[\u0600-\u06ff]', value))
                cell.alignment = Alignment(wrap_text=True, vertical='top', horizontal='right' if rtl else 'left', readingOrder=2 if rtl else 1)
                cell.border = Border(bottom=Side(style='hair', color='D1DCE3'))
                cell.number_format = '0' if name == 'Strength of Relationship' else 'General'
                maximum = max(maximum, len(str(value)) // max(1, widths[colno-1] - 2) + str(value).count('\n') + 1)
            ws.row_dimensions[rowno].height = min(210, max(54, 15 * maximum))
        if layout:
            apply_layout(ws, layout)
        from openpyxl.worksheet.filters import AutoFilter
        ws.auto_filter = AutoFilter(ref='A1:J' + str(len(rows) + 1))
        ws.sheet_properties.filterMode = False
        ws.print_options.horizontalCentered = True
        ws.print_area = 'A1:J' + str(len(rows) + 1)
        wb.properties.creator = 'SCF Mapping Toolkit'
        wb.properties.title = 'STRM Mapping'
        wb.properties.description = 'Version-pinned mapping output; independent review attestations are retained in the separate ledger.'
        handle, temporary = tempfile.mkstemp(suffix='.xlsx', dir=target.parent)
        os.close(handle)
        wb.save(temporary)
        verification = verify_workbook(temporary, rows, layout)
        os.replace(temporary, target)
        temporary = None
        return verification
    finally:
        wb.close()
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
