// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract SupplierRegistry {
    mapping(address => bool) public approved;
    event SupplierApproved(address who, bool ok);
    address admin;
    constructor(){ admin = msg.sender; }
    modifier onlyAdmin(){ require(msg.sender==admin,"!admin"); _; }
    function setSupplier(address who, bool ok) external onlyAdmin {
        approved[who] = ok; emit SupplierApproved(who, ok);
    }
}
