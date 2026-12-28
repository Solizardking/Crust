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
});
