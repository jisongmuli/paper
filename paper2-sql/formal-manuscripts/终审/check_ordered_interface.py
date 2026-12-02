"""Exact checks for word-preserving transfer and directional matrix labels."""

from itertools import product
import json


def normalise(cut, processed, debit, credit, transfer):
    """A whole macro block, with or without deferred transfer."""
    for c, p, d, r, t in zip(cut, processed, debit, credit, transfer):
        assert 0 <= d <= c and 0 <= t <= p + r
    next_cut = tuple(c - d + t for c, d, t in zip(cut, debit, transfer))
    next_processed = tuple(p + r - t for p, r, t in zip(processed, credit, transfer))
    new_cut = tuple(c + p - d + r for c, p, d, r in zip(cut, processed, debit, credit))
    assert new_cut == tuple(c + p for c, p in zip(next_cut, next_processed))
    return next_cut, next_processed


def audit_transfer():
    options = [(c, p, d, r, t)
               for c, p, r in product(range(3), repeat=3)
               for d in range(c + 1)
               for t in range(p + r + 1)]
    checked = 0
    for dimensions in product(options, repeat=2):
        normalise(*zip(*dimensions))
        checked += 1

    # With a pending nonempty partial star type, a macro action can replace
    # the old cut token by a residual token in Processed and return none.
    raw_cut, raw_processed = normalise((1,), (0,), (1,), (1,), (0,))
    assert raw_cut == (0,) and raw_processed == (1,)
    moved_cut, moved_processed = normalise((1,), (0,), (1,), (1,), (1,))
    assert moved_cut == (1,) and moved_processed == (0,)

    # Several observable iterations may defer and later return transfers.
    cut, pending = (2, 1), (0, 0)
    emitted = []
    before = [('b', (1, 1), (1, 0), (0, 0)),
              ('a', (1, 0), (0, 0), (1, 0)),
              ('b', (1, 0), (0, 0), (0, 0))]
    for colour, debit, credit, transfer in before:
        cut, pending = normalise(cut, pending, debit, credit, transfer)
        emitted.append(colour)
    assert cut == pending == (0, 0)
    cut, pending = (2, 1), (0, 0)
    replayed = []
    for colour, debit, credit, _ in before:
        cut, pending = normalise(cut, pending, debit, credit, credit)
        replayed.append(colour)
    assert cut == pending == (0, 0)
    assert replayed == emitted == list('bab')
    return checked


def multiply(left, right):
    return tuple(tuple(sum(a * b for a, b in zip(row, col)) for col in zip(*right))
                 for row in left)


def word_matrices():
    alphabet = 'abc'
    words = [''] + list(alphabet) + [''.join(w) for w in product(alphabet, repeat=2)]
    indexes = {word: i for i, word in enumerate(words)}
    identity = tuple(tuple(int(i == j) for j in range(len(words))) for i in range(len(words)))
    matrices = {a: tuple(tuple(int(u == v) + int(u + a == v) for v in words) for u in words)
                for a in alphabet}
    checked = 0
    for length in range(7):
        for letters in product(alphabet, repeat=length):
            value = identity
            for a in letters:
                value = multiply(value, matrices[a])
            expected = {'': 1}
            for i, a in enumerate(letters):
                expected[a] = expected.get(a, 0) + 1
                for b in letters[i+1:]:
                    expected[a + b] = expected.get(a + b, 0) + 1
            assert value[0] == tuple(expected.get(u, 0) for u in words)
            checked += 1
    ab = multiply(matrices['a'], matrices['b'])
    ba = multiply(matrices['b'], matrices['a'])
    assert ab[0][indexes['ab']] == ba[0][indexes['ba']] == 1
    assert ab[0][indexes['ba']] == ba[0][indexes['ab']] == 0
    return checked


if __name__ == '__main__':
    print(json.dumps({'macro_transfer_checks': audit_transfer(),
                      'words_checked': word_matrices()}, indent=2))
