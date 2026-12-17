# SPDX-License-Identifier: MPL-2.0
"""Bounded TBC description formatter. Never run expressions as Python."""
from fractions import Fraction
import re
import struct

TOKEN = re.compile(r"\$(?:([*/])(\d{1,8});)?(\d{0,9})([A-Za-z])([0-9]?)")
UNKNOWN = "[value unavailable]"


def references(text):
    return {int(m[3]) for m in TOKEN.finditer(text) if m[3]}


def decimal(n):
    return f"{float(n):.4f}".rstrip("0").rstrip(".")


def floating(bits):
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def seconds(row, tables):
    _, base, per_level, maximum = tables.duration.rows[row["DurationIndex"]]
    if not 0 < base < 2**31 or per_level or maximum not in (0, base):
        raise ValueError
    return Fraction(base, 1000)


def values(token, row, tables):
    kind, i = token[4], token[5] or "1"
    if i not in "123":
        raise ValueError
    if kind in "dD":
        return [seconds(row, tables)]
    if kind in "hnuxqi":
        field = dict(h="ProcChance", n="ProcCharges", u="StackAmount",
                     x="EffectChainTarget"+i, q="EffectMiscValue"+i, i="MaxAffectedTargets")[kind]
        value = row[field]
        if not value or (kind == "h" and value > 100):
            raise ValueError
        return [value]
    if kind in "rRaA":
        if kind in "aA":
            _, bits, per_level, _ = tables.radius.rows[row["EffectRadiusIndex"+i]]
            if per_level:
                raise ValueError
        else:
            bits = tables.distance.rows[row["RangeIndex"]][2]
        distance = floating(bits)
        if not 0 < distance <= 50000:
            raise ValueError
        return [distance]
    if kind == "t" and row["EffectAmplitude"+i]:
        return [Fraction(row["EffectAmplitude"+i], 1000)]
    if kind == "b" and row["EffectPointsPerComboPoint"+i]:
        return [row["EffectPointsPerComboPoint"+i]]
    if kind not in "sSmMoO":
        raise ValueError
    base = row["EffectBasePoints"+i]
    dice, sides = row["EffectBaseDice"+i], row["EffectDieSides"+i]
    if sides < 0 or sides > 1 and dice > sides:
        raise ValueError
    low = base + dice
    high = base + sides if sides > 1 else low
    if kind in "mM":
        return [low if kind == "m" else high]
    if kind in "oO":
        interval = row["EffectAmplitude"+i]
        aura = row["EffectApplyAuraName"+i]
        if not interval and aura == 84:
            # SpellAuras.cpp HandleModRegen starts after five seconds.
            interval = 5000
        ticks = seconds(row, tables) * 1000 / interval
        if aura == 84 and interval == 5000:
            ticks = ticks // 1
        if ticks.denominator != 1:
            raise ValueError
        low, high = low*ticks, high*ticks
    return [low] if low == high else [low, high]


