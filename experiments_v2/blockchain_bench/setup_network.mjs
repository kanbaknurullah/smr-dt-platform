// Prepares a 4-validator QBFT network: node data dirs, a funded benchmark account, docker-compose file.
import fs from "fs"; import path from "path"; import { createRequire } from "module";
const require = createRequire(path.resolve("../../backend/package.json"));
const { Wallet } = require("ethers");
const keysDir = "networkFiles/keys";
const nodes = fs.readdirSync(keysDir).filter(d => d.startsWith("0x")).sort();
const genesis = JSON.parse(fs.readFileSync("networkFiles/genesis.json"));
let bench;
if (fs.existsSync("bench_account.json")) bench = JSON.parse(fs.readFileSync("bench_account.json"));
else { const w = Wallet.createRandom(); bench = { address: w.address, privateKey: w.privateKey, note: "local test-only key for the isolated Besu benchmark network" };
       fs.writeFileSync("bench_account.json", JSON.stringify(bench, null, 2)); }
genesis.alloc = { [bench.address.slice(2).toLowerCase()]: { balance: "0xad78ebc5ac6200000" } };
fs.writeFileSync("genesis.json", JSON.stringify(genesis, null, 2));
const pub0 = fs.readFileSync(path.join(keysDir, nodes[0], "key.pub"), "utf8").trim().replace(/^0x/, "");
const enode0 = `enode://${pub0}@172.28.0.11:30303`;
let svc = "";
nodes.forEach((n, i) => {
  const dir = `data/node${i + 1}`; fs.mkdirSync(dir, { recursive: true });
  fs.copyFileSync(path.join(keysDir, n, "key"), path.join(dir, "key"));
  svc += `
  node${i + 1}:
    image: hyperledger/besu:24.10.0
    container_name: qbft-node${i + 1}
    command: >
      --data-path=/data --genesis-file=/genesis.json --node-private-key-file=/data/key
      --rpc-http-enabled --rpc-http-host=0.0.0.0 --rpc-http-port=8545 --rpc-http-cors-origins=*
      --rpc-http-api=ETH,NET,QBFT,TXPOOL,WEB3,ADMIN --host-allowlist=*
      --min-gas-price=0 --p2p-host=172.28.0.${11 + i} --p2p-port=30303 --profile=ENTERPRISE
      --tx-pool-max-size=20000 ${i > 0 ? "--bootnodes=" + enode0 : ""}
    volumes: ["./genesis.json:/genesis.json:ro", "./${dir}:/data"]
    ports: ["${8545 + i}:8545"]
    networks: { qbft: { ipv4_address: 172.28.0.${11 + i} } }`;
});
fs.writeFileSync("docker-compose.yml", `services:${svc}
networks:
  qbft:
    driver: bridge
    ipam: { config: [ { subnet: 172.28.0.0/16 } ] }
`);
console.log("validators:", nodes.length, "bench account:", bench.address);
