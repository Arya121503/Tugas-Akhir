#!/usr/bin/env python3
"""
Model Trainer - Training ML model dari dataset aktif (latest.csv).

Metodologi DSR:
  Pembangunan Model → 7 kombinasi model (C1-C7):
    C1: Random Forest
    C2: XGBoost
    C3: CatBoost
    C4: Voting Regressor (RF + XGBoost)
    C5: Voting Regressor (RF + CatBoost)
    C6: Voting Regressor (XGBoost + CatBoost)
    C7: Voting Regressor (RF + XGBoost + CatBoost) ← model utama yang disimpan
  Evaluasi: RMSE, MAE, MAPE, R²

Digunakan oleh:
- Flask route /prediction/train_models_from_active
- Airflow DAG task train_models (via ops.airflow_cli)
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import sys
import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostRegressor

# Reconfigure stdout for Windows console emoji support
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
from sklearn.ensemble import RandomForestRegressor, VotingRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.inspection import permutation_importance
import xgboost as xgb

RANDOM_STATE = 42


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _evaluate(y_true, y_pred) -> dict:
    """Hitung semua metrik evaluasi sesuai metodologi DSR."""
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mae = float(mean_absolute_error(y_true, y_pred))
    mape = float(mean_absolute_percentage_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred))
    return {"rmse": rmse, "mae": mae, "mape": mape, "r2": r2}


class ModelTrainer:
    """
    Melatih 7 kombinasi model sesuai metodologi DSR:
      C1. Random Forest
      C2. XGBoost
      C3. CatBoost
      C4. Voting Regressor (RF + XGBoost)
      C5. Voting Regressor (RF + CatBoost)
      C6. Voting Regressor (XGBoost + CatBoost)
      C7. Voting Regressor (RF + XGBoost + CatBoost) ← model utama yang disimpan

    Artefak disimpan ke model/{tanah|bangunan}/ dengan timestamp.
    """

    def __init__(self, project_root: str | Path | None = None):
        self.project_root = Path(project_root) if project_root else _project_root()
        self.model_dir = self.project_root / "model"
        self.random_state = RANDOM_STATE

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def train_from_files(
        self,
        tanah_csv: str | Path | None = None,
        bangunan_csv: str | Path | None = None,
    ) -> dict:
        """
        Latih model dari path CSV yang diberikan.

        Returns:
            dict dengan keys: success, models_trained, errors, timestamp
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results: dict = {
            "success": True,
            "models_trained": [],
            "errors": [],
            "timestamp": timestamp,
        }

        if tanah_csv and Path(tanah_csv).exists():
            try:
                info = self._train_tanah(Path(tanah_csv), timestamp)
                results["models_trained"].append(info)
            except Exception as exc:
                results["errors"].append(f"tanah: {exc}")
                results["success"] = False

        if bangunan_csv and Path(bangunan_csv).exists():
            try:
                info = self._train_bangunan(Path(bangunan_csv), timestamp)
                results["models_trained"].append(info)
            except Exception as exc:
                results["errors"].append(f"bangunan: {exc}")
                results["success"] = False

        return results

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _save_artifacts(
        self,
        model_type: str,
        timestamp: str,
        model,
        scaler,
        features: list,
        encoders: dict,
        metadata: dict,
    ) -> Path:
        out_dir = self.model_dir / model_type
        out_dir.mkdir(parents=True, exist_ok=True)

        joblib.dump(model,    out_dir / f"rental_price_model_{timestamp}.pkl")
        joblib.dump(scaler,   out_dir / f"scaler_{timestamp}.pkl")
        joblib.dump(features, out_dir / f"features_{timestamp}.pkl")
        joblib.dump(encoders, out_dir / f"encoders_{timestamp}.pkl")

        meta_path = out_dir / f"metadata_{timestamp}.json"
        meta_path.write_text(
            json.dumps(metadata, ensure_ascii=True, indent=2), encoding="utf-8"
        )
        return out_dir

    def _build_models(self) -> dict:
        """
        Membangun 7 kombinasi model (C1-C7) untuk evaluasi yang lebih beragam.

        C1: Random Forest
        C2: XGBoost
        C3: CatBoost
        C4: Voting Regressor (RF + XGBoost)
        C5: Voting Regressor (RF + CatBoost)
        C6: Voting Regressor (XGBoost + CatBoost)
        C7: Voting Regressor (RF + XGBoost + CatBoost) ← model utama
        """
        rf = RandomForestRegressor(
            n_estimators=200,
            max_depth=None,
            min_samples_split=2,
            random_state=self.random_state,
            n_jobs=-1,
        )

        xgb_model = xgb.XGBRegressor(
            n_estimators=500,
            learning_rate=0.05,
            max_depth=6,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=self.random_state,
            verbosity=0,
        )

        catboost_model = CatBoostRegressor(
            iterations=1000,
            learning_rate=0.1,
            depth=6,
            random_state=self.random_state,
            verbose=False,
        )

        rf_xgb = VotingRegressor(
            estimators=[
                ("random_forest", rf),
                ("xgboost", xgb_model),
            ]
        )

        rf_cat = VotingRegressor(
            estimators=[
                ("random_forest", rf),
                ("catboost", catboost_model),
            ]
        )

        xgb_cat = VotingRegressor(
            estimators=[
                ("xgboost", xgb_model),
                ("catboost", catboost_model),
            ]
        )

        voting = VotingRegressor(
            estimators=[
                ("random_forest", rf),
                ("xgboost", xgb_model),
                ("catboost", catboost_model),
            ]
        )

        return {
            "C1_random_forest": rf,
            "C2_xgboost": xgb_model,
            "C3_catboost": catboost_model,
            "C4_rf_xgb": rf_xgb,
            "C5_rf_catboost": rf_cat,
            "C6_xgb_catboost": xgb_cat,
            "C7_voting": voting,
        }

    def _train_and_evaluate_all(
        self, X_train, X_test, y_train, y_test
    ) -> tuple[object, dict, dict]:
        """
        Latih 7 kombinasi model (C1-C7), evaluasi masing-masing, kembalikan:
          - voting_model  : model C7 Voting Regressor yang sudah di-fit
          - all_metrics   : dict perbandingan performa semua model (C1-C7)
          - best_metrics  : metrik C7 Voting Regressor (model utama)
        """
        models = self._build_models()
        all_metrics: dict = {}

        # Latih dan evaluasi setiap model (C1-C7)
        for name, m in models.items():
            print(f"  [train] Melatih {name}...")
            m.fit(X_train, y_train)
            y_pred = m.predict(X_test)
            all_metrics[name] = _evaluate(y_test, y_pred)
            print(
                f"  [eval]  {name}: R²={all_metrics[name]['r2']:.4f}  "
                f"MAPE={all_metrics[name]['mape']:.4f}  "
                f"RMSE={all_metrics[name]['rmse']:,.0f}"
            )

        voting_model = models["C7_voting"]
        best_metrics = all_metrics["C7_voting"]
        return voting_model, all_metrics, best_metrics

    # ------------------------------------------------------------------
    # Tanah
    # ------------------------------------------------------------------

    def _train_tanah(self, csv_path: Path, timestamp: str) -> dict:
        print(f"[trainer] Memulai training tanah dari {csv_path.name}")
        df = pd.read_csv(csv_path)
        df = df.dropna()

        target_col = "Sewa Per Bulan (Rp)"
        if target_col not in df.columns:
            alt = "Sewa per Bulan (Rp)"
            if alt in df.columns:
                df = df.rename(columns={alt: target_col})
            else:
                raise ValueError(
                    f"Kolom target '{target_col}' tidak ditemukan di dataset tanah"
                )

        # Normalise column names
        df = df.rename(columns={
            "NJOP (Rp/M²)":      "Njop (Rp/M²)",
            "NJOP (Rp/m²)":      "Njop (Rp/M²)",
            "Kepadatan Penduduk": "Kepadatan_Penduduk",
            "Kepadatan penduduk": "Kepadatan_Penduduk",
        })

        base_features = [
            "Kecamatan", "Njop (Rp/M²)", "Sertifikat", "Luas Tanah (M²)",
            "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan", "Kepadatan_Penduduk",
        ]
        base_features = [c for c in base_features if c in df.columns]

        # Feature engineering
        df["Total_Value"]    = df["Njop (Rp/M²)"] * df["Luas Tanah (M²)"]
        df["NJOP_Category"]  = pd.cut(
            df["Njop (Rp/M²)"],
            bins=[0, 2_000_000, 4_000_000, float("inf")],
            labels=[0, 1, 2],
        ).astype(int)

        features = base_features + ["Total_Value", "NJOP_Category"]
        categorical_cols = [
            c for c in
            ["Kecamatan", "Sertifikat", "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan"]
            if c in features
        ]

        X = df[features].copy()
        y = df[target_col]

        encoders: dict = {}
        for col in categorical_cols:
            enc = LabelEncoder()
            X[col] = enc.fit_transform(X[col].astype(str))
            encoders[col] = enc

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=self.random_state
        )
        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s  = scaler.transform(X_test)

        # Latih semua model, simpan Voting Regressor sebagai model utama
        voting_model, all_metrics, best_metrics = self._train_and_evaluate_all(
            X_train_s, X_test_s, y_train, y_test
        )

        print("  [importance] Menghitung Permutation Importance untuk tanah...")
        perm_importance = permutation_importance(
            voting_model, X_test_s, y_test, n_repeats=5, random_state=self.random_state
        )
        importances = perm_importance.importances_mean.tolist()

        feature_importance_list = sorted(
            [
                {"feature": feat, "importance": float(max(0.0, imp))}
                for feat, imp in zip(features, importances)
            ],
            key=lambda x: x["importance"],
            reverse=True,
        )

        metadata = {
            "model_info": {
                "name":           "VotingRegressor_Tanah",
                "description":    "Ensemble: Random Forest + XGBoost + CatBoost",
                "timestamp":      timestamp,
                "features_count": len(features),
            },
            # Metrik model utama (Voting Regressor) — dipakai oleh prediction_system.py
            "performance": {
                "test_r2":   best_metrics["r2"],
                "test_mape": best_metrics["mape"],
                "test_mae":  best_metrics["mae"],
                "test_rmse": best_metrics["rmse"],
            },
            "feature_importance": feature_importance_list,
            # Perbandingan semua model untuk keperluan evaluasi / laporan
            "model_comparison": {
                name: {
                    "r2":   m["r2"],
                    "mape": m["mape"],
                    "mae":  m["mae"],
                    "rmse": m["rmse"],
                }
                for name, m in all_metrics.items()
            },
            "data_info": {
                "total_samples":   len(df),
                "features_count":  len(features),
                "target_column":   target_col,
                "dataset_source":  str(csv_path),
            },
        }

        self._save_artifacts(
            "tanah", timestamp, voting_model, scaler, features, encoders, metadata
        )
        print(
            f"[trainer] Tanah selesai — Voting R²={best_metrics['r2']:.4f}  "
            f"MAPE={best_metrics['mape']:.4f}"
        )
        return {
            "model_type":  "tanah",
            "timestamp":   timestamp,
            "performance": metadata["performance"],
            "model_comparison": metadata["model_comparison"],
        }

    # ------------------------------------------------------------------
    # Bangunan
    # ------------------------------------------------------------------

    def _train_bangunan(self, csv_path: Path, timestamp: str) -> dict:
        print(f"[trainer] Memulai training bangunan dari {csv_path.name}")
        df = pd.read_csv(csv_path)
        df = df.dropna()

        target_col = "Sewa per Bulan (Rp)"
        if target_col not in df.columns:
            alt = "Sewa Per Bulan (Rp)"
            if alt in df.columns:
                df = df.rename(columns={alt: target_col})
            else:
                raise ValueError(
                    f"Kolom target '{target_col}' tidak ditemukan di dataset bangunan"
                )

        # Normalise column names
        df = df.rename(columns={
            "Luas Tanah (M²)":  "Luas Tanah (m²)",
            "Luas Bangunan (M²)": "Luas Bangunan (m²)",
            "Njop (Rp/M²)":     "NJOP (Rp/m²)",
            "NJOP (Rp/M²)":     "NJOP (Rp/m²)",
        })

        # Convert boolean-like columns
        for bool_col in ("Terjangkau Internet", "Hook"):
            if bool_col in df.columns:
                df[bool_col] = (
                    df[bool_col].map({"Ya": 1, "Tidak": 0}).fillna(df[bool_col])
                )
                df[bool_col] = pd.to_numeric(df[bool_col], errors="coerce").fillna(0)

        # Add defaults for columns not in dataset
        defaults = {
            "Kamar Tidur": 2, "Kamar Mandi": 1, "Daya Listrik (watt)": 1300,
            "Ruang Makan": 1, "Ruang Tamu": 1, "Kondisi Perabotan": "Furnished",
            "Hadap": "Timur", "Terjangkau Internet": 1, "Lebar Jalan (m)": 3.5,
            "Sumber Air": "PDAM", "Hook": 0, "Kondisi Properti": "Baik",
        }
        for col, val in defaults.items():
            if col not in df.columns:
                df[col] = val

        # Feature engineering
        df["Building_Efficiency"]    = df["Luas Bangunan (m²)"] / df["Luas Tanah (m²)"]
        df["Total_NJOP_Value"]       = df["NJOP (Rp/m²)"] * df["Luas Tanah (m²)"]
        df["Floor_Space_Efficiency"] = df["Luas Bangunan (m²)"] / df["Jumlah Lantai"]
        df["NJOP_Category"]          = pd.cut(
            df["NJOP (Rp/m²)"],
            bins=[0, 3_000_000, 5_000_000, float("inf")],
            labels=[0, 1, 2],
        ).astype(int)

        categorical_cols = [
            "Kecamatan", "Sertifikat", "Kondisi Perabotan", "Hadap",
            "Sumber Air", "Kondisi Properti", "Aksesibilitas", "Jenis Zona",
        ]
        numerical_cols = [
            "NJOP (Rp/m²)", "Luas Tanah (m²)", "Luas Bangunan (m²)", "Jumlah Lantai",
            "Kamar Tidur", "Kamar Mandi", "Daya Listrik (watt)", "Ruang Makan",
            "Ruang Tamu", "Terjangkau Internet", "Lebar Jalan (m)", "Hook",
            "Building_Efficiency", "Total_NJOP_Value", "Floor_Space_Efficiency",
            "NJOP_Category",
        ]

        categorical_cols = [c for c in categorical_cols if c in df.columns]
        numerical_cols   = [c for c in numerical_cols   if c in df.columns]
        features = categorical_cols + numerical_cols

        X = df[features].copy()
        y = df[target_col]

        encoders: dict = {}
        for col in categorical_cols:
            enc = LabelEncoder()
            X[col] = enc.fit_transform(X[col].astype(str))
            encoders[col] = enc

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=self.random_state
        )
        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s  = scaler.transform(X_test)

        # Latih semua model, simpan Voting Regressor sebagai model utama
        voting_model, all_metrics, best_metrics = self._train_and_evaluate_all(
            X_train_s, X_test_s, y_train, y_test
        )

        print("  [importance] Menghitung Permutation Importance untuk bangunan...")
        perm_importance = permutation_importance(
            voting_model, X_test_s, y_test, n_repeats=5, random_state=self.random_state
        )
        importances = perm_importance.importances_mean.tolist()

        feature_importance_list = sorted(
            [
                {"feature": feat, "importance": float(max(0.0, imp))}
                for feat, imp in zip(features, importances)
            ],
            key=lambda x: x["importance"],
            reverse=True,
        )

        metadata = {
            "model_info": {
                "name":           "VotingRegressor_Bangunan",
                "description":    "Ensemble: Random Forest + XGBoost + CatBoost",
                "timestamp":      timestamp,
                "features_count": len(features),
            },
            "performance": {
                "test_r2":   best_metrics["r2"],
                "test_mape": best_metrics["mape"],
                "test_mae":  best_metrics["mae"],
                "test_rmse": best_metrics["rmse"],
            },
            "feature_importance": feature_importance_list,
            "model_comparison": {
                name: {
                    "r2":   m["r2"],
                    "mape": m["mape"],
                    "mae":  m["mae"],
                    "rmse": m["rmse"],
                }
                for name, m in all_metrics.items()
            },
            "data_info": {
                "total_samples":   len(df),
                "features_count":  len(features),
                "target_column":   target_col,
                "dataset_source":  str(csv_path),
            },
        }

        self._save_artifacts(
            "bangunan", timestamp, voting_model, scaler, features, encoders, metadata
        )
        print(
            f"[trainer] Bangunan selesai — Voting R²={best_metrics['r2']:.4f}  "
            f"MAPE={best_metrics['mape']:.4f}"
        )
        return {
            "model_type":  "bangunan",
            "timestamp":   timestamp,
            "performance": metadata["performance"],
            "model_comparison": metadata["model_comparison"],
        }
