# SPDX-License-Identifier: Apache-2.0
import math
import unittest
from random import Random

from aegisflow_dr import twin
from aegisflow_dr.pipeline import InputRejected


def machine(seed=1, n=300, noise=0.1, curve=0.0, **change):
    """Three sensors driven by one load, a fourth on its own. ``change`` maps a sensor to f(record index, value)."""
    rng, rows = Random(seed), ["ts,a,b,c,lone"]
    for i in range(n):
        u = math.sin(i / 9 + seed) + rng.gauss(0, 0.3)
        row = {"a": 10 + u + rng.gauss(0, noise), "b": 50 + 5 * u + rng.gauss(0, 5 * noise),
               "c": 200 - 20 * u + curve * u * u + rng.gauss(0, 20 * noise), "lone": rng.gauss(0, 1)}
        cells = [change[k](i, v) if k in change else v for k, v in row.items()]
        rows.append("2026-01-%02dT%02d:%02d:00," % (1 + i // 1440, i // 60 % 24, i % 60)
                    + ",".join("" if v is None else "%.5f" % v for v in cells))
    return ("\n".join(rows) + "\n").encode()


def by_sensor(result):
    return {s["sensor"]: s for s in result["sensors"]}


def later(shift):
    return lambda i, v: v + (shift if i >= 150 else 0)


class TwinTest(unittest.TestCase):
    def test_a_healthy_file_agrees_and_a_sensor_on_its_own_has_no_twin(self):
        result = twin.describe([machine(1), machine(2)], machine(3))
        got = by_sensor(result)
        self.assertEqual({k: s["status"] for k, s in got.items()}, {"a": "agrees", "b": "agrees", "c": "agrees", "lone": "no_twin"})
        self.assertEqual((got["lone"]["reason"], got["lone"]["explained"]), ("no_related_sensor", None))
        self.assertIsNone(result["isolated"])
        self.assertEqual((got["a"]["judged"], result["records"], result["cut"], result["version"]), (300, 300, 0, "twin-v1"))
        self.assertGreater(got["a"]["explained"], 0.9)
        self.assertEqual(result, twin.describe([machine(1), machine(2)], machine(3)))

    def test_one_shifted_sensor_is_singled_out_with_its_size_and_place(self):
        for sensor, shift in (("a", 1.0), ("b", -5.0), ("c", 20.0)):
            result = twin.describe([machine(1), machine(2)], machine(3, **{sensor: later(shift)}))
            self.assertEqual(result["isolated"], sensor)
            found = by_sensor(result)[sensor]["departures"][0]
            self.assertLess(abs(found["first_record"] - 151), 60)
            self.assertEqual(found["last_record"], 300)
            self.assertGreater(found["mean_gap"] / shift, 0.5)

    def test_a_process_change_that_moves_all_sensors_is_no_departure(self):
        moved = machine(3, a=later(0.5), b=later(2.5), c=later(-10))
        self.assertEqual({s["status"] for s in twin.describe([machine(1), machine(2)], moved)["sensors"]}, {"agrees", "no_twin"})

    def test_with_two_related_sensors_nobody_can_tell_which(self):
        def two(payload):
            return "\n".join(",".join(line.split(",")[:3]) for line in payload.decode().splitlines()).encode()
        result = twin.describe([two(machine(1)), two(machine(2))], two(machine(3, a=later(1.0))))
        self.assertEqual([s["status"] for s in result["sensors"]], ["departs", "departs"])
        self.assertIsNone(result["isolated"])

    def test_two_wrong_sensors_are_not_blamed_on_one(self):
        result = twin.describe([machine(1), machine(2)], machine(3, a=later(0.9), b=later(-4.5)))
        self.assertGreater(sum(s["status"] == "departs" for s in result["sensors"]), 1)
        self.assertIsNone(result["isolated"])

    def test_records_outside_the_references_are_not_judged(self):
        far = machine(3, a=lambda i, v: v + 50, b=lambda i, v: v + 250, c=lambda i, v: v - 1000)
        got = by_sensor(twin.describe([machine(1), machine(2)], far))
        self.assertEqual((got["a"]["status"], got["a"]["judged"], got["a"]["departures"]), ("not_judged", 0, []))
        self.assertTrue(all(p[2] is None and p[1] is not None for p in got["a"]["points"]))

    def test_empty_cells_are_skipped_in_references_and_new_file(self):
        holes = {"b": lambda i, v: None if i % 7 == 0 else v}
        got = by_sensor(twin.describe([machine(1, **holes), machine(2)], machine(3, **holes)))
        self.assertEqual((got["b"]["status"], got["b"]["judged"]), ("agrees", 257))

    def test_a_curved_relation_gets_a_curved_twin(self):
        straight = by_sensor(twin.describe([machine(1), machine(2)], machine(3)))
        curved = by_sensor(twin.describe([machine(1, curve=-10), machine(2, curve=-10)], machine(3, curve=-10)))
        self.assertEqual({straight[k]["shape"] for k in "abc"}, {"line"})
        self.assertEqual((curved["c"]["shape"], curved["c"]["status"]), ("curve", "agrees"))

    def test_every_reason_for_no_twin(self):
        short = by_sensor(twin.describe([machine(1, n=80)], machine(3)))
        self.assertEqual(short["a"]["reason"], "too_few_records")
        # related over both files only because the second one lies higher: neither file predicts the other
        loud = {"noise": 3.0}
        weak = by_sensor(twin.describe([machine(1, **loud), machine(2, a=lambda i, v: v + 40, b=lambda i, v: v - 200, **loud)], machine(3)))
        self.assertIn("not_explained", {s.get("reason") for s in weak.values()})
        self.assertTrue(all(s["explained"] < twin.MIN_EXPLAINED for s in weak.values() if s.get("reason") == "not_explained"))
        # sparse cells leave no window half full
        thin = {k: (lambda i, v: v if i % 3 == 0 else None) for k in "abc"}
        self.assertEqual(by_sensor(twin.describe([machine(1, **thin), machine(2, **thin)], machine(3)))["a"]["reason"], "no_window")

    def test_the_effect_is_the_slope_between_levels_and_covers_it(self):
        effects = {(e["from"], e["to"]): e for e in twin.describe([machine(1), machine(2)], machine(3))["effects"]}
        self.assertEqual(set(effects), {(x, y) for x in "abc" for y in "abc" if x != y})
        self.assertAlmostEqual(effects["a", "b"]["slope"], 5, delta=0.3)
        self.assertAlmostEqual(effects["a", "c"]["slope"], -20, delta=1.2)
        for e in effects.values():
            self.assertTrue(e["low"] <= e["slope"] <= e["high"])

    def test_no_effect_without_enough_levels_or_movement(self):
        line = [float(i % 20) for i in range(400)]
        self.assertIsNone(twin._effect([{"a": line, "b": line}], "a", "b"))  # every block has the same mean
        self.assertIsNone(twin._effect([{"a": line[:100], "b": line[:100]}], "a", "b"))
        self.assertIsNone(twin._effect([{"a": [None] * 400, "b": line}], "a", "b"))
        one_step = [0.0] * 380 + [1.0] * 20  # without its last block nothing moves: the slope stands in
        self.assertEqual(twin._effect([{"a": one_step, "b": one_step}], "a", "b")["slope"], 1.0)

    def test_limits_and_input_errors(self):
        with self.assertRaises(InputRejected):
            twin.describe([], machine(1))
        wide = lambda seed: "\n".join([",".join(["ts"] + ["s%d" % i for i in range(10)])] + [
            ",".join(["2026-01-01T00:%02d:%02d" % (r // 60, r % 60)] + ["%.4f" % (math.sin(r / 9 + seed) * (i + 1)) for i in range(10)])
            for r in range(200)]).encode()
        result = twin.describe([wide(1), wide(2)], wide(3))
        self.assertEqual((result["cut"], len(result["sensors"])), (2, twin.MAX_SENSORS))
        self.assertTrue(all(len(s["inputs"]) <= twin.MAX_INPUTS for s in result["sensors"]))
        long = by_sensor(twin.describe([machine(1, n=900)], machine(3, n=900, a=lambda i, v: v + (3 if i == 500 else 0))))["a"]["points"]
        self.assertEqual(len(long), twin.POINTS)
        self.assertIn(501, [p[0] for p in long])  # drawing fewer points keeps the largest gap

    def test_a_flat_sensor_is_related_to_nothing(self):
        flat = {"b": lambda i, v: 7.0}
        self.assertEqual(by_sensor(twin.describe([machine(1, **flat)], machine(3)))["b"]["reason"], "no_related_sensor")


    def test_two_sensors_that_were_rarely_read_together_are_not_related(self):
        rare = {k: (lambda i, v, r=r: v if i % 10 == r else None) for r, k in enumerate("abc")}
        self.assertEqual(by_sensor(twin.describe([machine(1, **rare)], machine(3)))["a"]["reason"], "no_related_sensor")


if __name__ == "__main__":
    unittest.main()
