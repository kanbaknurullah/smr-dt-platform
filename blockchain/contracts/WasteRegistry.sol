// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// Chain of custody for radioactive-waste packages.
/// A package moves strictly forward: Created -> Stored -> InTransit -> AtProcessor -> Disposed.
contract WasteRegistry {
    enum State { Created, Stored, InTransit, AtProcessor, Disposed }
    struct Waste { State state; string meta; address owner; }

    mapping(bytes32 => Waste) public wastes;
    bytes32[] public ids;

    event WasteCreated(bytes32 id, string meta, address owner, uint256 ts);
    event StateChanged(bytes32 id, State state, uint256 ts, address by);

    function create(bytes32 id, string calldata meta) external {
        require(wastes[id].owner == address(0), "waste id already exists");
        wastes[id] = Waste(State.Created, meta, msg.sender);
        ids.push(id);
        emit WasteCreated(id, meta, msg.sender, block.timestamp);
    }

    function setState(bytes32 id, State st) external {
        Waste storage w = wastes[id];
        require(w.owner != address(0), "unknown waste id");
        require(w.state != State.Disposed, "already disposed");
        require(uint8(st) == uint8(w.state) + 1, "custody must advance one step at a time");
        // demo: any account may advance custody; production would gate this by role
        w.state = st;
        emit StateChanged(id, st, block.timestamp, msg.sender);
    }

    function count() external view returns (uint256) { return ids.length; }
}
