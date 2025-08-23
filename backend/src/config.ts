export const PORT = Number(process.env.PORT || 4000);

// Batch hashing config
export const BATCH_SECONDS = Number(process.env.BATCH_SECONDS || 10);

// Chain modes: "mock" (default), "hardhat"
export const CHAIN_MODE = (process.env.CHAIN_MODE || "mock") as "mock" | "hardhat";
export const CHAIN_RPC = process.env.CHAIN_RPC || "http://127.0.0.1:8545";
export const NOTARY_ADDRESS = process.env.NOTARY_ADDRESS || ""; // set after deploy

// For mock chain we just store hashes in memory
