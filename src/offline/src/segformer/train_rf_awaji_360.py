import pandas as pd
import joblib

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score

# =====================
# ファイル
# =====================
TRAIN_CSV = "../../data/awaji_360_train.csv"
MODEL_PATH = "../../data/rf_awaji_360.pkl"

# =====================
# データ読み込み
# =====================
df = pd.read_csv(TRAIN_CSV)

# 学習に使わない列
drop_cols = [
    "link_id",
    "image_id_seg",
    "image_id_clip",
    "sea_visible",
]

X = df.drop(columns=drop_cols)
y = df["sea_visible"]

# =====================
# モデル
# =====================
rf = RandomForestClassifier(
    n_estimators=200,
    random_state=42
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

scores = cross_val_score(
    rf,
    X,
    y,
    cv=cv,
    scoring="roc_auc"
)

print("ROC-AUC:")
print(scores)
print("mean:", scores.mean())

rf.fit(X, y)

joblib.dump(rf, MODEL_PATH)

print("saved:", MODEL_PATH)