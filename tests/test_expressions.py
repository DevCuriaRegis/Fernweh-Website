# SPDX-License-Identifier: MPL-2.0
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"armory"))
from app import Application
from catalog import icon_key
from expressions import describe, references, UNKNOWN
from ui import art, GLYPHS, gear


class Descriptions(unittest.TestCase):
    def setUp(self):
        self.row = dict(EffectBasePoints1=9, EffectBaseDice1=1, EffectDieSides1=1,
                        EffectRealPointsPerLevel1=0, EffectAmplitude1=2000,
                        EffectApplyAuraName1=3, DurationIndex=2, ProcChance=45,
                        StackAmount=3, ProcCharges=2, EffectPointsPerComboPoint1=7)
        self.world = {1:self.row, 73:dict(self.row, EffectBasePoints1=19)}
        self.tables = SimpleNamespace(duration=SimpleNamespace(rows={2:(2,12000,0,12000)}))

    def fmt(self, text):
        return describe(text, 1, self.world, self.tables)

    def test_references(self):
        text = "$73s1 $/10;73S1 $*3;s1 $h% $u $n"
        self.assertEqual(references(text), {73})
        self.assertEqual(self.fmt(text), "20 2 30 45% 3 2")

    def test_periodic(self):
        self.assertEqual(self.fmt("$o1 over $d every $t1 sec"), "60 over 12 sec every 2 sec")
        self.row.update(EffectAmplitude1=0)
        self.assertEqual(self.fmt("$o1"), UNKNOWN)
        self.row.update(EffectApplyAuraName1=84)
        self.assertEqual(self.fmt("$o1"), "20")
        self.row.update(EffectApplyAuraName1=85, EffectMiscValue1=0)
        self.assertEqual(self.fmt("$o1 mana"), "10 mana per 5 sec")

    def test_arithmetic(self):
        self.assertEqual(self.fmt("${$m1/5*30} ${0.35*$m1} ${$d-1}"), "60 3.5 11")
        self.row.update(EffectBasePoints1=-251)
        self.assertEqual(self.fmt("${0-$m1/1000}.2 sec"), "0.25 sec")

    def test_scaling(self):
        self.row.update(EffectDieSides1=4, EffectRealPointsPerLevel1=2)
        self.assertEqual(self.fmt("$s1"), "10–13 Base values shown before level scaling.")
        self.assertIn("10% of attack power", self.fmt("${$AP*$m1/100}"))
        self.assertIn("24 + 6% of attack power", self.fmt("${$m1+($b1*2)+$AP*0.06}"))
        self.assertEqual(self.fmt("${70-2*$max(0,$PL-60)}"), "(70 minus 2 per level above 60)")

    def test_safety(self):
        for code in ("$999s1", "$/0;s1", "${1/0}", "${__import__('os')}", "$s9", "$f1"):
            self.assertEqual(self.fmt(code), UNKNOWN)

    def test_language(self):
        self.assertEqual(self.fmt("1 $lblue gem:blue gems;"), "1 blue gem")
        self.assertEqual(self.fmt("$n $lblue gem:blue gems;"), "2 blue gems")

    def test_art(self):
        self.assertEqual(icon_key("Item _01.TGA "), "item_01")
        self.assertEqual(icon_key("../bad?name"), "")
        for glyph in GLYPHS:
            self.assertIn("<svg", art("", glyph, {}))
        p = Application().fixture["profiles"]["vaelor"]
        self.assertIn("Fernweh slot symbol", gear(p, {}, False, "a"*32))
        self.assertIn("img", art("known", "shield", {"known"}))
