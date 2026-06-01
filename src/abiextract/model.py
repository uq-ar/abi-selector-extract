'''Pure-stdlib ABI parsing, Keccak-256 hashing, and selector extraction.'''

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

MASK = (1 << 64) - 1
_RATE = 136
_ROUND_CONSTANTS = (
    0x0000000000000001,
    0x0000000000008082,
    0x800000000000808A,
    0x8000000080008000,
    0x000000000000808B,
    0x0000000080000001,
    0x8000000080008081,
    0x8000000000008009,
    0x000000000000008A,
    0x0000000000000088,
    0x0000000080008009,
    0x000000008000000A,
    0x000000008000808B,
    0x800000000000008B,
    0x8000000000008089,
    0x8000000000008003,
    0x8000000000008002,
    0x8000000000000080,
    0x000000000000800A,
    0x800000008000000A,
    0x8000000080008081,
    0x8000000000008080,
    0x0000000080000001,
    0x8000000080008008,
)
_ROTATION_SEQUENCE = (
    1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 2, 14,
    27, 41, 56, 8, 25, 43, 62, 18, 39, 61, 20, 44,
)


def _rotl(value: int, shift: int) -> int:
    shift %= 64
    if shift == 0:
        return value & MASK
    return ((value << shift) | (value >> (64 - shift))) & MASK


def _keccak_f(state: list[int]) -> None:
    for constant in _ROUND_CONSTANTS:
        c = [state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rotl(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                state[x + 5 * y] ^= d[x]
        x, y = 1, 0
        current = state[1]
        for shift in _ROTATION_SEQUENCE:
            x, y = y, (2 * x + 3 * y) % 5
            index = x + 5 * y
            current, state[index] = state[index], _rotl(current, shift)
        for y in range(5):
            row = state[5 * y:5 * y + 5]
            for x in range(5):
                state[5 * y + x] = (row[x] ^ ((~row[(x + 1) % 5]) & row[(x + 2) % 5])) & MASK
        state[0] ^= constant


def keccak256(data: bytes) -> bytes:
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % _RATE:
        padded.append(0)
    padded[-1] ^= 0x80
    state = [0] * 25
    for offset in range(0, len(padded), _RATE):
        block = padded[offset:offset + _RATE]
        for lane in range(_RATE // 8):
            state[lane] ^= int.from_bytes(block[lane * 8:lane * 8 + 8], 'little')
        _keccak_f(state)
    return b''.join(lane.to_bytes(8, 'little') for lane in state[:4])


@dataclass(frozen=True)
class AbiItem:
    kind: str
    name: str
    inputs: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class FunctionSelector:
    name: str
    signature: str
    selector: str

    def to_dict(self) -> dict[str, str]:
        return {'name': self.name, 'signature': self.signature, 'selector': self.selector}


@dataclass(frozen=True)
class EventTopic:
    name: str
    signature: str
    topic0: str

    def to_dict(self) -> dict[str, str]:
        return {'name': self.name, 'signature': self.signature, 'topic0': self.topic0}


@dataclass(frozen=True)
class Extraction:
    functions: tuple[FunctionSelector, ...]
    events: tuple[EventTopic, ...]

    def to_dict(self) -> dict[str, list[dict[str, str]]]:
        return {
            'functions': [item.to_dict() for item in self.functions],
            'events': [item.to_dict() for item in self.events],
        }


def _canonical_type(param: dict[str, Any]) -> str:
    raw = str(param.get('type', ''))
    if raw.startswith('tuple'):
        suffix = raw[5:]
        components = param.get('components', ())
        inner = ','.join(_canonical_type(component) for component in components)
        return f'({inner}){suffix}'
    if raw in {'uint', 'int'}:
        return f'{raw}256'
    if raw == 'byte':
        return 'bytes1'
    return raw


def canonical_signature(name: str, inputs: Iterable[dict[str, Any]]) -> str:
    arguments = ','.join(_canonical_type(part) for part in inputs)
    return f'{name}({arguments})'


def parse_abi(payload: Any) -> tuple[AbiItem, ...]:
    if not isinstance(payload, list):
        raise ValueError('ABI must be a JSON array')
    items: list[AbiItem] = []
    for entry in payload:
        if not isinstance(entry, dict):
            raise ValueError('ABI entries must be objects')
        kind = entry.get('type')
        if kind not in {'function', 'event'}:
            continue
        name = entry.get('name')
        if not isinstance(name, str) or not name:
            continue
        inputs = entry.get('inputs', [])
        if not isinstance(inputs, list):
            inputs = []
        items.append(AbiItem(kind=kind, name=name, inputs=tuple(inputs)))
    return tuple(items)


def extract(items: Iterable[AbiItem]) -> Extraction:
    functions: list[FunctionSelector] = []
    events: list[EventTopic] = []
    for item in items:
        signature = canonical_signature(item.name, item.inputs)
        digest = keccak256(signature.encode('utf-8')).hex()
        if item.kind == 'function':
            functions.append(FunctionSelector(item.name, signature, '0x' + digest[:8]))
        else:
            events.append(EventTopic(item.name, signature, '0x' + digest))
    functions.sort(key=lambda item: item.signature)
    events.sort(key=lambda item: item.signature)
    return Extraction(tuple(functions), tuple(events))
