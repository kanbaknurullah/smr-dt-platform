import { ethers } from "ethers";
import IdentityRegistry from "../blockchain/contracts/IdentityRegistry.sol/IdentityRegistry.json" assert { type: 'json' };
import StartupLog from "../blockchain/contracts/StartupLog.sol/StartupLog.json" assert { type: 'json' };
import AnomalyGuardian from "../blockchain/contracts/AnomalyGuardian.sol/AnomalyGuardian.json" assert { type: 'json' };
import ComplianceRegistry from "../blockchain/contracts/ComplianceRegistry.sol/ComplianceRegistry.json" assert { type: 'json' };
import GridCoordinator from "../blockchain/contracts/GridCoordinator.sol/GridCoordinator.json" assert { type: 'json' };
import SupplierRegistry from "../blockchain/contracts/SupplierRegistry.sol/SupplierRegistry.json" assert { type: 'json' };
import PartRegistry from "../blockchain/contracts/PartRegistry.sol/PartRegistry.json" assert { type: 'json' };
import WasteRegistry from "../blockchain/contracts/WasteRegistry.sol/WasteRegistry.json" assert { type: 'json' };
import TelemetryNotary from "../blockchain/contracts/TelemetryNotary.sol/TelemetryNotary.json" assert { type: 'json' };
// import IdentityRegistry from "./abi/IdentityRegistry.json";
// import StartupLog from "./abi/StartupLog.json";
// import AnomalyGuardian from "./abi/AnomalyGuardian.json";
// import ComplianceRegistry from "./abi/ComplianceRegistry.json";
// import GridCoordinator from "./abi/GridCoordinator.json";
// import SupplierRegistry from "./abi/SupplierRegistry.json";
// import PartRegistry from "./abi/PartRegistry.json";
// import WasteRegistry from "./abi/WasteRegistry.json";
// import TelemetryNotary from "./abi/TelemetryNotary.json";
import dotenv from "dotenv";
dotenv.config();

const rpc = process.env.CHAIN_RPC || "http://127.0.0.1:8545";
const priv = process.env.PRIVATE_KEY; // use hh account[0]
export const provider = new ethers.JsonRpcProvider(rpc);
let baseSigner: ethers.Wallet | ethers.Signer;
if (priv) {
  baseSigner = new ethers.Wallet(priv, provider);
} else {
  baseSigner = (provider as any).getSigner?.();
}
// Wrap signer so tx always uses fresh "pending" nonce
// export const signer: ethers.Signer = {
//   ...baseSigner,
//   async sendTransaction(tx: ethers.TransactionRequest) {
//     const nonce = await baseSigner.getNonce("pending");
//     return baseSigner.sendTransaction({ ...tx, nonce });
//   },
// } as ethers.Signer;

export const signer: ethers.Signer = {
  ...baseSigner,
  getNonce: (blockTag?: any) => (baseSigner as any).getNonce(blockTag),
  async sendTransaction(tx: ethers.TransactionRequest) {
    const nonce = await (baseSigner as any).getNonce("pending");
    return baseSigner.sendTransaction({ ...tx, nonce });
  },
} as ethers.Signer;

// export const signer = priv ? new ethers.Wallet(priv, provider) : (provider as any).getSigner?.();

function at(abi: any, addr: string) {
  return new ethers.Contract(addr, abi, signer);
}

export const ADDR = {
  ID: "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512",
  STARTUP: "0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0",
  GUARD: "0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9",
  COMP: "0xDc64a140Aa3E981100a9becA4E685f962f0cF6C9",
  GRID: "0x5FC8d32690cc91D4c39d9d3abcBD16989F875707",
  SUP: "0x0165878A594ca255338adfa4d48449f69242Eb8F",
  PART: "0xa513E6E4b8f2a923D98304ec87F64353C4D5C853",
  WASTE: "0x2279B7A0a67DB372996a5FaB50D91eAA73d2eBe6",
  NOTARY: "0x5FbDB2315678afecb367f032d93F642f64180aa3",
};

// export const ADDR = {
//   ID: process.env.IDENTITY_ADDR!,
//   STARTUP: process.env.STARTUP_ADDR!,
//   GUARD: process.env.GUARDIAN_ADDR!,
//   COMP: process.env.COMPLIANCE_ADDR!,
//   GRID: process.env.GRID_ADDR!,
//   SUP: process.env.SUPPLIER_ADDR!,
//   PART: process.env.PART_ADDR!,
//   WASTE: process.env.WASTE_ADDR!,
//   NOTARY: process.env.NOTARY_ADDRESS!, // existing
// };

export function getContracts() {
  const id = at(IdentityRegistry.abi, ADDR.ID);
  const start = at(StartupLog.abi, ADDR.STARTUP);
  const guard = at(AnomalyGuardian.abi, ADDR.GUARD);
  const comp = at(ComplianceRegistry.abi, ADDR.COMP);
  const grid = at(GridCoordinator.abi, ADDR.GRID);
  const sup = at(SupplierRegistry.abi, ADDR.SUP);
  const part = at(PartRegistry.abi, ADDR.PART);
  const waste = at(WasteRegistry.abi, ADDR.WASTE);
  const notary = at(TelemetryNotary.abi, ADDR.NOTARY);
  return { id, start, guard, comp, grid, sup, part, waste, notary };
}
