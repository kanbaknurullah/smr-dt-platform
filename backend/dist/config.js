export const PORT = Number(process.env.PORT || 8080);
// export const PORT = 8080;
// Batch hashing config
// export const BATCH_SECONDS = Number(process.env.BATCH_SECONDS || 10);
export const BATCH_SECONDS = Number(10);
// Chain modes: "mock" (default), "hardhat"
// export const CHAIN_MODE = (process.env.CHAIN_MODE || "mock") as "mock" | "hardhat";
export const CHAIN_MODE = "hardhat";
// export const CHAIN_RPC = "https://smr-dt-chain-78914853431.us-central1.run.app";
export const CHAIN_RPC = process.env.CHAIN_RPC || "http://127.0.0.1:8545";
// export const NOTARY_ADDRESS = process.env.NOTARY_ADDRESS || ""; // set after deploy
export const NOTARY_ADDRESS = "0x5FbDB2315678afecb367f032d93F642f64180aa3";
// For mock chain we just store hashes in memory
