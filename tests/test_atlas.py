import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import address, bank_links, clean, geolocate, osm_objects, parse_address
from collect import parse_jobs


class TestAtlas(unittest.TestCase):
    def test_public_identifiers(self):
        from build import label_id, public_employer
        label = public_employer("ИП Тестовый предприниматель")
        self.assertNotIn("Тестовый", label)
        self.assertEqual(label, public_employer(label))
        self.assertTrue(label_id("12345678901").isalpha())

    def test_duplicates(self):
        row = dict(
            city="Казань",
            company="Завод",
            title="Токарь",
            date="2026-11-25",
            pay=0,
            address="Казань, Мира, 10",
            url="https://centrrabota.ru/vacancies/",
        )
        bad = dict(row, title="[wordlim: 200] Crawled: 1 day ago; Токарь")
        jobs, audit = clean([bad, row], "2026-11-30", {"Казань": [55, 49]}, True)
        self.assertEqual(
            (len(jobs), jobs[0]["title"], jobs[0]["pay"], audit[0][2]),
            (1, "Токарь", None, "повтор"),
        )

    def test_address(self):
        self.assertEqual(
            parse_address(
                "г. Елабуга, Болгар улица, 2А, Россия, г. Елабуга, ул. Болгар, д 2a", "Елабуга"
            ),
            ("улицаболгар", "2а"),
        )
        self.assertEqual(
            parse_address("г Казань, ул. Тихая, дом: Д. 12/1", "Казань"), ("улицатихая", "12/1")
        )
        self.assertNotEqual(
            parse_address("Елабуга, проспект Мира 35", "Елабуга"),
            parse_address("Елабуга, проспект Мира 35Б", "Елабуга"),
        )
        self.assertNotIn("телефон", address("Казань, Мира, 1, телефон +7(000)0000000"))

    def test_ambiguity(self):
        j = dict(city="Казань", address="Казань, Мира улица, 9", company="ООО ПРИМЕР")
        h = ["улица Мира", "9", 55, 49, "Казань", "w19"]
        o = [2, "Пример", 55.0002, 49, "", "n123", "supermarket", "Казань"]
        for houses, status in [([], "нет дома"), ([h, h], "несколько домов"), ([h], "кандидат")]:
            geolocate([j], houses, [o], {"Казань": [55, 49]})
            self.assertEqual(j["status"], status)
        self.assertEqual(j["matches"][0]["osm"], "n123")

    def test_centre(self):
        node = [5, "A", 55, 49, "", "n15", "town"]
        way = [5, "A", 55, 49.05, "", "w12", "town"]
        for data in ([node, way], [way, node]):
            self.assertEqual(osm_objects(data)[1]["A"], [55, 49])

    def test_source(self):
        raw = '<table><tr><td><a href="/vacancies/vacancy/test_101">Повaр</a></td><td>А &amp; Б</td><td>город</td><td>2026-09-10</td><td>от 50 000</td></tr></table>'
        row = next(parse_jobs(raw, "город", "https://centrrabota.ru"))
        self.assertEqual((row["id"], row["company"], row["pay"]), ("cr-101", "А & Б", 50000))

    def test_bank(self):
        bank = [0, "Тест", 55, 49, "", "n15", "bank", "A"]
        self.assertEqual(
            bank_links([bank], [dict(name='АО "Тест"', number="111")])["n15"]["method"], "название"
        )
        self.assertEqual(bank_links([bank], [dict(name="Тест1", number="111")]), {})


if __name__ == "__main__":
    unittest.main()
