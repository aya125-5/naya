import sys
import unittest
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_DIR))

from recommend_resources import recommend_resources
from recommendation_engine import RecommendationEngine


class RecommendationModuleTests(unittest.TestCase):

    def setUp(self):
        self.engine = RecommendationEngine()

    def test_all_categories(self):
        for category in self.engine.get_available_categories():
            result = recommend_resources(category)

            self.assertEqual(result["category"], category)
            self.assertIn("awareness_resources", result)
            self.assertIn("similar_cases", result)
            self.assertIn("support_organizations", result)

    def test_result_types(self):
        result = recommend_resources(
            "Deepfake & Image Manipulation"
        )

        self.assertIsInstance(result, dict)
        self.assertIsInstance(result["awareness_resources"], list)
        self.assertIsInstance(result["similar_cases"], list)
        self.assertIsInstance(result["support_organizations"], list)

    def test_invalid_category(self):
        with self.assertRaises(ValueError):
            recommend_resources("Unknown Category")

    def test_invalid_input_type(self):
        with self.assertRaises(ValueError):
            recommend_resources(123)

    def test_empty_category_input(self):
        with self.assertRaises(ValueError):
            recommend_resources("")

    def test_category_with_no_cases(self):
        result = recommend_resources(
            "Digital Safety & Awareness"
        )

        self.assertIsInstance(result["similar_cases"], list)

    def test_case_results_are_unique(self):
        for category in self.engine.get_available_categories():
            result = recommend_resources(category)
            case_ids = [
                case["Case_ID"]
                for case in result["similar_cases"]
            ]

            self.assertEqual(
                len(case_ids),
                len(set(case_ids))
            )


if __name__ == "__main__":
    unittest.main()
