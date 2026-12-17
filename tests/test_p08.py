import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "powerbi"
REPORT = PROJECT / "Traffic.Report/definition/pages"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Dashboard(unittest.TestCase):
    def setUp(self):
        self.model = read(PROJECT / "Traffic.SemanticModel/model.bim")["model"]

    def test_star_and_sources(self):
        self.assertEqual(len(self.model["tables"]), 8)
        self.assertEqual(len(self.model["relationships"]), 7)
        for link in self.model["relationships"]:
            self.assertEqual(link["fromTable"], "Luot")
            self.assertEqual(link["crossFilteringBehavior"], "oneDirection")
            self.assertEqual(link["fromColumn"], link["toColumn"])
        for table in self.model["tables"]:
            query = table["annotations"][0]["value"]
            source = "\n".join(table["partitions"][0]["source"]["expression"])
            self.assertIn(query, source)
            self.assertIn("MySQL.Database", source)
            self.assertIn("File.Contents", source)
            self.assertNotIn("password", source.lower())

    def test_layout_and_bindings(self):
        names = {(t["name"], f["name"]) for t in self.model["tables"]
                 for f in t["columns"] + t.get("measures", [])}
        pages = read(REPORT / "pages.json")["pageOrder"]
        self.assertEqual(len(pages), 3)
        codes = []
        for page in pages:
            path = REPORT / page
            visuals = list((path / "visuals").glob("*/visual.json"))
            self.assertEqual(len(visuals), 8)
            types, boxes = [], []
            for file in visuals:
                data = read(file)
                visual, pos = data["visual"], data["position"]
                types.append(visual["visualType"])
                if types[-1] not in ("slicer", "card"):
                    title = visual["visualContainerObjects"]["title"][0]["properties"]["text"]
                    codes.append(int(title["expr"]["Literal"]["Value"][1:3]))
                for role in visual["query"]["queryState"].values():
                    for projection in role["projections"]:
                        field = next(iter(projection["field"].values()))
                        self.assertIn((field["Expression"]["SourceRef"]["Entity"], field["Property"]), names)
                x, y = pos["x"], pos["y"]
                right, bottom = x + pos["width"], y + pos["height"]
                self.assertTrue(0 <= x < right <= 1440 and 0 <= y < bottom <= 900)
                for a, b, c, d in boxes:
                    self.assertTrue(right <= a or bottom <= b or x >= c or y >= d)
                boxes.append((x, y, right, bottom))
            self.assertEqual(types.count("slicer"), 3)
            self.assertEqual(types.count("card"), 1)
        self.assertEqual(sorted(codes), list(range(1, 13)))

    def test_desktop_results_match_mysql(self):
        sql, dax = [read(ROOT / f"reports/P0{n}.json") for n in (7, 8)]
        self.assertEqual(dax["source_sha256"], sql["source_sha256"])
        self.assertEqual(dax["kpi"], sql["kpi"])
        self.assertEqual(dax["filters"], {k: v["rows"] for k, v in sql["cases"].items()})
        self.assertEqual(dax["groups"], {k: v for k, v in sql["cases"]["all"]["by_code"].items()
                                          if k.startswith("BQ")})
