"""
Market regime detection using Hidden Markov Models.

Identifies distinct market states (bull, bear, high volatility, low volatility)
to help strategies adapt to changing market conditions.
"""

import logging
from typing import Optional, Tuple
from datetime import datetime
import pickle

import polars as pl
import numpy as np
from hmmlearn import hmm

logger = logging.getLogger(__name__)


class RegimeDetector:
    """
    Detect market regimes using Hidden Markov Models.

    The HMM learns patterns in returns and volatility to identify
    distinct market states without being explicitly told what they are.
    """

    def __init__(self, n_states: int = 4):
        """
        Initialize regime detector.

        Args:
            n_states: Number of hidden states (default 4: bull, bear, high vol, low vol)
        """
        self.n_states = n_states
        self.model: Optional[hmm.GaussianHMM] = None
        self.feature_means: Optional[np.ndarray] = None
        self.feature_stds: Optional[np.ndarray] = None

    def prepare_features(self, df: pl.DataFrame) -> np.ndarray:
        """
        Prepare features for HMM training.

        Uses returns and volatility as the main indicators of regime.

        Args:
            df: DataFrame with return and volatility columns

        Returns:
            Feature matrix (n_samples, n_features)
        """
        features = []

        # Daily returns
        if "return_1d" in df.columns:
            features.append(df["return_1d"].fill_null(0.0).to_numpy())

        # Volatility
        if "volatility_20d" in df.columns:
            features.append(df["volatility_20d"].fill_null(0.0).to_numpy())

        # Volume ratio (trading activity)
        if "volume_ratio_20d" in df.columns:
            features.append(df["volume_ratio_20d"].fill_null(1.0).to_numpy())

        # VIX level if available
        if "volatility_level" in df.columns:
            features.append(df["volatility_level"].fill_null(15.0).to_numpy())

        if not features:
            raise ValueError("No suitable features found for regime detection")

        # Stack features (n_samples, n_features)
        X = np.column_stack(features)

        # Remove rows with NaN
        valid_rows = ~np.isnan(X).any(axis=1)
        X = X[valid_rows]

        logger.info(f"Prepared {X.shape[0]} samples with {X.shape[1]} features")

        return X

    def normalize_features(self, X: np.ndarray, fit: bool = True) -> np.ndarray:
        """
        Normalize features to zero mean and unit variance.

        Args:
            X: Feature matrix
            fit: If True, calculate mean/std. If False, use stored values.

        Returns:
            Normalized feature matrix
        """
        if fit:
            self.feature_means = X.mean(axis=0)
            self.feature_stds = X.std(axis=0)

        if self.feature_means is None or self.feature_stds is None:
            raise ValueError("Must fit normalization first")

        # Avoid division by zero
        stds = np.where(self.feature_stds == 0, 1.0, self.feature_stds)

        X_normalized = (X - self.feature_means) / stds

        return X_normalized

    def fit(self, df: pl.DataFrame, n_iter: int = 100, random_state: int = 42) -> 'RegimeDetector':
        """
        Fit HMM to market data to learn regimes.

        Args:
            df: DataFrame with return and volatility features
            n_iter: Number of EM iterations
            random_state: Random seed for reproducibility

        Returns:
            Self (for method chaining)
        """
        logger.info(f"Fitting HMM with {self.n_states} states")

        # Prepare features
        X = self.prepare_features(df)

        # Normalize
        X_normalized = self.normalize_features(X, fit=True)

        # Create and fit HMM
        self.model = hmm.GaussianHMM(
            n_components=self.n_states,
            covariance_type="full",
            n_iter=n_iter,
            random_state=random_state,
            init_params="stmc",  # Initialize start, transition, means, covars
            params="stmc"  # Update all parameters
        )

        self.model.fit(X_normalized)

        logger.info(f"HMM fitted successfully. Converged: {self.model.monitor_.converged}")

        # Try to compute log likelihood, but skip if model is invalid
        try:
            log_likelihood = self.model.score(X_normalized)
            logger.info(f"Log likelihood: {log_likelihood:.2f}")
        except ValueError as e:
            logger.warning(f"Could not compute log likelihood: {e}")
            logger.warning("This typically happens with insufficient training data.")

        # Log regime characteristics
        self._log_regime_characteristics()

        return self

    def _log_regime_characteristics(self):
        """Log the learned characteristics of each regime."""
        if self.model is None:
            return

        logger.info("Learned regime characteristics:")

        for i in range(self.n_states):
            mean = self.model.means_[i]

            # Denormalize means for interpretation
            if self.feature_means is not None and self.feature_stds is not None:
                actual_mean = mean * self.feature_stds + self.feature_means
            else:
                actual_mean = mean

            logger.info(f"  State {i}: mean features = {actual_mean}")

    def predict(self, df: pl.DataFrame) -> np.ndarray:
        """
        Predict regime for each time period.

        Args:
            df: DataFrame with features

        Returns:
            Array of regime labels (0 to n_states-1)
        """
        if self.model is None:
            raise ValueError("Model must be fitted before prediction")

        # Prepare and normalize features
        X = self.prepare_features(df)
        X_normalized = self.normalize_features(X, fit=False)

        # Predict regime
        regimes = self.model.predict(X_normalized)

        logger.info(f"Predicted regimes for {len(regimes)} periods")

        return regimes

    def predict_proba(self, df: pl.DataFrame) -> np.ndarray:
        """
        Predict regime probabilities for each time period.

        Returns a probability distribution over states rather than
        a single state, which is more informative.

        Args:
            df: DataFrame with features

        Returns:
            Array of shape (n_samples, n_states) with probabilities
        """
        if self.model is None:
            raise ValueError("Model must be fitted before prediction")

        # Prepare and normalize features
        X = self.prepare_features(df)
        X_normalized = self.normalize_features(X, fit=False)

        # Get posterior probabilities
        proba = self.model.predict_proba(X_normalized)

        logger.info(f"Predicted regime probabilities for {len(proba)} periods")

        return proba

    def add_regime_to_dataframe(self, df: pl.DataFrame) -> pl.DataFrame:
        """
        Add regime predictions to DataFrame.

        Args:
            df: DataFrame with features

        Returns:
            DataFrame with regime columns added
        """
        # Get regime probabilities
        proba = self.predict_proba(df)

        # Add probability for each regime
        for i in range(self.n_states):
            df = df.with_columns([
                pl.lit(proba[:, i].tolist()).alias(f"regime_{i}_prob")
            ])

        # Also add the most likely regime
        regimes = proba.argmax(axis=1)
        df = df.with_columns([
            pl.lit(regimes.tolist()).alias("regime_most_likely")
        ])

        logger.info(f"Added {self.n_states + 1} regime columns")

        return df

    def interpret_regimes(self, df: pl.DataFrame) -> dict:
        """
        Interpret what each regime represents based on characteristics.

        Args:
            df: DataFrame with regime predictions

        Returns:
            Dict mapping regime number to interpretation
        """
        if self.model is None:
            raise ValueError("Model must be fitted first")

        interpretations = {}

        # Get regime predictions
        regimes = self.predict(df)

        # Analyze characteristics of each regime
        for i in range(self.n_states):
            # Get periods in this regime
            regime_mask = (regimes == i)

            if regime_mask.sum() == 0:
                interpretations[i] = "Unknown (no samples)"
                continue

            # Calculate average characteristics
            avg_return = df.filter(pl.lit(regime_mask))["return_1d"].mean() if "return_1d" in df.columns else 0.0
            avg_vol = df.filter(pl.lit(regime_mask))["volatility_20d"].mean() if "volatility_20d" in df.columns else 0.0

            # Classify regime
            if avg_return > 0.001 and avg_vol < 0.015:
                interpretation = "Bull Market (positive returns, low vol)"
            elif avg_return < -0.001 and avg_vol > 0.025:
                interpretation = "Bear Market (negative returns, high vol)"
            elif avg_vol > 0.025:
                interpretation = "High Volatility (turbulent)"
            elif avg_vol < 0.015:
                interpretation = "Low Volatility (calm)"
            else:
                interpretation = "Neutral (mixed signals)"

            interpretations[i] = interpretation

            logger.info(f"Regime {i}: {interpretation}")
            logger.info(f"  Avg return: {avg_return:.4f}, Avg vol: {avg_vol:.4f}")

        return interpretations

    def save(self, filepath: str):
        """
        Save trained model to disk.

        Args:
            filepath: Path to save model
        """
        if self.model is None:
            raise ValueError("No model to save")

        model_data = {
            "model": self.model,
            "n_states": self.n_states,
            "feature_means": self.feature_means,
            "feature_stds": self.feature_stds
        }

        with open(filepath, 'wb') as f:
            pickle.dump(model_data, f)

        logger.info(f"Model saved to {filepath}")

    def load(self, filepath: str) -> 'RegimeDetector':
        """
        Load trained model from disk.

        Args:
            filepath: Path to load model from

        Returns:
            Self (for method chaining)
        """
        with open(filepath, 'rb') as f:
            model_data = pickle.load(f)

        self.model = model_data["model"]
        self.n_states = model_data["n_states"]
        self.feature_means = model_data["feature_means"]
        self.feature_stds = model_data["feature_stds"]

        logger.info(f"Model loaded from {filepath}")

        return self

    @staticmethod
    def create_and_fit(df: pl.DataFrame,
                       n_states: int = 4,
                       n_iter: int = 100,
                       random_state: int = 42) -> 'RegimeDetector':
        """
        Convenience method to create and fit in one call.

        Args:
            df: DataFrame with features
            n_states: Number of hidden states
            n_iter: Number of EM iterations
            random_state: Random seed

        Returns:
            Fitted RegimeDetector
        """
        detector = RegimeDetector(n_states=n_states)
        detector.fit(df, n_iter=n_iter, random_state=random_state)
        return detector
