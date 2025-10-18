// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract ComplianceRegistry {
    struct Finding { uint256 ts; string rule; bool pass; string note; }
    mapping(bytes32 => Finding[]) public findings; // key by batchHash or time window

    event Recorded(bytes32 key, string rule, bool pass, string note, uint256 ts);

    function record(bytes32 key, string calldata rule, bool pass, string calldata note) external {
        findings[key].push(Finding(block.timestamp, rule, pass, note));
        emit Recorded(key, rule, pass, note, block.timestamp);
    }

    function getFindings(bytes32 key) external view returns (Finding[] memory) {
        return findings[key];
    }
}
