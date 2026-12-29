import unittest
from urllib.parse import parse_qs

from options import parse_args


class TestOptions(unittest.TestCase):
    def test_standalone_options_match_request_args(self):
        args = parse_qs("q&lang=fr&lang=de&add_comments=False", keep_blank_values=True)
        self.assertEqual(
            parse_args(args),
            {"quiet": True, "lang": "fr", "add_comments": False},
        )

    def test_scalar_options(self):
        self.assertEqual(
            parse_args({"q": "", "lang": "fr", "add_comments": "False"}),
            {"quiet": True, "lang": "fr", "add_comments": False},
        )
