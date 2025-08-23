// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract TelemetryNotary {
    event BatchRecorded(bytes32 key, string reactorId, bytes32 dataHash, uint64 startTime, uint64 endTime, uint32 rows);

    struct Batch { bytes32 hash; uint64 startTime; uint64 endTime; uint32 rows; address signer; string reactorId; }
    mapping(bytes32 => Batch) public batches;

    function recordBatch(
        string memory reactorId,
        uint64 startTime,
        uint64 endTime,
        bytes32 dataHash,
        uint32 rows
    ) public returns (bytes32) {
        bytes32 key = keccak256(abi.encodePacked(reactorId, startTime, endTime));
        require(batches[key].hash == bytes32(0), "exists");
        batches[key] = Batch(dataHash, startTime, endTime, rows, msg.sender, reactorId);
        emit BatchRecorded(key, reactorId, dataHash, startTime, endTime, rows);
        return key;
    }
}
