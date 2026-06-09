'''Command line interface for abiextract.'''

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from . import __version__
from .model import Extraction, extract, parse_abi


def _load(path: Path) -> object:
    with path.open('r', encoding='utf-8') as handle:
        return json.load(handle)


def _print_text(result: Extraction) -> None:
    if result.functions:
        print('selectors:')
        for item in result.functions:
            print(f'{item.selector}  {item.signature}')
    if result.events:
        print('events:')
        for item in result.events:
            print(f'{item.topic0}  {item.signature}')


def _write_sqlite(path: Path, result: Extraction) -> None:
    connection = sqlite3.connect(path)
    try:
        with connection:
            connection.execute(
                'create table if not exists selectors '
                '(signature text primary key, selector text not null, name text not null)'
            )
            connection.execute(
                'create table if not exists events '
                '(signature text primary key, topic0 text not null, name text not null)'
            )
            connection.executemany(
                'insert or replace into selectors values (?, ?, ?)',
                [(item.signature, item.selector, item.name) for item in result.functions],
            )
            connection.executemany(
                'insert or replace into events values (?, ?, ?)',
                [(item.signature, item.topic0, item.name) for item in result.events],
            )
    finally:
        connection.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='abiextract',
        description='Extract selectors and event topics from ABI JSON.',
    )
    parser.add_argument('abi', type=Path, help='path to an ABI JSON file')
    parser.add_argument('--selectors', action='store_true', help='print function selectors')
    parser.add_argument('--events', action='store_true', help='print event topic0 hashes')
    parser.add_argument('--json', action='store_true', help='emit JSON')
    parser.add_argument('--sqlite', type=Path, metavar='DB', help='write results to SQLite')
    parser.add_argument('--quiet', action='store_true', help='suppress text output')
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        items = parse_abi(_load(args.abi))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f'abiextract: {exc}', file=sys.stderr)
        return 1
    result = extract(items)
    if args.sqlite:
        try:
            _write_sqlite(args.sqlite, result)
        except sqlite3.Error as exc:
            print(f'abiextract: {exc}', file=sys.stderr)
            return 1
    show_both = not (args.selectors or args.events)
    filtered = Extraction(
        functions=result.functions if args.selectors or show_both else (),
        events=result.events if args.events or show_both else (),
    )
    if args.json:
        print(json.dumps(filtered.to_dict(), indent=2, sort_keys=True))
    elif not args.quiet:
        _print_text(filtered)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
