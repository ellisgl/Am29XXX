#!/usr/bin/env python3
"""Test the jar library's chips in Logisim with the same vectors as the
generated circuits.

For each chip folder given (default: every chip in the library), this takes
the test vectors from <Part>/tools/<part>_logisim.py (made from the chip's
Python reference model), builds a circuit holding just the library
component wired to pins of the same names, and runs the vectors on it in
Logisim. Needs am29xxx.jar (java -cp $LOGISIM_JAR Build.java) and
LOGISIM_JAR.

Usage: test_lib.py [Part ...] [CYCLES [SEED]]
"""
import glob
import importlib.util
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'logisim'))
import circ  # noqa: E402

JAR = os.path.join(HERE, 'am29xxx.jar')
DESC = 'jar#%s#am29xxx.Am29xxxLibrary' % JAR


def library_pins():
    """{chip: ([(input, width)], [(output, width)])} from the jar."""
    out = subprocess.run(['java', '-Djava.awt.headless=true', '-cp',
                          '%s:%s' % (os.environ['LOGISIM_JAR'], JAR), 'am29xxx.Am29xxxLibrary'],
                         capture_output=True, text=True, check=True).stdout
    chips = {}
    for line in out.splitlines():
        name, pins = line.split('\t')
        ins, outs = pins.split('|')

        def parse(s):
            return [(p.split(':')[0], int(p.split(':')[1])) for p in s.split()]
        chips[name] = (parse(ins), parse(outs))
    return chips


def load(part):
    gen = glob.glob(os.path.join(ROOT, part, 'tools', '*_logisim.py'))[0]
    spec = importlib.util.spec_from_file_location('gen_' + part.lower(), gen)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(gen))
    spec.loader.exec_module(mod)
    return mod


def vectors(part, mod, args):
    if hasattr(mod, 'chip_vectors'):                      # Am29327: the whole-chip vectors
        return mod.chip_vectors(*(args or [2000, 1]))
    if part == 'Am2911':
        return mod.a09.vectors(*args, am2911=True) if args else mod.a09.vectors(am2911=True)
    if part == 'Am2902':
        return mod.vectors()
    return mod.vectors(*args)


def test(part, pins, args):
    mod = load(part)
    v = vectors(part, mod, args)
    ins, outs = pins
    have = dict(ins + outs)
    for n, w in v.cols:
        if have.get(n) != w:
            raise SystemExit('%s: vector column %s[%d] is not a pin of the jar component (%s)'
                             % (part, n, w, have.get(n)))
    circ.register_library(DESC, {part: [n for n, _ in ins + outs]})
    p = circ.Project('top')
    t = p.circuit('top', part)
    for n, w in ins:
        t.input(n, w)
    for n, w in outs:
        t.output(n, w)
    t.add(part, (), **{n: n for n, _ in ins + outs})
    build = os.path.join(HERE, 'build')
    os.makedirs(build, exist_ok=True)
    cp, vp = os.path.join(build, part + '.circ'), os.path.join(build, part + '_vectors.txt')
    p.write(cp)
    v.write(vp)
    print('== %s' % part)
    return circ.run_tests(cp, 'top', vp)


def main():
    args = [a for a in sys.argv[1:]]
    parts = [a for a in args if not a.isdigit()]
    nums = [int(a) for a in args if a.isdigit()]
    chips = library_pins()
    bad = []
    for part in parts or list(chips):
        if part not in chips:
            raise SystemExit('%s is not in the jar' % part)
        if test(part, chips[part], nums):
            bad.append(part)
    print('LIBRARY TEST %s' % ('FAILED: ' + ' '.join(bad) if bad else 'PASSED'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
