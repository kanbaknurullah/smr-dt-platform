import { ethers } from "hardhat";

async function main(){
  const Notary = await ethers.deployContract("TelemetryNotary");
  await Notary.waitForDeployment();

  const Identity = await ethers.deployContract("IdentityRegistry");
  await Identity.waitForDeployment();

  const Startup = await ethers.deployContract("StartupLog");
  await Startup.waitForDeployment();

  const Guardian = await ethers.deployContract("AnomalyGuardian", [600, 16, 1_000_000]); // demo limits
  await Guardian.waitForDeployment();

  const Compliance = await ethers.deployContract("ComplianceRegistry");
  await Compliance.waitForDeployment();

  const Grid = await ethers.deployContract("GridCoordinator");
  await Grid.waitForDeployment();

  const Supplier = await ethers.deployContract("SupplierRegistry");
  await Supplier.waitForDeployment();

  const Part = await ethers.deployContract("PartRegistry", [await Supplier.getAddress()]);
  await Part.waitForDeployment();

  const Waste = await ethers.deployContract("WasteRegistry");
  await Waste.waitForDeployment();

  console.log("Notary:", await Notary.getAddress());
  console.log("Identity:", await Identity.getAddress());
  console.log("StartupLog:", await Startup.getAddress());
  console.log("AnomalyGuardian:", await Guardian.getAddress());
  console.log("ComplianceRegistry:", await Compliance.getAddress());
  console.log("GridCoordinator:", await Grid.getAddress());
  console.log("SupplierRegistry:", await Supplier.getAddress());
  console.log("PartRegistry:", await Part.getAddress());
  console.log("WasteRegistry:", await Waste.getAddress());
}

main().catch(e=>{ console.error(e); process.exit(1); });
