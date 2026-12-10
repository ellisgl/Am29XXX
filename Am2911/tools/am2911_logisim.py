#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2911 (logisim/am2911.circ).

As the RTL does, this wraps the Am2909 (as a subcircuit, from
../../Am2909/tools/am2909_logisim.py) with the OR inputs tied to 0 and R tied
to D. The test runs random cycles against the Am2909 model in its Am2911 mode.

Usage: LOGISIM_JAR=... am2911_logisim.py [--no-test] [CYCLES [SEED]]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'Am2909', 'tools'))
import am2909_logisim as a09  # noqa: E402
circ = a09.circ

PINS_IN = [n for n in a09.PINS_IN if n[0] not in ('R', 'ORI')]


def build():
    p = circ.Project('am2911')
    top = p.circuit('am2911', 'Am2911')
    core = p.circuit('am2909', 'Am2909')
    for n, w in a09.PINS_IN:
        core.input(n, w)
    for n, w in a09.PINS_OUT:
        core.output(n, w)
    a09.core(p, core)
    for n, w in PINS_IN:
        top.input(n, w)
    for n, w in a09.PINS_OUT:
        top.output(n, w)
    conn = {n: n for n, _ in a09.PINS_IN + a09.PINS_OUT}
    conn.update(R='D', ORI=top.const(0, 4))
    top.sub(core, **conn)
    return p


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    cycles = int(args[0]) if args else 3000
    seed = int(args[1]) if len(args) > 1 else 1
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2911.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'),
                       vectors=lambda: a09.vectors(cycles, seed, am2911=True)))
