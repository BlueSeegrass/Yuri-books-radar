import unittest

from radar import rules
from radar.util import ascii_digits, extract_edition, extract_volume, is_month_end, make_book_id, parse_iso_date
from radar.sources.tongli import parse_yotei


class TitleParsingTests(unittest.TestCase):
    def test_edition_and_volume_limited_edition(self):
        clean, ed = extract_edition("上伊那牡丹，醉姿如百合 (首刷限定版) 04")
        self.assertEqual(ed, "首刷限定版")
        self.assertEqual(extract_volume(clean), ("上伊那牡丹，醉姿如百合", "4"))

    def test_fullwidth_paren_volume(self):
        clean, ed = extract_edition("我在意的對象並不是男人（４）")
        self.assertIsNone(ed)
        self.assertEqual(extract_volume(clean), ("我在意的對象並不是男人", "4"))

    def test_trailing_number_jp(self):
        self.assertEqual(extract_volume("私の百合はお仕事です！15"), ("私の百合はお仕事です！", "15"))

    def test_circled_volume(self):
        self.assertEqual(ascii_digits("②"), "2")

    def test_whole_volume(self):
        self.assertEqual(extract_volume("怪胎甜心 下"), ("怪胎甜心", "下"))

    def test_bracket_and_kanji_volume(self):
        self.assertEqual(extract_volume("全都是妳的錯-5完"), ("全都是妳的錯", "5"))
        clean, ed = extract_edition("志乃與戀(5)【 】（特裝版）")
        self.assertEqual(ed, "特裝版")
        self.assertEqual(extract_volume(clean), ("志乃與戀", "5"))

    def test_month_end(self):
        self.assertTrue(is_month_end(parse_iso_date("2027/01/31")))
        self.assertFalse(is_month_end(parse_iso_date("2027-01-18")))

    def test_make_id(self):
        self.assertEqual(make_book_id("tw", "上伊那牡丹，醉姿如百合", "4"), "tw:上伊那牡丹，醉姿如百合:4")


class RulesTests(unittest.TestCase):
    def test_yuri_preorder_is_instant(self):
        book = {"status": "preorder", "tags": ["yuri"], "date_provisional": False}
        reasons = rules.match_watch(book, {"tags": ["yuri"]})
        self.assertEqual(rules.event_level(book, reasons), "instant")

    def test_yuri_provisional_scheduled_is_digest(self):
        book = {"status": "scheduled", "tags": ["yuri"], "date_provisional": True}
        reasons = rules.match_watch(book, {"tags": ["yuri"]})
        self.assertEqual(rules.event_level(book, reasons), "digest")

    def test_announced_is_digest(self):
        book = {"status": "announced", "tags": ["yuri"], "date_provisional": False}
        reasons = rules.match_watch(book, {"tags": ["yuri"]})
        self.assertEqual(rules.event_level(book, reasons), "digest")

    def test_explicit_author_is_instant(self):
        book = {"status": "announced", "tags": ["yuri"], "author": "塀"}
        reasons = rules.match_watch(book, {"tags": ["yuri"], "authors": ["塀"]})
        self.assertIn("author:塀", reasons)
        self.assertEqual(rules.event_level(book, reasons), "instant")


class TongliFixtureTests(unittest.TestCase):
    HTML = """
    <html><body>
    <p>預定出書 12~1 月東立預定出書表</p>
    <table>
      <tr><td data-th="書名／集數">上伊那牡丹，醉姿如百合 4</td><td data-th="作者">塀</td><td data-th="系列">百合姬</td><td data-th="開數">32K</td><td data-th="定價">150</td><td data-th="備註"></td></tr>
      <tr><td data-th="書名／集數">怪胎甜心 上</td><td data-th="作者">久間 よよよ</td><td data-th="系列">紫界</td><td data-th="開數">32K</td><td data-th="定價">180</td><td data-th="備註"></td></tr>
    </table></body></html>"""

    def test_only_yuri_rows(self):
        items, stats = parse_yotei(self.HTML)
        self.assertEqual(stats["rows"], 2)
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual((it["title"], it["volume"], it["author"], it["publisher"], it["imprint"]), ("上伊那牡丹，醉姿如百合", "4", "塀", "東立", "百合姬"))
        self.assertEqual(it["status"], "announced")
        self.assertEqual(it["note"], "12~1月東立預定出書表")


if __name__ == "__main__":
    unittest.main()
