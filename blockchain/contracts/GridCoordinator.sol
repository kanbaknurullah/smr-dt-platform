// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// Two-step dispatch of a plant power set-point: a proposal must exist before the
/// same value can be finalised. (A production network would require a quorum of
/// grid-operator approvals before finalisation.)
contract GridCoordinator {
    event SetpointProposed(bytes32 plantId, int256 mw, uint256 ts, address by);
    event SetpointFinal(bytes32 plantId, int256 mw, uint256 ts);

    mapping(bytes32 => int256) public finalSetpoints;
    mapping(bytes32 => int256) public latestProposal;
    mapping(bytes32 => bool) public hasOpenProposal;

    function propose(bytes32 plantId, int256 mw) external {
        require(mw >= 0, "set-point must be non-negative");
        latestProposal[plantId] = mw;
        hasOpenProposal[plantId] = true;
        emit SetpointProposed(plantId, mw, block.timestamp, msg.sender);
    }

    function finalize(bytes32 plantId, int256 mw) external {
        require(hasOpenProposal[plantId], "no open proposal for this plant");
        require(latestProposal[plantId] == mw, "value differs from the open proposal");
        finalSetpoints[plantId] = mw;
        hasOpenProposal[plantId] = false;
        emit SetpointFinal(plantId, mw, block.timestamp);
    }
}
