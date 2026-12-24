// Generated from rootbit-abi-1 by crust client-gen. Do not edit.
export const ABI = {
  "schema": "crust/anchor-abi/v1",
  "origin": "rootbit-abi-1",
  "program": "transfer",
  "version": "0.1.0",
  "address": null,
  "idlSpec": "rootbit-abi-1",
  "byteOrder": "little",
  "wire": {
    "instructionDiscriminator": false,
    "accountDiscriminator": false,
    "instructionBytes": 41
  },
  "discriminator": {
    "bytes": 8,
    "instructionPrefix": "global:",
    "accountPrefix": "account:",
    "eventPrefix": "event:",
    "note": "Anchor/Codama mapping only. Native Rootbit instruction data is packed inputs with no leading discriminator."
  },
  "customErrorOffset": 0,
  "instructions": [
    {
      "name": "transfer",
      "rustName": "transfer",
      "preimage": "global:transfer",
      "discriminator": {
        "bytes": [
          163,
          52,
          200,
          231,
          140,
          3,
          69,
          186
        ],
        "hex": "a334c8e78c0345ba",
        "u64": 13422138168166593699
      },
      "bytes": 41,
      "accounts": [
        {
          "name": "payer",
          "isSigner": true,
          "isWritable": true
        },
        {
          "name": "operator",
          "isSigner": true,
          "isWritable": false
        },
        {
          "name": "ledger",
          "isSigner": false,
          "isWritable": true
        },
        {
          "name": "asset",
          "isSigner": false,
          "isWritable": false
        }
      ],
      "args": [
        {
          "name": "quantity",
          "type": "u64",
          "offset": 0,
          "bytes": 8,
          "variable": false
        },
        {
          "name": "nonce",
          "type": "u8",
          "offset": 8,
          "bytes": 1,
          "variable": false
        },
        {
          "name": "recipient",
          "type": "pubkey",
          "offset": 9,
          "bytes": 32,
          "variable": false
        }
      ],
      "docs": [
        "Mapped from rootbit-abi-1. Native Rootbit instruction bytes are the packed inputs; there is no leading Anchor discriminator."
      ]
    }
  ],
  "accounts": [
    {
      "name": "payer",
      "kind": "struct",
      "bytes": null,
      "variable": false,
      "discriminator": {
        "bytes": [
          140,
          176,
          86,
          228,
          136,
          175,
          8,
          28
        ],
        "hex": "8cb056e488af081c",
        "u64": 2020057435356967052
      },
      "fields": [],
      "signer": true,
      "writable": true,
      "flags": [
        "mut",
        "signer"
      ],
      "rootbitSize": null
    },
    {
      "name": "operator",
      "kind": "struct",
      "bytes": null,
      "variable": false,
      "discriminator": {
        "bytes": [
          123,
          77,
          158,
          55,
          134,
          190,
          148,
          212
        ],
        "hex": "7b4d9e3786be94d4",
        "u64": 15318077716261916027
      },
      "fields": [],
      "signer": true,
      "writable": false,
      "flags": [
        "signer"
      ],
      "rootbitSize": null
    },
    {
      "name": "ledger",
      "kind": "struct",
      "bytes": null,
      "variable": false,
      "discriminator": {
        "bytes": [
          80,
          47,
          100,
          67,
          2,
          231,
          31,
          109
        ],
        "hex": "502f644302e71f6d",
        "u64": 7863257471318765392
      },
      "fields": [],
      "signer": false,
      "writable": true,
      "flags": [
        "mut"
      ],
      "rootbitSize": null
    },
    {
      "name": "asset",
      "kind": "struct",
      "bytes": null,
      "variable": false,
      "discriminator": {
        "bytes": [
          113,
          180,
          172,
          144,
          157,
          139,
          176,
          170
        ],
        "hex": "71b4ac909d8bb0aa",
        "u64": 12299484091202188401
      },
      "fields": [],
      "signer": false,
      "writable": false,
      "flags": [],
      "rootbitSize": null
    }
  ],
  "types": [],
  "events": [],
  "errors": [
    {
      "name": "MissingApproval",
      "code": 16,
      "msg": "MissingApproval"
    },
    {
      "name": "LimitExceeded",
      "code": 17,
      "msg": "LimitExceeded"
    },
    {
      "name": "ZeroQuantity",
      "code": 18,
      "msg": "ZeroQuantity"
    }
  ],
  "pdas": [],
  "rootbit": {
    "format": "rootbit-abi-1",
    "program": "transfer",
    "accounts": [
      {
        "name": "payer",
        "signer": true,
        "writable": true,
        "flags": [
          "mut",
          "signer"
        ],
        "address": null,
        "size": null,
        "fields": []
      },
      {
        "name": "operator",
        "signer": true,
        "writable": false,
        "flags": [
          "signer"
        ],
        "address": null,
        "size": null,
        "fields": []
      },
      {
        "name": "ledger",
        "signer": false,
        "writable": true,
        "flags": [
          "mut"
        ],
        "address": null,
        "size": null,
        "fields": []
      },
      {
        "name": "asset",
        "signer": false,
        "writable": false,
        "flags": [],
        "address": null,
        "size": null,
        "fields": []
      }
    ],
    "inputs": [
      {
        "name": "quantity",
        "type": "u64",
        "offset": 0,
        "bytes": 8,
        "variable": false
      },
      {
        "name": "nonce",
        "type": "u8",
        "offset": 8,
        "bytes": 1,
        "variable": false
      },
      {
        "name": "recipient",
        "type": "pubkey",
        "offset": 9,
        "bytes": 32,
        "variable": false
      }
    ],
    "instructionBytes": 41,
    "pdas": [],
    "errors": {
      "MissingApproval": 16,
      "LimitExceeded": 17,
      "ZeroQuantity": 18
    }
  }
} as const;

