# SPDX-License-Identifier: MIT
"""A second, non-Ross openGear client against the same wire format.

``fixtures/cobalt-ogcp9000-session.jsonl`` is a capture of a Cobalt
Digital OGCP-9000 hardware control panel (not Ross DashBoard) reading
one card over TCP 5253, sanitized the same way as the bundled DashBoard
capture (``tools/fixture_from_capture.py``; nothing replaced here --
this short session never read an IP, serial, MAC or name field). See
``docs/PROTOCOL.md``, "Interoperability: a second implementation".
"""

import json
import os

from opengearwire import _protocol as P

FIXTURE = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "fixtures", "cobalt-ogcp9000-session.jsonl")
)

PARSERS = {
    0xC9: P.parse_param,
    0xCC: P.parse_array_element,
    P.REPORT_PARAM: P.parse_param,
}


def load_cobalt_session():
    out = []
    with open(FIXTURE) as f:
        for line in f:
            x = json.loads(line)
            msgs, left = P.split_stream(bytes.fromhex(x["m"]))
            if left != 0 or len(msgs) != 1:
                raise ValueError(f"{FIXTURE}: a line is not exactly one message")
            out.append((x["t"], x["d"], msgs[0]))
    return out


def test_fixture_ships_with_the_package():
    assert FIXTURE.endswith("opengearwire/fixtures/cobalt-ogcp9000-session.jsonl")
    session = load_cobalt_session()
    assert len(session) == 622
    assert sum(1 for _, d, _ in session if d == "c2s") == 153
    assert sum(1 for _, d, _ in session if d == "s2c") == 469


def test_every_frame_message_parses_unmodified():
    """Every card->client message decodes with this library's existing,
    unmodified parsers: no Cobalt-specific branch anywhere."""
    session = load_cobalt_session()
    parsed = 0
    for _, d, m in session:
        if d != "s2c":
            continue
        PARSERS[m.type](m)
        parsed += 1
    assert parsed == 469


def test_addressing_matches_slot_formula():
    """slot = address - 0x10 holds for this vendor's cards too; this
    capture only ever talks to the card at slot 1 (address 0x11)."""
    session = load_cobalt_session()
    card_addrs = {m.src for _, d, m in session if d == "s2c"}
    client_dsts = {m.dst for _, d, m in session if d == "c2s"}
    assert card_addrs == client_dsts == {0x11}


def test_deframer_handles_the_whole_stream():
    session = load_cobalt_session()
    stream = b"".join(m.encode() for _, d, m in session if d == "s2c")
    d = P.Deframer()
    got = list(d.feed(stream))
    assert len(got) == sum(1 for _, x, _ in session if x == "s2c")
    assert d.pending == 0 and d.skipped == 0
