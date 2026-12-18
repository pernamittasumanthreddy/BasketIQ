from ml.prediction_engine import _make_classifier


def test_classifier_factory_supports_three_algorithms():
    for name in ["RandomForestClassifier", "GradientBoostingClassifier", "LogisticRegression"]:
        clf = _make_classifier(name)
        assert hasattr(clf, "fit")
        assert hasattr(clf, "predict")
