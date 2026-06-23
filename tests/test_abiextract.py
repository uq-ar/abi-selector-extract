import io
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from abiextract.cli import main
from abiextract.model import canonical_signature, extract, keccak256, parse_abi

ABI = [
    {
        'type': 'function',
        'name': 'transfer',
        'inputs': [
            {'name': 'to', 'type': 'address'},
            {'name': 'amount', 'type': 'uint256'},
        ],
    },
    {
        'type': 'event',
        'name': 'Transfer',
        'inputs': [
            {'name': 'from', 'type': 'address', 'indexed': True},
            {'name': 'to', 'type': 'address', 'indexed': True},
            {'name': 'amount', 'type': 'uint256', 'indexed': False},
        ],
    },
]


class KeccakTests(unittest.TestCase):
    def test_empty_vector(self) -> None:
        expected = 'c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470'
        self.assertEqual(keccak256(b'').hex(), expected)


class ExtractionTests(unittest.TestCase):
    def test_transfer_selector(self) -> None:
        result = extract(parse_abi(ABI))
        self.assertEqual(result.functions[0].selector, '0xa9059cbb')

    def test_transfer_topic(self) -> None:
        result = extract(parse_abi(ABI))
        expected = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
        self.assertEqual(result.events[0].topic0, expected)

    def test_tuple_canonical_type(self) -> None:
        inputs = [{'type': 'tuple[]', 'components': [{'type': 'address'}, {'type': 'uint256'}]}]
        self.assertEqual(canonical_signature('batch', inputs), 'batch((address,uint256)[])')


class CliTests(unittest.TestCase):
    def _write_abi(self, directory: str) -> Path:
        path = Path(directory) / 'token.abi.json'
        path.write_text(json.dumps(ABI), encoding='utf-8')
        return path

    def test_selectors_text(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_abi(directory)
            output = io.StringIO()
            with redirect_stdout(output):
                code = main([str(path), '--selectors'])
        self.assertEqual(code, 0)
        self.assertIn('0xa9059cbb  transfer(address,uint256)', output.getvalue())

    def test_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_abi(directory)
            output = io.StringIO()
            with redirect_stdout(output):
                code = main([str(path), '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload['functions'][0]['selector'], '0xa9059cbb')

    def test_sqlite_export(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_abi(directory)
            database = Path(directory) / 'abi.sqlite'
            code = main([str(path), '--sqlite', str(database), '--quiet'])
            connection = sqlite3.connect(database)
            try:
                row = connection.execute('select selector from selectors').fetchone()
            finally:
                connection.close()
        self.assertEqual(code, 0)
        self.assertEqual(row[0], '0xa9059cbb')


if __name__ == '__main__':
    unittest.main()
