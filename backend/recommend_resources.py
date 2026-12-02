from recommendation_engine import RecommendationEngine


_engine = None


def recommend_resources(category):
    """
    Return recommendations for a given category.

    Raises:
        ValueError: If the category or input type is invalid.
        FileNotFoundError: If required data files are missing.
    """
    global _engine

    if _engine is None:
        _engine = RecommendationEngine()

    return _engine.recommend(category)
