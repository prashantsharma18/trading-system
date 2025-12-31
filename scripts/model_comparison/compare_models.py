#!/usr/bin/env python3
"""
Model Comparison Script

Compare multiple MLflow model versions across different metrics:
- Training metrics (RMSE, MAE, correlation)
- Feature importance
- Hyperparameters
- Dataset characteristics
- Performance trends

Usage:
    python scripts/model_comparison/compare_models.py --model-name gbdt_nifty500
    python scripts/model_comparison/compare_models.py --model-name gbdt_nifty500 --versions 1 2 3
    python scripts/model_comparison/compare_models.py --experiment gbdt_nifty500_v3_full_ml --top-n 5
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

import argparse
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import json

import pandas as pd
import mlflow
from mlflow.tracking import MlflowClient
from tabulate import tabulate

from lib.mlflow_integration import MLflowTracker

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


class ModelComparator:
    """
    Compare MLflow model versions.
    """

    def __init__(self, mlflow_tracking_uri: str = "http://mlflow:5000"):
        """
        Initialize model comparator.

        Args:
            mlflow_tracking_uri: MLflow tracking server URI
        """
        self.tracker = MLflowTracker(tracking_uri=mlflow_tracking_uri)
        self.client = MlflowClient(tracking_uri=mlflow_tracking_uri)

    def get_model_versions(
        self,
        model_name: str,
        versions: Optional[List[str]] = None,
        stages: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get model versions for comparison.

        Args:
            model_name: MLflow registered model name
            versions: Specific version numbers to compare (None = all)
            stages: Filter by stages (e.g., ["Production", "Staging"])

        Returns:
            List of model version metadata dictionaries
        """
        all_versions = self.client.search_model_versions(f"name='{model_name}'")

        if not all_versions:
            logger.warning(f"No versions found for model: {model_name}")
            return []

        # Filter by specific versions
        if versions:
            all_versions = [v for v in all_versions if v.version in versions]

        # Filter by stages
        if stages:
            all_versions = [v for v in all_versions if v.current_stage in stages]

        # Sort by version number (descending)
        all_versions.sort(key=lambda x: int(x.version), reverse=True)

        logger.info(f"Found {len(all_versions)} versions for model {model_name}")

        return all_versions

    def get_run_metrics(self, run_id: str) -> Dict[str, Any]:
        """
        Get metrics from MLflow run.

        Args:
            run_id: MLflow run ID

        Returns:
            Dictionary of metrics and parameters
        """
        run = self.client.get_run(run_id)

        return {
            "metrics": dict(run.data.metrics),
            "params": dict(run.data.params),
            "tags": dict(run.data.tags),
            "start_time": datetime.fromtimestamp(run.info.start_time / 1000),
            "end_time": datetime.fromtimestamp(run.info.end_time / 1000) if run.info.end_time else None,
            "status": run.info.status,
            "artifact_uri": run.info.artifact_uri
        }

    def compare_versions(
        self,
        model_name: str,
        versions: Optional[List[str]] = None,
        stages: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        Compare multiple model versions.

        Args:
            model_name: MLflow registered model name
            versions: Specific version numbers to compare
            stages: Filter by stages

        Returns:
            DataFrame with comparison results
        """
        model_versions = self.get_model_versions(model_name, versions, stages)

        if not model_versions:
            return pd.DataFrame()

        comparison_data = []

        for mv in model_versions:
            run_data = self.get_run_metrics(mv.run_id)

            # Extract key metrics
            metrics = run_data["metrics"]
            params = run_data["params"]

            row = {
                "version": mv.version,
                "stage": mv.current_stage,
                "created_at": datetime.fromtimestamp(mv.creation_timestamp / 1000),
                "run_id": mv.run_id[:8],  # Shortened for display

                # Training metrics
                "train_rmse": metrics.get("train_rmse"),
                "val_rmse": metrics.get("val_rmse"),
                "correlation": metrics.get("correlation"),
                "overfitting_ratio": metrics.get("overfitting_ratio"),

                # Training metadata
                "num_samples": metrics.get("num_samples"),
                "num_features": metrics.get("num_features"),
                "training_time_sec": metrics.get("training_time_sec"),

                # Configuration
                "feature_version": params.get("feature_version"),
                "universe": params.get("universe"),
                "learning_rate": params.get("lgbm_params.learning_rate"),
                "num_leaves": params.get("lgbm_params.num_leaves"),

                # Other
                "description": mv.description if mv.description else ""
            }

            comparison_data.append(row)

        df = pd.DataFrame(comparison_data)

        # Sort by version descending
        if not df.empty:
            df = df.sort_values("version", ascending=False)

        return df

    def get_feature_importance_comparison(
        self,
        model_name: str,
        versions: Optional[List[str]] = None,
        top_n: int = 20
    ) -> Dict[str, pd.DataFrame]:
        """
        Compare feature importance across versions.

        Args:
            model_name: MLflow registered model name
            versions: Specific version numbers to compare
            top_n: Number of top features to show

        Returns:
            Dictionary mapping version -> feature importance DataFrame
        """
        model_versions = self.get_model_versions(model_name, versions)

        importance_data = {}

        for mv in model_versions:
            run = self.client.get_run(mv.run_id)

            # Try to download feature importance artifact
            try:
                artifact_path = f"runs:/{mv.run_id}/feature_importance/feature_importance.json"
                local_path = mlflow.artifacts.download_artifacts(artifact_path)

                with open(local_path, 'r') as f:
                    importance_dict = json.load(f)

                # Convert to DataFrame
                df = pd.DataFrame(
                    list(importance_dict.items()),
                    columns=["feature", "importance"]
                )
                df = df.sort_values("importance", ascending=False).head(top_n)
                df["version"] = mv.version

                importance_data[mv.version] = df

            except Exception as e:
                logger.warning(f"Could not load feature importance for version {mv.version}: {e}")

        return importance_data

    def print_comparison_report(
        self,
        model_name: str,
        versions: Optional[List[str]] = None,
        stages: Optional[List[str]] = None,
        show_feature_importance: bool = True
    ):
        """
        Print comprehensive comparison report.

        Args:
            model_name: MLflow registered model name
            versions: Specific version numbers to compare
            stages: Filter by stages
            show_feature_importance: Whether to show feature importance comparison
        """
        logger.info("=" * 100)
        logger.info(f"MODEL COMPARISON REPORT: {model_name}")
        logger.info("=" * 100)

        # Get comparison data
        df = self.compare_versions(model_name, versions, stages)

        if df.empty:
            logger.error("No model versions found for comparison")
            return

        logger.info(f"\nFound {len(df)} model versions\n")

        # Format for display
        display_df = df[[
            "version", "stage", "created_at",
            "train_rmse", "val_rmse", "correlation", "overfitting_ratio",
            "num_samples", "num_features", "training_time_sec",
            "feature_version", "universe"
        ]].copy()

        # Round numeric columns
        numeric_cols = ["train_rmse", "val_rmse", "correlation", "overfitting_ratio", "training_time_sec"]
        for col in numeric_cols:
            if col in display_df.columns:
                display_df[col] = display_df[col].round(4)

        # Format created_at
        display_df["created_at"] = pd.to_datetime(display_df["created_at"]).dt.strftime("%Y-%m-%d %H:%M")

        print("\n" + tabulate(display_df, headers="keys", tablefmt="grid", showindex=False))

        # Show best performing models
        logger.info("\n" + "=" * 100)
        logger.info("BEST PERFORMING MODELS")
        logger.info("=" * 100)

        if "val_rmse" in df.columns:
            best_rmse = df.nsmallest(3, "val_rmse")[["version", "stage", "val_rmse", "correlation"]]
            logger.info("\nTop 3 by Validation RMSE (lower is better):")
            print(tabulate(best_rmse, headers="keys", tablefmt="grid", showindex=False))

        if "correlation" in df.columns:
            best_corr = df.nlargest(3, "correlation")[["version", "stage", "correlation", "val_rmse"]]
            logger.info("\nTop 3 by Correlation (higher is better):")
            print(tabulate(best_corr, headers="keys", tablefmt="grid", showindex=False))

        if "overfitting_ratio" in df.columns:
            best_overfit = df.nsmallest(3, "overfitting_ratio")[["version", "stage", "overfitting_ratio", "val_rmse"]]
            logger.info("\nTop 3 by Overfitting Ratio (lower is better):")
            print(tabulate(best_overfit, headers="keys", tablefmt="grid", showindex=False))

        # Feature importance comparison
        if show_feature_importance:
            logger.info("\n" + "=" * 100)
            logger.info("FEATURE IMPORTANCE COMPARISON")
            logger.info("=" * 100)

            importance_data = self.get_feature_importance_comparison(model_name, versions, top_n=10)

            for version, df_imp in sorted(importance_data.items(), reverse=True):
                logger.info(f"\nVersion {version} - Top 10 Features:")
                df_display = df_imp[["feature", "importance"]].copy()
                df_display["importance"] = df_display["importance"].round(2)
                print(tabulate(df_display, headers="keys", tablefmt="grid", showindex=False))

        logger.info("\n" + "=" * 100)

    def export_comparison_csv(
        self,
        model_name: str,
        output_path: str,
        versions: Optional[List[str]] = None,
        stages: Optional[List[str]] = None
    ):
        """
        Export comparison to CSV file.

        Args:
            model_name: MLflow registered model name
            output_path: Output CSV file path
            versions: Specific version numbers to compare
            stages: Filter by stages
        """
        df = self.compare_versions(model_name, versions, stages)

        if df.empty:
            logger.error("No data to export")
            return

        df.to_csv(output_path, index=False)
        logger.info(f"Exported comparison to {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Compare MLflow model versions")
    parser.add_argument("--model-name", required=True, help="Model name (e.g., gbdt_nifty500)")
    parser.add_argument("--versions", nargs="+", help="Specific versions to compare (e.g., 1 2 3)")
    parser.add_argument("--stages", nargs="+", help="Filter by stages (e.g., Production Staging)")
    parser.add_argument("--top-n", type=int, default=5, help="Number of versions to show (default: 5)")
    parser.add_argument("--no-feature-importance", action="store_true", help="Skip feature importance comparison")
    parser.add_argument("--export-csv", help="Export to CSV file")
    parser.add_argument("--mlflow-uri", default="http://mlflow:5000", help="MLflow tracking URI")

    args = parser.parse_args()

    comparator = ModelComparator(mlflow_tracking_uri=args.mlflow_uri)

    # Print comparison report
    comparator.print_comparison_report(
        model_name=args.model_name,
        versions=args.versions,
        stages=args.stages,
        show_feature_importance=not args.no_feature_importance
    )

    # Export to CSV if requested
    if args.export_csv:
        comparator.export_comparison_csv(
            model_name=args.model_name,
            output_path=args.export_csv,
            versions=args.versions,
            stages=args.stages
        )


if __name__ == "__main__":
    main()
