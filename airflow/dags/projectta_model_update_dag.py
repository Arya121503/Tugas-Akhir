from __future__ import annotations

import os
from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator


PROJECT_DIR = os.environ.get("PROJECT_DIR", "/opt/airflow/project")

# Optional sources for ingestion (can be local path, mounted folder, etc.)
TANAH_DATASET_SOURCE = os.environ.get("TANAH_DATASET_SOURCE")
BANGUNAN_DATASET_SOURCE = os.environ.get("BANGUNAN_DATASET_SOURCE")


with DAG(
    dag_id="projectta_model_update",
    description="Train/update ML models and write timestamped artifacts",
    start_date=datetime(2025, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    tags=["projectTA", "ml"],
) as dag:
    ingest_datasets = BashOperator(
        task_id="ingest_datasets",
        cwd=PROJECT_DIR,
        bash_command=(
             "python -m ops.airflow_cli ingest_datasets "
             "--tanah-source '${TANAH_DATASET_SOURCE:-}' "
             "--bangunan-source '${BANGUNAN_DATASET_SOURCE:-}'"
        ),
        env={
            "PYTHONPATH": PROJECT_DIR,
            **os.environ,
        },
    )

    train_models = BashOperator(
        task_id="train_models",
        cwd=PROJECT_DIR,
        bash_command="python -m ops.airflow_cli train_models",
        env={
            # Make local imports work if Airflow runs from another cwd.
            "PYTHONPATH": PROJECT_DIR,
            **os.environ,
        },
    )

    ingest_datasets >> train_models
