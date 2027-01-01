import {test} from "node:test";
import assert from "node:assert/strict";
import {App, address} from "../src/index.ts";
import type {Idl} from "../src/index.ts";

test("account codec uses the IDL and explicit owner metadata", () => {
  const tag = [1,2,3,4,5,6,7,8];
  const idl: Idl = {metadata:{name:"fixture"},instructions:[],errors:[],accounts:[{name:"Book",discriminator:tag}],types:[{name:"Book",type:{kind:"struct",fields:[{name:"amount",type:"u64"},{name:"holder",type:"pubkey"}]}}]};
  const owner = address(new Uint8Array(32).fill(7));
  const holder = address(new Uint8Array(32).fill(8));
  const app = new App(idl, owner);
  const values = {amount:12345n, holder};
  const expected = Uint8Array.from([...tag,57,48,0,0,0,0,0,0,...new Uint8Array(32).fill(8)]);
  assert.deepEqual(app.encodeAccount("Book",values),expected);
  assert.deepEqual(app.decodeOwned("Book",owner,expected),values);
  assert.deepEqual(app.decode("Book",expected),values);
  assert.throws(()=>app.encodeAccount("Book",{amount:12345n}));
  assert.throws(()=>app.encodeAccount("Book",{...values, extra:1n}));
  assert.throws(()=>app.decodeOwned("Book",holder,expected));
  assert.throws(()=>app.decodeOwned("Book",owner,expected.subarray(0,-1)));
  for (const amount of [1, -1n, 1n << 64n, "1"]) assert.throws(()=>app.encodeAccount("Book",{amount:amount as bigint,holder}), /bigint from 0/);
  assert.throws(()=>app.encodeAccount("Book",{amount:1n,holder:5n}), /not a Solana address/);
});

test("an account that another program writes must belong to that program", () => {
  const ours = address(new Uint8Array(32).fill(7)), theirs = address(new Uint8Array(32).fill(9));
  const idl: Idl = {metadata:{name:"reader"},instructions:[],errors:[],accounts:[{name:"Verdict",discriminator:[1,2,3,4,5,6,7,8],owner:theirs}],
    types:[{name:"Verdict",type:{kind:"struct",fields:[{name:"epoch",type:"u64"}]}}]};
  const app = new App(idl, ours), data = app.encodeAccount("Verdict",{epoch:3n});
  assert.equal(app.owner("Verdict"), theirs);
  assert.deepEqual(app.decodeOwned("Verdict",theirs,data),{epoch:3n});
  assert.throws(()=>app.decodeOwned("Verdict",ours,data), /the owner must be/);
});
