"""Build TTFAutoHint variable fonts without modifying the unhinted inputs."""

from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from tempfile import TemporaryDirectory
import subprocess, struct
from copy import deepcopy
from fontTools.ttLib import newTable
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.varLib.models import supportScalar
from numeric_colon import install_numeric_colon


def flatten_nines(font):
    # A rotated, hinted six receives an independently rounded translation.
    # Instead mirror the raw points AND deltas before hinting each instance.
    gly = font["glyf"]
    gv = font["gvar"].variations
    for n in ["nine", "nine.tf", "nine.ss13", "nine.tf.ss13", "nine.dnom"]:
        if n not in gly or not gly[n].isComposite():
            continue
        (component,) = gly[n].components
        base, (xx, xy, yx, yy, tx, ty) = component.getComponentInfo()
        if (xx, xy, yx, yy) != (-1, 0, 0, -1) or gly[base].isComposite():
            raise ValueError(n)
        g = deepcopy(gly[base])
        coords, ctrl = gly._getCoordinatesAndControls(base, font["hmtx"].metrics)
        length = len(g.coordinates)
        # Different supports (including intermediate weights) may coexist.
        deltas = {}

        def bucket(support):
            return deltas.setdefault(
                tuple(sorted(support.items())), [[0, 0] for _ in range(length + 4)]
            )

        for t in deepcopy(gv[base]):
            t.calcInferredDeltas(coords, ctrl.endPts)
            t.roundDeltas()
            data = bucket(t.axes)
            for row, (x, y) in zip(data[:length], t.coordinates):
                row[0] -= x
                row[1] -= y
        for t in gv[n]:
            data = bucket(t.axes)
            dx, dy = t.coordinates[0] or (0, 0)
            for row in data[:length]:
                row[0] += dx
                row[1] += dy
            for row, p in zip(data[length:], t.coordinates[-4:]):
                x, y = p or (0, 0)
                row[0] += x
                row[1] += y
        g.coordinates.transform(((-1, 0), (0, -1)))
        g.coordinates.translate((tx, ty))
        gly[n] = g
        g.recalcBounds(gly)
        gv[n] = [
            TupleVariation(dict(axes), [tuple(row) for row in rows])
            for axes, rows in deltas.items()
        ]


def instances(fam, work):
    for wd, w, op, it in product(
        [75, 100, 125],
        [200, 400, 700, 900],
        [0, 20, 100] if fam == "MediocrisSans" else [0],
        [0, 1] if fam == "MediocrisSans" else [0],
    ):
        loc = {"wdth": wd, "wght": w}
        if fam == "MediocrisSans":
            loc.update(opsz=op, ital=it)
        yield loc, work / (fam + "-" + "-".join(map(str, [wd, w, op, it])))


def hint_instance(exe, src, loc, p):
    raw = p.with_suffix(".ttf")
    hint = p.with_suffix(".hint.ttf")
    f = TTFont(src, recalcTimestamp=False)
    instantiateVariableFont(f, loc, inplace=True, optimize=False)
    f.save(raw)
    subprocess.run(
        [exe, "-n", "-l", "8", "-r", "40", "-G", "64", str(raw), str(hint)], check=True
    )


def build_hinted(src, fam, folder, exe):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        flat = work / "base.ttf"
        f = TTFont(src, recalcTimestamp=False)
        flatten_nines(f)
        f.save(flat)
        with ThreadPoolExecutor(max_workers=4) as pool:
            tasks = [
                pool.submit(hint_instance, exe, flat, loc, p)
                for loc, p in instances(fam, work)
            ]
            for task in tasks:
                task.result()
        merge(fam, folder, flat, work)


def push(n):
    return bytes([0xB0, n]) if 0 <= n <= 255 else b"\xb8" + struct.pack(">h", n)


def prog(b):
    p = Program()
    p.fromBytecode(b)
    return p


def code(g):
    return bytes(g.program.getBytecode()) if hasattr(g, "program") else b""


# Dispatch by normalized coordinate. Strip branches with identical results.
def branch(items, axes, slot):
    if len(set(items.values())) == 1:
        return next(iter(items.values()))
    options = []
    for idx in axes:
        keys = sorted({k[idx] for k in items})
        parts = []
        for x in keys:
            group = {k: v for k, v in items.items() if k[idx] == x}
            parts.append(group)
        score = sum(len(set(p.values())) for p in parts) / len(keys)
        options.append((score, idx, keys, parts))
    _, idx, keys, parts = min(options)
    children = [branch(p, axes - {idx}, slot) for p in parts]
    b = children[-1]
    for j in reversed(range(len(keys) - 1)):
        if all(c == children[j] for c in children[j:]):
            continue
        midpoint = round((keys[j] + keys[j + 1]) * 8192)
        b = (
            push(slot + idx)
            + b"\x43"
            + push(midpoint)
            + b"\x50\x58"
            + children[j]
            + b"\x1b"
            + b
            + b"\x59"
        )
    return b


