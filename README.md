# abi-selector-extract

Extract function selectors and event topic0 hashes from EVM ABI JSON. Pure stdlib, no RPC calls, no network.

## Quick start

```sh
PYTHONPATH=src python -m abiextract.cli token.abi.json --selectors
```

Both selectors and topics:

```sh
PYTHONPATH=src python -m abiextract.cli token.abi.json
```

JSON output:

```sh
PYTHONPATH=src python -m abiextract.cli token.abi.json --json
```

## Flags

| Flag | Argument | Effect |
| --- | --- | --- |
| `--selectors` | none | Print function selectors only |
| `--events` | none | Print event topic0 hashes only |
| `--json` | none | Emit a JSON object instead of text |
| `--sqlite` | path | Write selectors and topics to SQLite |
| `--quiet` | none | Suppress text output when writing SQLite |
| `--version` | none | Print package version |

With neither `--selectors` nor `--events`, both are printed.

## Sample input

```json
[
  {"type":"function","name":"transfer","inputs":[{"name":"to","type":"address"},{"name":"amount","type":"uint256"}]},
  {"type":"event","name":"Transfer","inputs":[{"name":"from","type":"address","indexed":true},{"name":"to","type":"address","indexed":true},{"name":"amount","type":"uint256","indexed":false}]}
]
```

## Sample output

```text
selectors:
0xa9059cbb  transfer(address,uint256)
events:
0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef  Transfer(address,address,uint256)
```

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Extraction completed |
| 1 | Input file or ABI parse error |
| 2 | CLI usage error |

## Tests

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```
