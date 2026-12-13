from functools import lru_cache

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.metrics import (
    recall_score, f1_score,
    roc_auc_score, average_precision_score
)
from sklearn.neighbors import KNeighborsClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier


BASE_URL = (
    "https://raw.githubusercontent.com/"
    "wesm/pydata-book/3rd-edition/datasets/titanic/"
)

NUMERIC = ["Age", "Fare", "SibSp", "Parch"]
CATEGORY = ["Pclass", "Sex", "Embarked", "Title"]


def prepare_data(df):
    df = df.copy()

    if "Name" in df.columns:
        df["Title"] = df["Name"].str.extract(
            r" ([A-Za-z]+)\.", expand=False
        )

    if "Title" not in df.columns:
        df["Title"] = "Rare"

    df["Title"] = df["Title"].replace({
        "Mlle": "Miss",
        "Ms": "Miss",
        "Mme": "Mrs"
    })

    df["Title"] = df["Title"].where(
        df["Title"].isin(["Mr", "Mrs", "Miss", "Master"]),
        "Rare"
    )

    return df[NUMERIC + CATEGORY]


def make_preprocessor():
    return ColumnTransformer([
        (
            "numeric",
            Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler())
            ]),
            NUMERIC
        ),
        (
            "category",
            Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=False
                ))
            ]),
            CATEGORY
        )
    ])


def evaluate_predictions(y, pred, prob):
    return {
        "Recall": float(recall_score(y, pred, zero_division=0)),
        "F1": float(f1_score(y, pred, zero_division=0)),
        "AUROC": float(roc_auc_score(y, prob)),
        "PRAUC_AP": float(average_precision_score(y, prob))
    }


@lru_cache(maxsize=1)
def train_models():
    df = pd.read_csv(BASE_URL + "train.csv")

    X = prepare_data(df)
    y = df["Survived"]

    models = {
        "KNN": KNeighborsClassifier(n_neighbors=5),

        "Logistic Regression": LogisticRegression(
            max_iter=1000, random_state=42
        ),

        "Naive Bayes": GaussianNB(),

        "Decision Tree": DecisionTreeClassifier(
            max_depth=5, random_state=42
        ),

        "Random Forest": RandomForestClassifier(
            n_estimators=200, random_state=42
        ),

        "XGBoost": XGBClassifier(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.05,
            eval_metric="logloss",
            random_state=42,
            n_jobs=1
        )
    }

    cv = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=42
    )

    scoring = {
        "Recall": "recall",
        "F1": "f1",
        "AUROC": "roc_auc",
        "PRAUC_AP": "average_precision"
    }

    results = []
    pipelines = {}

    for name, model in models.items():

        pipe = Pipeline([
            ("preprocessing", make_preprocessor()),
            ("model", model)
        ])

        scores = cross_validate(
            pipe, X, y,
            cv=cv,
            scoring=scoring,
            error_score="raise"
        )

        row = {"Model": name}

        for metric in scoring:
            row[metric] = float(
                scores[f"test_{metric}"].mean()
            )

        results.append(row)
        pipelines[name] = pipe

    results = sorted(
        results,
        key=lambda row: row["F1"],
        reverse=True
    )

    best_name = results[0]["Model"]
    best_model = pipelines[best_name]
    best_model.fit(X, y)

    test = pd.read_csv(BASE_URL + "test.csv")
    reference = pd.read_csv(
        BASE_URL + "genderclassmodel.csv"
    )

    test = test.merge(reference, on="PassengerId")

    X_test = prepare_data(test)
    y_test = test["Survived"]

    pred = best_model.predict(X_test)
    prob = best_model.predict_proba(X_test)[:, 1]

    return {
        "model": best_model,
        "best_name": best_name,
        "comparison": results,
        "reference_metrics": evaluate_predictions(
            y_test, pred, prob
        )
    }


def get_metrics():
    result = train_models()

    return {
        "best_model": result["best_name"],
        "comparison": result["comparison"],
        "reference_metrics": result["reference_metrics"],
        "evaluation_note": (
            "Test comparison uses genderclassmodel.csv "
            "reference predictions, not verified survival labels."
        ),
        "selection_metric": "Cross-validation F1",
        "cv_folds": 5
    }


def predict_survival(data):
    result = train_models()
    model = result["model"]

    X = prepare_data(pd.DataFrame([data]))

    pred = int(model.predict(X)[0])
    prob = float(model.predict_proba(X)[0, 1])

    return {
        "model": result["best_name"],
        "prediction": pred,
        "result": "Survived" if pred == 1 else "Deceased",
        "survival_probability": round(prob * 100, 2)
    }