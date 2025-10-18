// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract IdentityRegistry {
    enum Role { None, Operator, Device, Auditor, Regulator }

    mapping(address => Role) public roles;
    event RoleGranted(address indexed who, Role role);
    event RoleRevoked(address indexed who);

    modifier onlyAdmin() { require(msg.sender == admin, "not admin"); _; }
    address public admin;

    constructor() { admin = msg.sender; roles[msg.sender] = Role.Regulator; }

    function grant(address who, Role role) external onlyAdmin {
        roles[who] = role; emit RoleGranted(who, role);
    }

    function revoke(address who) external onlyAdmin {
        roles[who] = Role.None; emit RoleRevoked(who);
    }

    function has(address who, Role role) external view returns (bool) {
        return roles[who] == role;
    }
}
