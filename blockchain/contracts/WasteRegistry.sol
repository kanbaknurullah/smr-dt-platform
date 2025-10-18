// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract WasteRegistry {
    enum State { Created, Stored, InTransit, AtProcessor, Disposed }
    struct Waste { State state; string meta; address owner; }
    mapping(bytes32 => Waste) public wastes;
    event WasteCreated(bytes32 id, string meta, address owner, uint256 ts);
    event StateChanged(bytes32 id, State state, uint256 ts, address by);

    function create(bytes32 id, string calldata meta) external {
        require(wastes[id].owner == address(0), "exists");
        wastes[id] = Waste(State.Created, meta, msg.sender);
        emit WasteCreated(id, meta, msg.sender, block.timestamp);
    }
    function setState(bytes32 id, State st) external {
        require(wastes[id].owner != address(0), "unknown");
        // KEEP SIMPLE: anyone can advance in demo; in prod, role-gated
        wastes[id].state = st;
        emit StateChanged(id, st, block.timestamp, msg.sender);
    }
}
