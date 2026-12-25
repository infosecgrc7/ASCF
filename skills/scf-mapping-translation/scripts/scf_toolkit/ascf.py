"""Opt-in ASCF display and structural checks. Never infer translations or relationships."""
import re
from collections import defaultdict

from .catalog import find_header
from .common import digest, require, score, text


def persian(value):
    return text(value) and any(c.isalpha() for c in re.findall(r'[\u0600-\u06ff]', value))


def display_controls(path, metadata, controls):
    import openpyxl

    require(path is not None, 'ASCF requires --persian-xlsx')
    expected = metadata.get('persian_sha256')
    require(digest(path) == expected, 'Persian workbook fingerprint mismatch')
    book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    try:
        sheets = [s for s in book if s.title.strip().casefold() == 'scf ' + metadata['scf_version']]
        require(len(sheets) == 1, 'Missing or ambiguous versioned Persian SCF sheet')
        sheet = sheets[0]
        header, names, fields = find_header(sheet, 'control')
        require(names.count('scf #') == names.count('scf control') == 1
                and sum('control description' in n for n in names) == 1, 'Ambiguous Persian headers')
        result = {}
        for row in sheet.iter_rows(min_row=header + 1):
            identity, title, description = (row[fields[key]] for key in ('id', 'title', 'description'))
            sid = identity.value
            if sid is None and title.value is None and description.value is None:
                continue
            require(sid in controls and sid not in result, 'Unknown or duplicate Persian control ID')
            require(all(cell.data_type == 's' and text(cell.value) for cell in (identity, title, description))
                    and persian(description.value), 'Literal Persian control description required: ' + sid)
            result[sid] = (title.value, description.value)
        require(digest(path) == expected, 'Persian workbook changed during import')
        return result
    finally:
        book.close()


def display_rows(doc, controls, parents, path, columns):
    display = display_controls(path, doc['metadata'], controls)
    decisions = defaultdict(list)
    for item in doc['mappings']:
        require(item['scf_id'] in display, 'Missing Persian control: ' + item['scf_id'])
        require(persian(item['decision_reason']), 'Persian decision reason required')
        if score(item['score']) < 5:
            require(persian(item.get('weak_reason')), 'Document weak relationship in Persian')
        decisions[item['obligation_id']].append(item)
    gaps = {g['obligation_id']: g for g in doc['no_matches']}
    residuals = {}
    for item in doc['coverage_reviews']:
        oid = item['obligation_id']
        require(text(item.get('minimality_reason')), 'Explain why each selected control is necessary')
        residual = item['residual_clauses']
        require(all(persian(r) for r in residual), 'Persian residuals required')
        if len(decisions[oid]) == 1 and decisions[oid][0]['fde_only_clauses'].strip():
            require(residual, 'Single partial relationship requires a residual gap')
        residuals[oid] = residual

    children = defaultdict(list)
    for ob in doc['obligations']:
        children[ob['source_id'], ob['fde_id']].append(ob)
    rows = []
    for key, parent in parents.items():
        source = [parent['fde_id'], parent['name'], parent['text_exact']]
        for ob in children[key]:
            oid = ob['id']
            pages = '، '.join(map(str, ob['source_pages']))
            marker = f"منبع: {ob['source_id']} | تکلیف: {oid} | صفحه: {pages}"
            if ob['description_mode'] == 'verbatim_excerpt' and ob['text_exact'] != parent['text_exact']:
                marker += ' | بخش مورد بررسی: ' + ob['text_exact']
            if oid in gaps:
                reason = gaps[oid]['reason']
                require(persian(reason), 'Persian no-match explanation required')
                values = source + ['', 'No Relationship', '', '', '', '', marker + ' | بدون رابطه: ' + reason]
                rows.append(dict(zip(columns, values, strict=True)))
            for item in decisions[oid]:
                sid = item['scf_id']
                title, description = display[sid]
                strength = score(item['score'])
                notes = [marker, item['decision_reason']]
                if strength < 5:
                    notes.append('رابطهٔ ضعیف: ' + item['weak_reason'])
                if residuals[oid]:
                    notes.append('شکاف پوشش: ' + '؛ '.join(residuals[oid]))
                values = source + [item['rationale'], item['relationship'], title, sid, description,
                                   strength, ' | '.join(notes)]
                rows.append(dict(zip(columns, values, strict=True)))
    return rows
