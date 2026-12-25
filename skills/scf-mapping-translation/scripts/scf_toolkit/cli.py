"""Portable command line entry point; no credentials or cloud service required."""
import argparse
import json
from pathlib import Path
import sys
from . import __version__
from .common import DataError, digest, load, write_json
from .catalog import extract
from .ledger import validate
from .progress import checkpoint
from .retrieval import Search
from .terms import Terminology, import_glossaries
from .translation import check_units
from .workbook import build_workbook, reference_layout, verify_workbook


def main(argv=None):
    parser = argparse.ArgumentParser(prog='scf-toolkit')
    parser.add_argument('--version', action='version', version=__version__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('import-scf', help='Import a local, explicitly versioned SCF workbook including AOs')
    p.add_argument('--xlsx', type=Path, required=True)
    p.add_argument('--scf-version', required=True)
    p.add_argument('--out', type=Path, required=True)
    p = sub.add_parser('import-glossaries', help='Freeze private source files and filter eligible supplementary entries')
    for name in ('afta', 'supplementary', 'markdown', 'out'):
        p.add_argument('--' + name, type=Path, required=True)
    p = sub.add_parser('lookup', help='AFTA-first whole-heading terminology candidates')
    p.add_argument('--references', type=Path, required=True)
    p.add_argument('terms', nargs='*')
    p.add_argument('--text')
    p = sub.add_parser('shortlist', help='Unicode BM25 discovery using control descriptions and AOs')
    p.add_argument('--catalog', type=Path, required=True)
    p.add_argument('--query', required=True)
    p.add_argument('--k', type=int, default=15)
    p.add_argument('--out', type=Path)
    for command in ('validate', 'build-xlsx', 'check-xlsx', 'checkpoint'):
        p = sub.add_parser(command)
        p.add_argument('--persian-xlsx', type=Path)
        p.add_argument('--ledger', type=Path, required=command != 'checkpoint')
        for name in ('catalog', 'inventory'):
            p.add_argument('--' + name, type=Path, required=True)
        if command == 'checkpoint':
            p.add_argument('--state', type=Path, required=True)
            p.add_argument('--template', type=Path)
        elif command == 'validate':
            p.add_argument('--report', type=Path)
        elif command == 'build-xlsx':
            p.add_argument('--out', type=Path, required=True)
            p.add_argument('--template', type=Path)
        else:
            p.add_argument('--template', type=Path)
            p.add_argument('--xlsx', type=Path, required=True)
    p = sub.add_parser('translation-qa')
    p.add_argument('jsonl', type=Path)
    p.add_argument('--references', type=Path)
    p.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    exit_code = 0
    try:
        if args.command == 'import-scf':
            catalog = extract(args.xlsx, args.scf_version, args.out)
            result = {'status': 'CATALOG_IMPORTED', 'scf_version': catalog['scf_version'], **catalog['counts'],
                      'sha256': digest(args.out)}
        elif args.command == 'import-glossaries':
            result = import_glossaries(args.afta, args.supplementary, args.markdown, args.out)
        elif args.command == 'lookup':
            if not args.terms and args.text is None:
                parser.error('lookup requires terms or --text')
            terms = Terminology(args.references)
            result = terms.scan(args.text) if args.text is not None else [terms.lookup(t) for t in args.terms]
        elif args.command == 'shortlist':
            result = {'query': args.query, 'decision': 'CANDIDATE_ONLY',
                      'candidates': Search(load(args.catalog)).shortlist(args.query, args.k)}
            if args.out:
                write_json(args.out, result)
        elif args.command in ('validate', 'build-xlsx', 'check-xlsx', 'checkpoint'):
            inputs = [args.catalog, args.inventory, args.ledger, args.persian_xlsx, getattr(args, 'template', None)]
            output = getattr(args, 'state', None) or getattr(args, 'out', None) or getattr(args, 'report', None)
            if output and any(output.resolve() == path.resolve() for path in inputs if path):
                raise DataError('Output must not replace an input')
            catalog_hash, inventory_hash = digest(args.catalog), digest(args.inventory)
            catalog, inventory = load(args.catalog), load(args.inventory)
            if catalog_hash != digest(args.catalog) or inventory_hash != digest(args.inventory):
                raise DataError('Source changed while loading')
            doc = load(args.ledger) if args.ledger else None
            sources = (doc, catalog, inventory)
            if args.command == 'checkpoint':
                result = checkpoint(args.state, *sources, catalog_hash, inventory_hash, args.persian_xlsx, args.template)
            elif args.command == 'build-xlsx':
                result = build_workbook(*sources, args.out, catalog_hash, inventory_hash,
                                        args.template, args.persian_xlsx)
            else:
                result, rows = validate(*sources, catalog_hash, inventory_hash, args.persian_xlsx)
                if result['status'] != 'READY_FOR_EXPORT':
                    exit_code = 1
                elif args.command == 'check-xlsx':
                    layout = reference_layout(args.template, doc['metadata']) if args.persian_xlsx else None
                    result = verify_workbook(args.xlsx, rows, layout)
                if args.command == 'validate' and args.report:
                    write_json(args.report, result)
        else:
            result = check_units(args.jsonl, Terminology(args.references) if args.references else None)
            exit_code = 0 if result['status'] == 'READY_FOR_SEMANTIC_REVIEW' else 1
            if args.report:
                write_json(args.report, result)
    except Exception as error:
        # Keep the command interface machine-readable even for a corrupt workbook/library error.
        # KeyboardInterrupt/SystemExit remain interruptible (they do not subclass Exception).
        result = {'status': 'NOT_FINAL', 'error': str(error)}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
