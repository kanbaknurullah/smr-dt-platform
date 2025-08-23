import { ethers } from "hardhat";

async function main() {
  const addr = process.env.NOTARY_ADDRESS!;
  const notary = await ethers.getContractAt("TelemetryNotary", addr);
  const tx = await notary.recordBatch("SMR-001", 1700000000, 1700000010, "0x"+("ab".repeat(32)), 10);
  const rcpt = await tx.wait();
  console.log("Recorded. tx:", rcpt?.hash);
}
main().catch(e=>{console.error(e); process.exit(1);});
