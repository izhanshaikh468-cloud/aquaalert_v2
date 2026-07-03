# train_model.py
# Trains two classifiers on the labeled water-issue dataset:
#   1. issue_model     -> predicts issue_type (Contamination, Leakage, etc.)
#   2. severity_model   -> predicts severity (Critical, High, Medium, Low)
# Both share one TF-IDF vectorizer. Run this once before starting app.py.

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
from train_data import data

texts = [row[0] for row in data]
issue_types = [row[1] for row in data]
severities = [row[2] for row in data]

vectorizer = TfidfVectorizer(
    lowercase=True, stop_words="english", ngram_range=(1, 2), max_features=2000
)
X = vectorizer.fit_transform(texts)

# ---- Quick train/test split just to sanity-check accuracy ----
X_train, X_test, y_train, y_test = train_test_split(X, issue_types, test_size=0.2, random_state=42)
issue_model = LogisticRegression(max_iter=1000)
issue_model.fit(X_train, y_train)
print(f"Issue Type Accuracy: {accuracy_score(y_test, issue_model.predict(X_test)):.2f}")

X_train2, X_test2, y_train2, y_test2 = train_test_split(X, severities, test_size=0.2, random_state=42)
severity_model = LogisticRegression(max_iter=1000)
severity_model.fit(X_train2, y_train2)
print(f"Severity Accuracy: {accuracy_score(y_test2, severity_model.predict(X_test2)):.2f}")

# ---- Refit on FULL dataset before saving (small dataset -> use every sample) ----
issue_model_full = LogisticRegression(max_iter=1000).fit(X, issue_types)
severity_model_full = LogisticRegression(max_iter=1000).fit(X, severities)

joblib.dump(vectorizer, "vectorizer.pkl")
joblib.dump(issue_model_full, "issue_model.pkl")
joblib.dump(severity_model_full, "severity_model.pkl")

print("\n✅ Saved: vectorizer.pkl, issue_model.pkl, severity_model.pkl")
