import unittest

from services.domain_analysis import analyze_domain


class TestDomainAnalysis(unittest.TestCase):

    def test_official_domain(self):

        result = analyze_domain("https://google.com")

        self.assertTrue(result["is_trusted_domain"])
        self.assertFalse(result["potential_brand_impersonation"])

    def test_official_login(self):

        result = analyze_domain("https://github.com/login")

        self.assertTrue(result["is_trusted_domain"])
        self.assertFalse(result["potential_brand_impersonation"])

    def test_official_subdomain(self):

        result = analyze_domain("https://accounts.google.com")

        self.assertTrue(result["is_trusted_domain"])
        self.assertFalse(result["has_misleading_subdomain"])

    def test_character_substitution(self):

        result = analyze_domain("https://g00gle.example")

        self.assertTrue(result["has_homoglyph_match"])
        self.assertTrue(result["potential_brand_impersonation"])

    def test_unicode_homoglyph(self):

        result = analyze_domain("https://gооgle.example")

        self.assertTrue(result["has_homoglyph_match"])

    def test_punycode(self):

        hostname = "gооgle.example".encode("idna").decode("ascii")

        result = analyze_domain("https://" + hostname)

        self.assertTrue(result["has_homoglyph_match"])

    def test_misleading_subdomain(self):

        result = analyze_domain("https://google.login.example")

        self.assertTrue(result["has_misleading_subdomain"])
        self.assertTrue(result["potential_brand_impersonation"])

    def test_brand_token(self):

        result = analyze_domain("https://google-verify.example")

        self.assertTrue(result["has_brand_token_match"])
        self.assertTrue(result["potential_brand_impersonation"])

    def test_typographical_similarity(self):

        result = analyze_domain("https://gooogle.example")

        self.assertTrue(result["potential_brand_impersonation"])

    def test_unrelated_domain(self):

        result = analyze_domain("https://example.org")

        self.assertFalse(result["potential_brand_impersonation"])

    def test_unknown_domain_not_trusted(self):

        result = analyze_domain("https://example.org")

        self.assertFalse(result["is_trusted_domain"])

    def test_detection_reasons(self):

        result = analyze_domain("https://g00gle.example")

        self.assertGreater(len(result["detection_reasons"]), 0)
        self.assertIn("google", result["matched_brands"])


if __name__ == "__main__":
    unittest.main()