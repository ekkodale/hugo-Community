"""Hello World DAG - Simple test DAG."""

from datetime import datetime

from airflow import DAG  # type: ignore[import-untyped]
from airflow.sdk import task  # type: ignore[import-untyped]

with DAG(
    dag_id="hello_world",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    tags=["test"],
):

    @task  # type: ignore[misc]
    def hello():
        print("Hello, World!")
        return "done"

    hello()