def describe(text, key, world, tables):
    notes = set()

    def resolve(m):
        row = world[int(m[3]) if m[3] else key]
        if m[4] in "sSmMoO" and row.get("EffectRealPointsPerLevel"+(m[5] or "1")):
            notes.add("Base values shown before level scaling.")
        factor = 1
        if m[1]:
            factor = int(m[2]) if m[1] == "*" else Fraction(1, int(m[2]))
        return [v * factor for v in values(m, row, tables)]

    def simple(m):
        try:
            row = world[int(m[3]) if m[3] else key]
            i = m[5] or "1"
            if m[4] in "dD" and tables.duration.rows[row["DurationIndex"]][1] == 0xffffffff:
                return "an unlimited duration"
            if (m[4] in "oO" and not m[1] and row["EffectApplyAuraName"+i] == 85
                    and row["EffectMiscValue"+i] == 0 and not row["EffectAmplitude"+i]
                    and not row["EffectRealPointsPerLevel"+i]):
                # Core mana regeneration is an MP5 rate. Avoid inventing tick timing.
                amount, = values(TOKEN.fullmatch("$s"+i), row, tables)
                return decimal(abs(amount)) + " per 5 sec"
            numbers = sorted(abs(v) for v in resolve(m))
            value = "–".join(map(decimal, numbers))
            if m[4] in "dD" and not re.match(r"\s*(?:sec|min|hour)\b", text[m.end():], re.I):
                duration = numbers[0]
                for scale, unit in ((3600, "hr"), (60, "min"), (1, "sec")):
                    if scale == 1 or duration % scale == 0:
                        return decimal(duration / scale) + " " + unit
            return value
        except (KeyError, ValueError, ArithmeticError):
            return UNKNOWN

    def expression(m):
        # Only the observed linear arithmetic grammar. Preserve signed operands.
        body = m[1]
        if len(body) > 100:
            return UNKNOWN
        scaling = re.fullmatch(r"(\d+)-(?:([0-9]+)\*)?\$max\(0,\$PL-(\d+)\)", body)
        if scaling:
            return f"({scaling[1]} minus {scaling[2] or 1} per level above {scaling[3]})"
        if body == "(300-10*$max(0,$PL-60))/10":
            return "(30 minus 1 per level above 60)"
        if body == "15-$max($PL-70,0)/2":
            return "(15 minus 0.5 per level above 70)"
        combo = re.fullmatch(r"(\$[mM]1)\+\((\$b1)\*([1-5])\)\+\$AP\*(0\.\d{1,4})", body)
        try:
            if combo:
                base, = resolve(TOKEN.fullmatch(combo[1]))
                bonus, = resolve(TOKEN.fullmatch(combo[2]))
                amount = decimal(base + bonus * int(combo[3]))
                return f"({amount} + {decimal(Fraction(combo[4])*100)}% of attack power)"
            if body == "$RAP*0.1+$m1*5":
                base, = resolve(TOKEN.fullmatch("$m1"))
                return f"({decimal(base*5)} + 10% of ranged attack power)"
        except (KeyError, ValueError, ArithmeticError):
            return UNKNOWN
        if re.fullmatch(r"\$AP\*\$m[123]/100", body):
            try:
                percent, = resolve(TOKEN.fullmatch(body[4:7]))
                return decimal(percent) + "% of attack power"
            except (KeyError, ValueError, ArithmeticError):
                return UNKNOWN
        try:
            terms = re.split(r"([*/+-])", body.replace("/-", "/~"))
            if len(terms) > 15:
                return UNKNOWN
            total, term = 0, 1
            for op, operand in zip(["*"]+terms[1::2], terms[::2]):
                token = TOKEN.fullmatch(operand)
                if token:
                    number, = resolve(token)
                elif re.fullmatch(r"~?\d{1,8}(?:\.\d{1,6})?", operand):
                    number = Fraction(operand.replace("~", "-"))
                else:
                    return UNKNOWN
                if op in "+-":
                    total, term = total + term, number if op == "+" else -number
                elif op == "*":
                    term *= number
                else:
                    term /= number
            if m[2]:
                return f"{float(total+term):.{int(m[2])}f}"
            return decimal(total + term)
        except (KeyError, ValueError, ArithmeticError):
            return UNKNOWN

    text = re.sub(r"\$\{([^{}]*)\}(?:\.([0-4]))?", expression, text)
    text = text.replace("$ghis:her;", "their").replace("$ghim:her;", "them")
    text = text.replace("$z", "your bind location")
    text = TOKEN.sub(lambda m: m[0] if m[4] == "l" else simple(m), text)
    text = re.sub(r"(\d+(?:\.\d+)?)(\s*)\$l(\w+):(\w+);",
                  lambda m: m[1]+m[2]+(m[3] if float(m[1]) == 1 else m[4]), text)
    def plural(m):
        previous = re.findall(r"\b\d+(?:\.\d+)?\b", text[:m.start()])
        return m[1] if previous and float(previous[-1]) == 1 else m[2]
    text = re.sub(r"\$l([\w ]+):([\w ]+);", plural, text)
    text = re.sub(r"(\d+) per 5 sec (mana|Mana)", r"\1 \2 per 5 sec", text)
    return " ".join([text, *sorted(notes)]) if "$" not in text else "Description unavailable"
