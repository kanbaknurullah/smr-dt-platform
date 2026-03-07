# src/bayesian_forecast.py

import numpy as np
import pandas as pd

class BayesianTrendModel:
    """
    Lightweight BSTS-style local linear trend model.
    Provides probabilistic forecasts with uncertainty.
    """

    def __init__(self,
                 level_var=0.05,
                 trend_var=0.01,
                 obs_var=0.5):

        # state vector: [level, trend]
        self.x = np.array([0.0, 0.0])
        self.P = np.eye(2)

        self.Q = np.array([
            [level_var, 0],
            [0, trend_var]
        ])

        self.R = obs_var

        self.F = np.array([
            [1, 1],
            [0, 1]
        ])

        self.H = np.array([[1, 0]])

    # ------------------------
    # Kalman update
    # ------------------------
    def update(self, y):

        # predict
        x_pred = self.F @ self.x
        P_pred = self.F @ self.P @ self.F.T + self.Q

        # innovation
        y_pred = self.H @ x_pred
        S = self.H @ P_pred @ self.H.T + self.R
        K = P_pred @ self.H.T @ np.linalg.inv(S)

        # update
        self.x = x_pred + K.flatten() * (y - y_pred)
        self.P = (np.eye(2) - K @ self.H) @ P_pred

        return float(y_pred), float(S)

    # ------------------------
    # Forecast
    # ------------------------
    def forecast(self, steps=60):

        x_f = self.x.copy()
        P_f = self.P.copy()

        forecasts = []
        upper = []
        lower = []

        for _ in range(steps):
            x_f = self.F @ x_f
            P_f = self.F @ P_f @ self.F.T + self.Q

            mean = self.H @ x_f
            var = self.H @ P_f @ self.H.T + self.R
            std = np.sqrt(var)

            forecasts.append(float(mean))
            upper.append(float(mean + 1.96 * std))
            lower.append(float(mean - 1.96 * std))

        return np.array(forecasts), np.array(lower), np.array(upper)