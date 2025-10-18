// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract AnomalyGuardian {
    struct Limits { int256 maxTempC; int256 maxPressureMPa; int256 maxFlux; }
    Limits public limits;
    event ThresholdBreached(string metric, int256 value, uint256 ts);

    constructor(int256 t, int256 p, int256 f){ limits = Limits(t,p,f); }

    function check(int256 tempC, int256 pressureMPa, int256 flux) external {
        if (tempC > limits.maxTempC) emit ThresholdBreached("temp", tempC, block.timestamp);
        if (pressureMPa > limits.maxPressureMPa) emit ThresholdBreached("pressure", pressureMPa, block.timestamp);
        if (flux > limits.maxFlux) emit ThresholdBreached("flux", flux, block.timestamp);
    }
}
