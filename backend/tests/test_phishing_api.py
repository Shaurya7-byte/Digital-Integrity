import unittest

from fastapi.testclient import TestClient
from main import app


client = TestClient(app)

ENDPOINT = "/api/v1/phishing/analyze"


class TestPhishingAPI(unittest.TestCase):

    def test_health(self):

        response = client.get("/health")

        self.assertEqual(response.status_code, 200)


    def test_legitimate_url(self):

        response = client.post(
            ENDPOINT,
            json={"url": "https://www.google.com"}
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["ml_prediction"]["classification"],
            "Legitimate"
        )


    def test_brand_impersonation(self):

        response = client.post(
            ENDPOINT,
            json={"url": "https://g00gle.example/login"}
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["ml_prediction"]["classification"],
            "Phishing"
        )

        self.assertTrue(
            data["domain_intelligence"]
            ["potential_brand_impersonation"]
        )

        self.assertEqual(
            data["assessment"],
            "Multiple Risk Indicators"
        )


    def test_conflicting_indicators(self):

        response = client.post(
            ENDPOINT,
            json={"url": "https://accounts.google.com"}
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["assessment"],
            "Conflicting Indicators"
        )


    def test_explainability(self):

        response = client.post(
            ENDPOINT,
            json={"url": "https://paypa1.example/login"}
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()["explainability"]

        self.assertEqual(data["method"], "TreeSHAP")

        self.assertTrue(data["additivity_verified"])

        self.assertEqual(
            len(data["top_contributions"]), 5
        )


    def test_model_configuration(self):

        response = client.post(
            ENDPOINT,
            json={"url": "https://www.google.com"}
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()["model_details"]

        self.assertEqual(data["model_version"], "3.0")

        self.assertEqual(data["features_used"], 36)

        self.assertEqual(data["threshold"], 0.59)

        self.assertEqual(
            data["decision_policy"],
            "separate_indicators_v1"
        )


    def test_score_range(self):

        response = client.post(
            ENDPOINT,
            json={"url": "https://example.org/about"}
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()["ml_prediction"]

        score = data["phishing_score"]

        self.assertGreaterEqual(score, 0)

        self.assertLessEqual(score, 1)

        self.assertFalse(
            data["is_calibrated_probability"]
        )


    def test_invalid_url(self):

        response = client.post(
            ENDPOINT,
            json={"url": "invalid-url"}
        )

        self.assertEqual(response.status_code, 400)


    def test_unsupported_protocol(self):

        response = client.post(
            ENDPOINT,
            json={"url": "ftp://example.com"}
        )

        self.assertEqual(response.status_code, 400)


    def test_empty_url(self):

        response = client.post(
            ENDPOINT,
            json={"url": ""}
        )

        self.assertEqual(response.status_code, 400)


    def test_missing_hostname(self):

        response = client.post(
            ENDPOINT,
            json={"url": "https://"}
        )

        self.assertEqual(response.status_code, 400)


    def test_invalid_port(self):

        response = client.post(
            ENDPOINT,
            json={"url": "https://example.com:99999"}
        )

        self.assertEqual(response.status_code, 400)


    def test_missing_request_field(self):

        response = client.post(
            ENDPOINT,
            json={}
        )

        self.assertEqual(response.status_code, 422)


    def test_invalid_data_type(self):

        response = client.post(
            ENDPOINT,
            json={"url": 12345}
        )

        self.assertEqual(response.status_code, 422)


    def test_oversized_url(self):

        response = client.post(
            ENDPOINT,
            json={
                "url": "https://example.com/" + "a" * 9000
            }
        )

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":

    unittest.main(verbosity=2)