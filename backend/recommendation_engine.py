
import json
from pathlib import Path

import pandas as pd


class RecommendationEngine:

    CATEGORIES = [
        "Cyber Blackmail & Sexual Extortion",
        "Cyber Harassment & Online Threats",
        "Deepfake & Image Manipulation",
        "Account Hacking & Identity Theft",
        "Privacy & Data Protection",
        "Non-consensual Image Sharing",
        "Digital Safety & Awareness"
    ]

    REQUIRED_COLUMNS = {
        "awareness": [
            "Resource_ID",
            "Title",
            "Primary_Category",
            "Description",
            "Safety_Steps",
            "Source_URL"
        ],
        "cases": [
            "Case_ID",
            "Case_Title",
            "Primary_Category",
            "Secondary_Categories",
            "Case_Summary",
            "Lessons_Learned"
        ],
        "support": [
            "Support_ID",
            "Organization_Name",
            "Primary_Category",
            "Relevant_Categories",
            "Description",
            "Contact_Info",
            "Website_URL"
        ]
    }

    def __init__(self, data_dir=None):

        if data_dir is None:
            data_dir = Path(__file__).resolve().parent / "data"

        self.data_dir = Path(data_dir)

        self.awareness_file = (
            self.data_dir / "awareness_resources.csv"
        )
        self.cases_file = (
            self.data_dir / "documented_cases.csv"
        )
        self.support_file = (
            self.data_dir / "support_resources.csv"
        )
        self.mapping_file = (
            self.data_dir / "support_category_map.json"
        )

        self._check_files()

        self.awareness_df = pd.read_csv(
            self.awareness_file
        )

        self.cases_df = pd.read_csv(
            self.cases_file
        )

        self.support_df = pd.read_csv(
            self.support_file
        )

        with open(
            self.mapping_file,
            "r",
            encoding="utf-8"
        ) as file:
            self.support_category_map = json.load(file)

        self._validate_columns()
        self._validate_mapping()

    def _check_files(self):

        required_files = [
            self.awareness_file,
            self.cases_file,
            self.support_file,
            self.mapping_file
        ]

        missing_files = [
            str(file)
            for file in required_files
            if not file.exists()
        ]

        if missing_files:
            raise FileNotFoundError(
                "Required project files are missing: "
                + ", ".join(missing_files)
            )

    def _validate_columns(self):

        datasets = {
            "awareness": self.awareness_df,
            "cases": self.cases_df,
            "support": self.support_df
        }

        for name, dataframe in datasets.items():

            missing_columns = [
                column
                for column in self.REQUIRED_COLUMNS[name]
                if column not in dataframe.columns
            ]

            if missing_columns:
                raise ValueError(
                    f"{name} dataset is missing columns: "
                    f"{missing_columns}"
                )

    def _validate_mapping(self):

        valid_support_ids = set(
            self.support_df["Support_ID"].dropna().astype(str)
        )

        for support_id, mapped_categories in (
            self.support_category_map.items()
        ):

            if support_id not in valid_support_ids:
                raise ValueError(
                    f"Unknown Support_ID in mapping: {support_id}"
                )

            invalid_categories = [
                category
                for category in mapped_categories
                if category not in self.CATEGORIES
            ]

            if invalid_categories:
                raise ValueError(
                    f"Invalid categories for {support_id}: "
                    f"{invalid_categories}"
                )

    def get_available_categories(self):
        return self.CATEGORIES.copy()

    def resolve_category(self, user_category):

        if not isinstance(user_category, str):
            raise ValueError(
                "Category must be provided as text."
            )

        normalized_input = user_category.strip().casefold()

        for category in self.CATEGORIES:
            if category.casefold() == normalized_input:
                return category

        raise ValueError(
            "Unknown category. Available categories are: "
            + "; ".join(self.CATEGORIES)
        )

    def get_data_summary(self):

        return {
            "awareness_resources": len(self.awareness_df),
            "documented_cases": len(self.cases_df),
            "support_organizations": len(self.support_df),
            "categories": len(self.CATEGORIES)
        }

    def recommend_awareness(self, user_category):

        category = self.resolve_category(user_category)

        recommendations = self.awareness_df[
            self.awareness_df["Primary_Category"].astype(str).str.strip()
            == category
        ].copy()

        columns = [
            "Resource_ID",
            "Title",
            "Description",
            "Safety_Steps",
            "Content_Type",
            "Source_URL"
        ]

        recommendations = recommendations[columns]

        return recommendations.reset_index(drop=True)

    def recommend_cases(self, user_category):

        category = self.resolve_category(user_category)

        primary_match = (
            self.cases_df["Primary_Category"]
            .fillna("")
            .astype(str)
            .str.strip()
            == category
        )

        secondary_match = (
            self.cases_df["Secondary_Categories"]
            .fillna("")
            .astype(str)
            .apply(
                lambda value: category in [
                    item.strip()
                    for item in value.split(";")
                    if item.strip()
                ]
            )
        )

        recommendations = self.cases_df[
            primary_match | secondary_match
        ].copy()

        columns = [
            "Case_ID",
            "Case_Title",
            "Primary_Category",
            "Secondary_Categories",
            "Case_Summary",
            "Lessons_Learned",
            "Source_Name",
            "Source_URL",
            "Case_Type"
        ]

        recommendations = recommendations[columns]

        return recommendations.drop_duplicates(
            subset=["Case_ID"]
        ).reset_index(drop=True)

    def recommend_support(self, user_category):

        category = self.resolve_category(user_category)

        matching_ids = [
            support_id
            for support_id, categories in self.support_category_map.items()
            if category in categories
        ]

        recommendations = self.support_df[
            self.support_df["Support_ID"].astype(str).isin(matching_ids)
        ].copy()

        columns = [
            "Support_ID",
            "Organization_Name",
            "Support_Type",
            "Description",
            "Contact_Info",
            "Website_URL",
            "Country"
        ]

        recommendations = recommendations[columns]

        return recommendations.drop_duplicates(
            subset=["Support_ID"]
        ).reset_index(drop=True)

    def recommend(self, user_category):

        category = self.resolve_category(user_category)

        awareness_results = self.recommend_awareness(category)
        case_results = self.recommend_cases(category)
        support_results = self.recommend_support(category)

        return {
            "category": category,
            "awareness_resources": awareness_results.to_dict(orient="records"),
            "similar_cases": case_results.to_dict(orient="records"),
            "support_organizations": support_results.to_dict(orient="records")
        }