export type AccountMeta = {
  address: string;
  isSigner: boolean;
  isWritable: boolean;
};

export type Instruction = {
  programId: string;
  accounts: AccountMeta[];
  data: Uint8Array;
};

function writeU64(out: Uint8Array, offset: number, value: bigint): void {
  if (value < 0n || value > 0xffffffffffffffffn) {
    throw new Error("u64 out of range");
  }
  let n = value;
  for (let i = 0; i < 8; i++) {
    out[offset + i] = Number(n & 0xffn);
    n >>= 8n;
  }
}

function writeUint(out: Uint8Array, offset: number, value: number, bytes: number): void {
  let n = value >>> 0;
  for (let i = 0; i < bytes; i++) {
    out[offset + i] = n & 0xff;
    n >>>= 8;
  }
}

function writePubkey(out: Uint8Array, offset: number, value: Uint8Array): void {
  if (value.length !== 32) {
    throw new Error("pubkey must be 32 bytes");
  }
  out.set(value, offset);
}

export type TransferArgs = {
  quantity: bigint;
  nonce: number;
  recipient: Uint8Array;
};

export function transferInstruction(programId: string, accounts: { payer: string, operator: string, ledger: string, asset: string }, args: TransferArgs): Instruction {
  const data = new Uint8Array(41);
  writeU64(data, 0, args.quantity);
  writeUint(data, 8, Number(args.nonce), 1);
  writePubkey(data, 9, args.recipient);
  return {
    programId,
    accounts: [
      { address: accounts.payer, isSigner: true, isWritable: true },
      { address: accounts.operator, isSigner: true, isWritable: false },
      { address: accounts.ledger, isSigner: false, isWritable: true },
      { address: accounts.asset, isSigner: false, isWritable: false },
    ],
    data,
  };
}

export function decodeCustomError(code: number): string | undefined {
  switch (code) {
    case 16: return "MissingApproval";
    case 17: return "LimitExceeded";
    case 18: return "ZeroQuantity";
    default: return undefined;
  }
}
