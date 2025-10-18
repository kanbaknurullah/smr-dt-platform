// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface ISup { function approved(address who) external view returns(bool); }

contract PartRegistry {
    struct Part { bytes32 specHash; address supplier; bool installed; }
    mapping(bytes32 => Part) public parts; // partId -> Part
    address public supplierRegistry;

    event PartRegistered(bytes32 partId, bytes32 specHash, address supplier);
    event PartInstalled(bytes32 partId, bytes32 atAsset, uint256 ts);

    constructor(address sup){ supplierRegistry = sup; }

    function register(bytes32 partId, bytes32 specHash) external {
        require(ISup(supplierRegistry).approved(msg.sender), "supplier not approved");
        require(parts[partId].supplier == address(0), "exists");
        parts[partId] = Part(specHash, msg.sender, false);
        emit PartRegistered(partId, specHash, msg.sender);
    }

    function install(bytes32 partId, bytes32 assetId, bytes32 providedSpecHash) external {
        Part storage p = parts[partId];
        require(p.supplier != address(0), "unknown part");
        require(!p.installed, "already");
        require(p.specHash == providedSpecHash, "spec mismatch");
        p.installed = true;
        emit PartInstalled(partId, assetId, block.timestamp);
    }
}
