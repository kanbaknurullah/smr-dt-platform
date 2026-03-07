import numpy as np

TEMP_LIMIT = 320

def rule_based_detector(series):
    return (series > TEMP_LIMIT).astype(int)