def merge(fam, folder, flat, work):
    folder.mkdir(parents=True, exist_ok=True)
    f = TTFont(flat, recalcTimestamp=False)
    tags = [a.axisTag for a in f["fvar"].axes]
    N = len(tags)
    masters = {}
    for loc, p in instances(fam, work):
        key = tuple(round(f.normalizeLocation(loc)[k] * 16384) / 16384 for k in tags)
        m = TTFont(p.with_suffix(".hint.ttf"))
        assert f.getGlyphOrder() == m.getGlyphOrder()
        masters[key] = m
    ref = masters[(0,) * N]
    knots = [sorted({v[i] for v in masters}) for i in range(N)]
    for tag in ["fpgm", "prep", "gasp"]:
        assert all(
            m.getTableData(tag) == ref.getTableData(tag) for m in masters.values()
        )
        f[tag] = deepcopy(ref[tag])
    f["cvt "] = deepcopy(ref["cvt "])
    f["cvar"] = newTable("cvar")
    cv = f["cvar"].variations = []
    values = {k: list(m["cvt "].values) for k, m in masters.items()}
    assert len(set(map(len, values.values()))) == 1
    for i in range(N):
        for k, v in values.items():
            if k[i]:
                values[k] = [
                    a - b for a, b in zip(v, values[k[:i] + (0,) + k[i + 1 :]])
                ]
    for k, v in values.items():
        if not any(k) or not any(v):
            continue
        region = {}
        for t, x, seq in zip(tags, k, knots):
            if x:
                j = seq.index(x)
                region[t] = (seq[max(0, j - 1)], x, seq[min(j + 1, len(seq) - 1)])
        cv.append(TupleVariation(region, v))
    for k, m in masters.items():
        vals = list(f["cvt "].values)
        for v in cv:
            sc = supportScalar(dict(zip(tags, k)), v.axes)
            vals = [x + y * sc for x, y in zip(vals, v.coordinates)]
        assert vals == list(m["cvt "].values)
    for attr in [
        "maxStorage",
        "maxStackElements",
        "maxTwilightPoints",
        "maxFunctionDefs",
        "maxInstructionDefs",
        "maxZones",
        "maxSizeOfInstructions",
    ]:
        setattr(
            f["maxp"], attr, max(getattr(m["maxp"], attr) for m in masters.values())
        )
    slot = f["maxp"].maxStorage
    f["maxp"].maxStorage += N
    f["maxp"].maxInstructionDefs += 1
    f["maxp"].maxStackElements += 12
    f["head"].flags |= 4
    # GETVARIATION fallback as specified by OpenType. Store coordinates beyond TTFA's allocation.
    f["fpgm"].program = prog(
        f["fpgm"].program.getBytecode() + push(0x91) + b"\x89" + push(0) * N + b"\x2d"
    )
    setup = b"\x91"
    for j in reversed(range(N)):
        setup += (
            b"\x20"
            + push(32767)
            + b"\x52\x58"
            + (push(-32768) + b"\x60") * 2
            + b"\x59"
            + push(slot + j)
            + b"\x23\x42"
        )
    f["prep"].program = prog(setup + f["prep"].program.getBytecode())
    largest = 0
    count = 0
    for n in f.getGlyphOrder():
        target = f["glyf"][n]
        items = {}
        for key, m in masters.items():
            source = m["glyf"][n]
            assert source.numberOfContours == target.numberOfContours
            if target.isComposite():
                assert source.getComponentNames(m["glyf"]) == target.getComponentNames(
                    f["glyf"]
                )
            elif target.numberOfContours:
                assert source.endPtsOfContours == target.endPtsOfContours
            items[key] = code(source)
        b = branch(items, set(range(N)), slot)
        if b:
            target.program = prog(b)
            count += 1
            largest = max(largest, len(b))
    f["maxp"].maxSizeOfInstructions = max(
        largest,
        len(f["fpgm"].program.getBytecode()),
        len(f["prep"].program.getBytecode()),
    )
    assert largest < 65536
    for r in f["name"].names:
        if r.nameID in (1, 3, 4, 6, 16, 25) or r.nameID > 255:
            base = fam.replace("Sans", " Sans").replace("Mono", " Mono")
            r.string = (
                r.toUnicode()
                .replace(base, base + " Hinted")
                .replace(fam, fam + "Hinted")
                .encode(r.getEncoding())
            )
    print(fam, count, largest, "cvar", len(cv), flush=True)
    install_numeric_colon(f)
    f.save(folder / (fam + "-Hinted-VF.ttf"))
    f.flavor = "woff2"
    f.save(folder / (fam + "-Hinted-VF.woff2"))
