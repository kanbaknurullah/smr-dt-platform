import { ethers } from "hardhat";

async function main() {
  const Notary = await ethers.getContractFactory("TelemetryNotary");
  const notary = await Notary.deploy();
  await notary.waitForDeployment();
  console.log("TelemetryNotary deployed to:", await notary.getAddress());
}

main().catch((e)=>{ console.error(e); process.exit(1); });
