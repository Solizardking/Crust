// The transaction that crust.trade/mint would ask a wallet to sign, in base64. Arguments: payer, new address, name, uri, blockhash.
import {readFileSync} from "node:fs";
const site = new URL("../../site/", import.meta.url), url = text => "data:text/javascript;base64," + Buffer.from(text).toString("base64");
const chain = url(readFileSync(new URL("amm-chain.js", site), "utf8"));
export const card = await import(url(readFileSync(new URL("card.js", site), "utf8").replace('"/amm-chain.js"', JSON.stringify(chain))));
if (process.argv.length === 7) process.stdout.write(Buffer.from(card.mint(...process.argv.slice(2))).toString("base64"));
