// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract GridCoordinator {
    event SetpointProposed(bytes32 plantId, int256 mw, uint256 ts, address by);
    event SetpointFinal(bytes32 plantId, int256 mw, uint256 ts);

    mapping(bytes32 => int256) public finalSetpoints;
    mapping(bytes32 => int256) public latestProposal;

    function propose(bytes32 plantId, int256 mw) external {
        latestProposal[plantId] = mw;
        emit SetpointProposed(plantId, mw, block.timestamp, msg.sender);
    }

    function finalize(bytes32 plantId, int256 mw) external {
        // in real PBFT this would require quorum; for demo, single call = finalize
        finalSetpoints[plantId] = mw;
        emit SetpointFinal(plantId, mw, block.timestamp);
    }
}
