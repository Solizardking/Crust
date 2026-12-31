// site/card.js on one line of JSON from standard input: {accounts: [hex], owner, issuer, json, art} (files in base64).
import {readFileSync} from "node:fs";
import {card} from "./build_tx.mjs";
const ask = JSON.parse(readFileSync(0, "utf8")), raw = (text, how) => Uint8Array.from(Buffer.from(text, how)), out = [];
for (const one of ask) {
  const asset = card.readAsset(raw(one.account, "hex")), files = await card.readCard(raw(one.json, "base64"), raw(one.art, "base64")).catch(() => null);
  out.push({asset, verdict: card.judge(asset, one.owner, files, one.issuer)});
}
process.stdout.write(JSON.stringify(out));
