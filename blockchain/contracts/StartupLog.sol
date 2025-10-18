// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract StartupLog {
    event Startup(bytes32 bootHash, uint256 ts, address indexed by);
    function record(bytes32 bootHash) external {
        emit Startup(bootHash, block.timestamp, msg.sender);
    }
}
