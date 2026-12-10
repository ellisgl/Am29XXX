#!/usr/bin/env python3
"""Logisim Evolution circuit for the Am2902A, gate level (logisim/am2902.circ).

The gates are the carry look-ahead equations of the datasheet; the pins are
the RTL's ports. The test runs all 512 input combinations against the
reference model (tools/am2902_model.py) in Logisim.

Usage: LOGISIM_JAR=... am2902_logisim.py [--no-test]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'logisim'))
sys.path.insert(0, HERE)
import circ  # noqa: E402
import am2902_model as model  # noqa: E402


def build():
    p = circ.Project('am2902')
    c = p.circuit('am2902', 'Am2902A')
    c.input('CN')
    c.input('Gi_n', 4)
    c.input('Pi_n', 4)
    for o in ('CNX', 'CNY', 'CNZ', 'G_n', 'P_n'):
        c.output(o)
    gn = c.split('Gi_n', 4)
    pn = c.split('Pi_n', 4)
    g = [c.NOT(gn[k], out='g%d' % k) for k in range(4)]
    q = [c.NOT(pn[k], out='p%d' % k) for k in range(4)]
    # Carry k+1 = g[k] + p[k] g[k-1] + ... + p[k]..p[0] Cn
    for k, name in enumerate(('CNX', 'CNY', 'CNZ')):
        terms = [g[k]]
        for j in range(k - 1, -2, -1):
            prods = q[j + 1:k + 1] + ([g[j]] if j >= 0 else ['CN'])
            terms.append(c.AND(*prods))
        c.OR(*terms, out=name)
    terms = [g[3]] + [c.AND(*(q[j + 1:4] + [g[j]])) for j in range(2, -1, -1)]
    c.NOR(*terms, out='G_n')
    c.NAND(*q, out='P_n')
    return p


def vectors():
    v = circ.Vectors([('CN', 1), ('Gi_n', 4), ('Pi_n', 4),
                      ('CNX', 1), ('CNY', 1), ('CNZ', 1), ('G_n', 1), ('P_n', 1)])
    for cn, g, pp in model.all_inputs():
        o = model.am2902(cn, g, pp)
        row = {'CN': cn, 'Gi_n': g, 'Pi_n': pp}
        row.update(o)
        v.row(row)
    return v


if __name__ == '__main__':
    root = os.path.join(HERE, '..')
    sys.exit(circ.main(build, os.path.join(root, 'logisim', 'am2902.circ'),
                       os.path.join(root, 'build', 'logisim_vectors.txt'), vectors=vectors))
