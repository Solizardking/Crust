
lp-swapshare.so:	file format elf64-bpf

Disassembly of section PT_LOAD#0:

0000000100000000 <PT_LOAD#0>:
100000000 stdw [r10 - 0x68], 0x0
100000008 ldxdw r2, [r1 + 0x0]
100000010 jne r2, 0x2, +0x46 <PT_LOAD#0+0x248>
100000018 ldxb r2, [r1 + 0x8]
100000020 jne r2, 0xff, +0x44 <PT_LOAD#0+0x248>
100000028 ldxdw r2, [r1 + 0x58]
100000030 jne r2, 0x60, +0x42 <PT_LOAD#0+0x248>
100000038 ldxb r2, [r1 + 0x28c8]
100000040 jne r2, 0xff, +0x40 <PT_LOAD#0+0x248>
100000048 ldxdw r2, [r1 + 0x2918]
100000050 jne r2, 0x0, +0x3e <PT_LOAD#0+0x248>
100000058 ldxdw r2, [r1 + 0x5128]
100000060 jne r2, 0x18, +0x3c <PT_LOAD#0+0x248>
100000068 ldxdw r2, [r1 + 0x5130]
100000070 lddw r3, -0x43bf9730712e6d17
100000080 jne r2, r3, +0x38 <PT_LOAD#0+0x248>
100000088 ldxb r2, [r1 + 0x9]
100000090 jne r2, 0x1, +0x29b <PT_LOAD#0+0x1570>
100000098 ldxb r2, [r1 + 0xa]
1000000a0 jne r2, 0x1, +0x299 <PT_LOAD#0+0x1570>
1000000a8 ldxdw r2, [r1 + 0x30]
1000000b0 ldxdw r3, [r1 + 0x5148]
1000000b8 jne r2, r3, +0x296 <PT_LOAD#0+0x1570>
1000000c0 ldxdw r2, [r1 + 0x38]
1000000c8 ldxdw r3, [r1 + 0x5150]
1000000d0 jne r2, r3, +0x293 <PT_LOAD#0+0x1570>
1000000d8 ldxdw r2, [r1 + 0x40]
1000000e0 ldxdw r3, [r1 + 0x5158]
1000000e8 jne r2, r3, +0x290 <PT_LOAD#0+0x1570>
1000000f0 ldxdw r2, [r1 + 0x48]
1000000f8 ldxdw r3, [r1 + 0x5160]
100000100 jne r2, r3, +0x28d <PT_LOAD#0+0x1570>
100000108 ldxdw r2, [r1 + 0x60]
100000110 jne r2, 0x0, +0x28b <PT_LOAD#0+0x1570>
100000118 ldxb r2, [r1 + 0x28c9]
100000120 jne r2, 0x1, +0x289 <PT_LOAD#0+0x1570>
100000128 lddw r2, -0x43924eeefb92650f
100000138 stxdw [r1 + 0x60], r2
100000140 stdw [r1 + 0x68], 0x0
100000148 stdw [r1 + 0x70], 0x0
100000150 stdw [r1 + 0x78], 0x0
100000158 stdw [r1 + 0x80], 0x0
100000160 stdw [r1 + 0x88], 0x0
100000168 stdw [r1 + 0x90], 0x0
100000170 stdw [r1 + 0x98], 0x0
100000178 stdw [r1 + 0xa0], 0x0
100000180 stdw [r1 + 0xa8], 0x0
100000188 stdw [r1 + 0xb0], 0x0
100000190 stdw [r1 + 0xb8], 0x0
100000198 ldxdw r2, [r1 + 0x5138]
1000001a0 jgt r2, 0x3e8, +0x27b <PT_LOAD#0+0x1580>
1000001a8 ldxdw r3, [r1 + 0x5140]
1000001b0 jgt r3, r2, +0x27b <PT_LOAD#0+0x1590>
1000001b8 ldxdw r4, [r1 + 0x28d0]
1000001c0 ldxdw r5, [r1 + 0x28d8]
1000001c8 ldxdw r6, [r1 + 0x28e0]
1000001d0 ldxdw r7, [r1 + 0x28e8]
1000001d8 stxdw [r1 + 0x68], r4
1000001e0 stxdw [r1 + 0x70], r5
1000001e8 stxdw [r1 + 0x78], r6
1000001f0 stxdw [r1 + 0x80], r7
1000001f8 stxdw [r1 + 0xb0], r2
100000200 stxdw [r1 + 0xb8], r3
100000208 mov64 r3, 0x0
100000210 stxdw [r1 + 0x88], r3
100000218 stxdw [r1 + 0x90], r3
100000220 stxdw [r1 + 0x98], r3
100000228 stxdw [r1 + 0xa0], r3
100000230 stxdw [r1 + 0xa8], r3
100000238 mov64 r0, 0x0
100000240 exit
100000248 ldxdw r2, [r1 + 0x0]
100000250 jne r2, 0x3, +0x56 <PT_LOAD#0+0x508>
100000258 ldxb r2, [r1 + 0x8]
100000260 jne r2, 0xff, +0x54 <PT_LOAD#0+0x508>
100000268 ldxdw r2, [r1 + 0x58]
100000270 jne r2, 0x50, +0x52 <PT_LOAD#0+0x508>
100000278 ldxb r2, [r1 + 0x28b8]
100000280 jne r2, 0xff, +0x50 <PT_LOAD#0+0x508>
100000288 ldxdw r2, [r1 + 0x2908]
100000290 jne r2, 0x60, +0x4e <PT_LOAD#0+0x508>
100000298 ldxb r2, [r1 + 0x5178]
1000002a0 jne r2, 0xff, +0x4c <PT_LOAD#0+0x508>
1000002a8 ldxdw r2, [r1 + 0x51c8]
1000002b0 jne r2, 0x0, +0x4a <PT_LOAD#0+0x508>
1000002b8 ldxdw r2, [r1 + 0x79d8]
1000002c0 jne r2, 0x8, +0x48 <PT_LOAD#0+0x508>
1000002c8 ldxdw r2, [r1 + 0x79e0]
1000002d0 lddw r3, 0x31f0980f4d2f8087
1000002e0 jne r2, r3, +0x44 <PT_LOAD#0+0x508>
1000002e8 ldxb r2, [r1 + 0x9]
1000002f0 jne r2, 0x1, +0x24f <PT_LOAD#0+0x1570>
1000002f8 ldxb r2, [r1 + 0xa]
100000300 jne r2, 0x1, +0x24d <PT_LOAD#0+0x1570>
100000308 ldxdw r2, [r1 + 0x30]
100000310 ldxdw r3, [r1 + 0x79e8]
100000318 jne r2, r3, +0x24a <PT_LOAD#0+0x1570>
100000320 ldxdw r2, [r1 + 0x38]
100000328 ldxdw r3, [r1 + 0x79f0]
100000330 jne r2, r3, +0x247 <PT_LOAD#0+0x1570>
100000338 ldxdw r2, [r1 + 0x40]
100000340 ldxdw r3, [r1 + 0x79f8]
100000348 jne r2, r3, +0x244 <PT_LOAD#0+0x1570>
100000350 ldxdw r2, [r1 + 0x48]
100000358 ldxdw r3, [r1 + 0x7a00]
100000360 jne r2, r3, +0x241 <PT_LOAD#0+0x1570>
100000368 ldxdw r2, [r1 + 0x60]
100000370 jne r2, 0x0, +0x23f <PT_LOAD#0+0x1570>
100000378 ldxdw r2, [r1 + 0x28e0]
100000380 ldxdw r3, [r1 + 0x79e8]
100000388 jne r2, r3, +0x23c <PT_LOAD#0+0x1570>
100000390 ldxdw r2, [r1 + 0x28e8]
100000398 ldxdw r3, [r1 + 0x79f0]
1000003a0 jne r2, r3, +0x239 <PT_LOAD#0+0x1570>
1000003a8 ldxdw r2, [r1 + 0x28f0]
1000003b0 ldxdw r3, [r1 + 0x79f8]
1000003b8 jne r2, r3, +0x236 <PT_LOAD#0+0x1570>
1000003c0 ldxdw r2, [r1 + 0x28f8]
1000003c8 ldxdw r3, [r1 + 0x7a00]
1000003d0 jne r2, r3, +0x233 <PT_LOAD#0+0x1570>
1000003d8 ldxdw r2, [r1 + 0x2910]
1000003e0 lddw r3, -0x43924eeefb92650f
1000003f0 jne r2, r3, +0x22f <PT_LOAD#0+0x1570>
1000003f8 ldxb r2, [r1 + 0x5179]
100000400 jne r2, 0x1, +0x22d <PT_LOAD#0+0x1570>
100000408 lddw r2, -0x2f08bf851b704356
100000418 stxdw [r1 + 0x60], r2
100000420 stdw [r1 + 0x68], 0x0
100000428 stdw [r1 + 0x70], 0x0
100000430 stdw [r1 + 0x78], 0x0
100000438 stdw [r1 + 0x80], 0x0
100000440 stdw [r1 + 0x88], 0x0
100000448 stdw [r1 + 0x90], 0x0
100000450 stdw [r1 + 0x98], 0x0
100000458 stdw [r1 + 0xa0], 0x0
100000460 stdw [r1 + 0xa8], 0x0
100000468 ldxdw r2, [r1 + 0x28c0]
100000470 ldxdw r3, [r1 + 0x28c8]
100000478 ldxdw r4, [r1 + 0x28d0]
100000480 ldxdw r5, [r1 + 0x28d8]
100000488 stxdw [r1 + 0x68], r2
100000490 stxdw [r1 + 0x70], r3
100000498 stxdw [r1 + 0x78], r4
1000004a0 stxdw [r1 + 0x80], r5
1000004a8 ldxdw r2, [r1 + 0x5180]
1000004b0 ldxdw r3, [r1 + 0x5188]
1000004b8 ldxdw r4, [r1 + 0x5190]
1000004c0 ldxdw r5, [r1 + 0x5198]
1000004c8 stxdw [r1 + 0x88], r2
1000004d0 stxdw [r1 + 0x90], r3
1000004d8 stxdw [r1 + 0x98], r4
1000004e0 stxdw [r1 + 0xa0], r5
1000004e8 mov64 r2, 0x0
1000004f0 stxdw [r1 + 0xa8], r2
1000004f8 mov64 r0, 0x0
100000500 exit
100000508 ldxdw r2, [r1 + 0x0]
100000510 jne r2, 0x3, +0x16c <PT_LOAD#0+0x1078>
100000518 ldxb r2, [r1 + 0x8]
100000520 jne r2, 0xff, +0x16a <PT_LOAD#0+0x1078>
100000528 ldxdw r2, [r1 + 0x58]
100000530 jne r2, 0x60, +0x168 <PT_LOAD#0+0x1078>
100000538 ldxb r2, [r1 + 0x28c8]
100000540 jne r2, 0xff, +0x166 <PT_LOAD#0+0x1078>
100000548 ldxdw r2, [r1 + 0x2918]
100000550 jne r2, 0x50, +0x164 <PT_LOAD#0+0x1078>
100000558 ldxb r2, [r1 + 0x5178]
100000560 jne r2, 0xff, +0x162 <PT_LOAD#0+0x1078>
100000568 ldxdw r2, [r1 + 0x51c8]
100000570 jne r2, 0x0, +0x160 <PT_LOAD#0+0x1078>
100000578 ldxdw r2, [r1 + 0x79d8]
100000580 jeq r2, 0x20, +0x3 <PT_LOAD#0+0x5a0>
100000588 jeq r2, 0x18, +0x2 <PT_LOAD#0+0x5a0>
100000590 jeq r2, 0x10, +0x1 <PT_LOAD#0+0x5a0>
100000598 ja +0x15b <PT_LOAD#0+0x1078>
1000005a0 ldxdw r2, [r1 + 0x79e0]
1000005a8 stxdw [r10 - 0x40], r2
1000005b0 ldxb r2, [r1 + 0xa]
1000005b8 jne r2, 0x1, +0x1f6 <PT_LOAD#0+0x1570>
1000005c0 ldxdw r2, [r1 + 0x30]
1000005c8 ldxdw r9, [r1 + 0x79d8]
1000005d0 mov64 r4, r1
1000005d8 add64 r4, r9
1000005e0 ldxdw r3, [r4 + 0x79e0]
1000005e8 jne r2, r3, +0x1f0 <PT_LOAD#0+0x1570>
1000005f0 ldxdw r2, [r1 + 0x38]
1000005f8 ldxdw r3, [r4 + 0x79e8]
100000600 jne r2, r3, +0x1ed <PT_LOAD#0+0x1570>
100000608 ldxdw r2, [r1 + 0x40]
100000610 ldxdw r3, [r4 + 0x79f0]
100000618 jne r2, r3, +0x1ea <PT_LOAD#0+0x1570>
100000620 ldxdw r2, [r1 + 0x48]
100000628 ldxdw r3, [r4 + 0x79f8]
100000630 jne r2, r3, +0x1e7 <PT_LOAD#0+0x1570>
100000638 ldxdw r2, [r1 + 0x60]
100000640 lddw r3, -0x43924eeefb92650f
100000650 jne r2, r3, +0x1e3 <PT_LOAD#0+0x1570>
100000658 ldxb r2, [r1 + 0x28ca]
100000660 jne r2, 0x1, +0x1e1 <PT_LOAD#0+0x1570>
100000668 ldxdw r2, [r1 + 0x28f0]
100000670 ldxdw r3, [r4 + 0x79e0]
100000678 jne r2, r3, +0x1de <PT_LOAD#0+0x1570>
100000680 ldxdw r2, [r1 + 0x28f8]
100000688 ldxdw r3, [r4 + 0x79e8]
100000690 jne r2, r3, +0x1db <PT_LOAD#0+0x1570>
100000698 ldxdw r2, [r1 + 0x2900]
1000006a0 ldxdw r3, [r4 + 0x79f0]
1000006a8 jne r2, r3, +0x1d8 <PT_LOAD#0+0x1570>
1000006b0 ldxdw r2, [r1 + 0x2908]
1000006b8 ldxdw r3, [r4 + 0x79f8]
1000006c0 jne r2, r3, +0x1d5 <PT_LOAD#0+0x1570>
1000006c8 ldxdw r2, [r1 + 0x2920]
1000006d0 lddw r3, -0x2f08bf851b704356
1000006e0 jne r2, r3, +0x1d1 <PT_LOAD#0+0x1570>
1000006e8 ldxb r2, [r1 + 0x5179]
1000006f0 jne r2, 0x1, +0x1cf <PT_LOAD#0+0x1570>
1000006f8 ldxdw r2, [r1 + 0x2928]
100000700 ldxdw r3, [r1 + 0x10]
100000708 jne r2, r3, +0x1d2 <PT_LOAD#0+0x15a0>
100000710 ldxdw r2, [r1 + 0x2930]
100000718 ldxdw r3, [r1 + 0x18]
100000720 jne r2, r3, +0x1cf <PT_LOAD#0+0x15a0>
100000728 ldxdw r2, [r1 + 0x2938]
100000730 ldxdw r3, [r1 + 0x20]
100000738 jne r2, r3, +0x1cc <PT_LOAD#0+0x15a0>
100000740 ldxdw r2, [r1 + 0x2940]
100000748 ldxdw r3, [r1 + 0x28]
100000750 jne r2, r3, +0x1c9 <PT_LOAD#0+0x15a0>
100000758 ldxdw r2, [r1 + 0x2948]
100000760 ldxdw r3, [r1 + 0x5180]
100000768 jne r2, r3, +0x1c6 <PT_LOAD#0+0x15a0>
100000770 ldxdw r2, [r1 + 0x2950]
100000778 ldxdw r3, [r1 + 0x5188]
100000780 jne r2, r3, +0x1c3 <PT_LOAD#0+0x15a0>
100000788 ldxdw r2, [r1 + 0x2958]
100000790 ldxdw r3, [r1 + 0x5190]
100000798 jne r2, r3, +0x1c0 <PT_LOAD#0+0x15a0>
1000007a0 ldxdw r2, [r1 + 0x2960]
1000007a8 ldxdw r3, [r1 + 0x5198]
1000007b0 jne r2, r3, +0x1bd <PT_LOAD#0+0x15a0>
1000007b8 ldxdw r2, [r10 - 0x40]
1000007c0 lddw r3, -0x2bce856fc3f9e4c5
1000007d0 jeq r2, r3, +0x7 <PT_LOAD#0+0x810>
1000007d8 lddw r3, -0x490d1ead7639dc0e
1000007e8 jeq r2, r3, +0x7 <PT_LOAD#0+0x828>
1000007f0 lddw r3, -0x1e9e3bb96aa9f348
100000800 jeq r2, r3, +0x7 <PT_LOAD#0+0x840>
100000808 ja +0x10d <PT_LOAD#0+0x1078>
100000810 ldxdw r2, [r1 + 0x79d8]
100000818 jeq r2, 0x20, +0x7 <PT_LOAD#0+0x858>
100000820 ja +0x10a <PT_LOAD#0+0x1078>
100000828 ldxdw r2, [r1 + 0x79d8]
100000830 jeq r2, 0x18, +0x54 <PT_LOAD#0+0xad8>
100000838 ja +0x107 <PT_LOAD#0+0x1078>
100000840 ldxdw r2, [r1 + 0x79d8]
100000848 jeq r2, 0x10, +0xc2 <PT_LOAD#0+0xe60>
100000850 ja +0x104 <PT_LOAD#0+0x1078>
100000858 ldxdw r2, [r1 + 0x98]
100000860 jne r2, 0x0, +0x1a9 <PT_LOAD#0+0x15b0>
100000868 ldxdw r2, [r1 + 0x88]
100000870 jne r2, 0x0, +0x1a7 <PT_LOAD#0+0x15b0>
100000878 ldxdw r2, [r1 + 0x90]
100000880 jne r2, 0x0, +0x1a5 <PT_LOAD#0+0x15b0>
100000888 ldxdw r2, [r1 + 0x79e8]
100000890 jle r2, 0x0, +0x1a5 <PT_LOAD#0+0x15c0>
100000898 ldxdw r2, [r1 + 0x79f0]
1000008a0 jle r2, 0x0, +0x1a3 <PT_LOAD#0+0x15c0>
1000008a8 ldxdw r2, [r1 + 0x79e8]
1000008b0 lddw r3, 0xffffffff
1000008c0 jgt r2, r3, +0x1a1 <PT_LOAD#0+0x15d0>
1000008c8 ldxdw r2, [r1 + 0x79f0]
1000008d0 lddw r3, 0xffffffff
1000008e0 jgt r2, r3, +0x19d <PT_LOAD#0+0x15d0>
1000008e8 ldxdw r2, [r1 + 0x79f8]
1000008f0 jle r2, 0x0, +0x19d <PT_LOAD#0+0x15e0>
1000008f8 ldxdw r2, [r1 + 0x79f8]
100000900 lddw r3, 0xffffffff
100000910 jgt r2, r3, +0x199 <PT_LOAD#0+0x15e0>
100000918 ldxdw r2, [r1 + 0x2968]
100000920 jne r2, 0x0, +0x199 <PT_LOAD#0+0x15f0>
100000928 ldxdw r2, [r1 + 0x79f8]
100000930 ldxdw r3, [r1 + 0x79f8]
100000938 mov64 r0, r2
100000940 mul64 r2, r3
100000948 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x968>
100000950 mov64 r4, r2
100000958 div64 r4, r3
100000960 jne r4, r0, +0x195 <PT_LOAD#0+0x1610>
100000968 ldxdw r3, [r1 + 0x79e8]
100000970 ldxdw r4, [r1 + 0x79f0]
100000978 mov64 r0, r3
100000980 mul64 r3, r4
100000988 jeq r4, 0x0, +0x3 <PT_LOAD#0+0x9a8>
100000990 mov64 r5, r3
100000998 div64 r5, r4
1000009a0 jne r5, r0, +0x18d <PT_LOAD#0+0x1610>
1000009a8 jgt r2, r3, +0x18a <PT_LOAD#0+0x1600>
1000009b0 ldxdw r2, [r1 + 0x79f8]
1000009b8 lddw r3, 0xffffffff
1000009c8 jge r2, r3, +0x17 <PT_LOAD#0+0xa88>
1000009d0 ldxdw r2, [r1 + 0x79f8]
1000009d8 mov64 r3, 0x1
1000009e0 add64 r2, r3
1000009e8 jlt r2, r3, +0x184 <PT_LOAD#0+0x1610>
1000009f0 ldxdw r3, [r1 + 0x79f8]
1000009f8 mov64 r4, 0x1
100000a00 add64 r3, r4
100000a08 jlt r3, r4, +0x180 <PT_LOAD#0+0x1610>
100000a10 mov64 r0, r2
100000a18 mul64 r2, r3
100000a20 jeq r3, 0x0, +0x3 <PT_LOAD#0+0xa40>
100000a28 mov64 r4, r2
100000a30 div64 r4, r3
100000a38 jne r4, r0, +0x17a <PT_LOAD#0+0x1610>
100000a40 ldxdw r3, [r1 + 0x79e8]
100000a48 ldxdw r4, [r1 + 0x79f0]
100000a50 mov64 r0, r3
100000a58 mul64 r3, r4
100000a60 jeq r4, 0x0, +0x3 <PT_LOAD#0+0xa80>
100000a68 mov64 r5, r3
100000a70 div64 r5, r4
100000a78 jne r5, r0, +0x172 <PT_LOAD#0+0x1610>
100000a80 jle r2, r3, +0x173 <PT_LOAD#0+0x1620>
100000a88 ldxdw r2, [r1 + 0x79e8]
100000a90 stxdw [r1 + 0x88], r2
100000a98 ldxdw r2, [r1 + 0x79f0]
100000aa0 stxdw [r1 + 0x90], r2
100000aa8 ldxdw r2, [r1 + 0x79f8]
100000ab0 stxdw [r1 + 0x98], r2
100000ab8 ldxdw r2, [r1 + 0x79f8]
100000ac0 stxdw [r1 + 0x2968], r2
100000ac8 mov64 r0, 0x0
100000ad0 exit
100000ad8 ldxdw r2, [r1 + 0x98]
100000ae0 jle r2, 0x0, +0x16b <PT_LOAD#0+0x1640>
100000ae8 ldxdw r2, [r1 + 0x88]
100000af0 jle r2, 0x0, +0x169 <PT_LOAD#0+0x1640>
100000af8 ldxdw r2, [r1 + 0x90]
100000b00 jle r2, 0x0, +0x167 <PT_LOAD#0+0x1640>
100000b08 ldxdw r2, [r1 + 0x79e8]
100000b10 jle r2, 0x0, +0x167 <PT_LOAD#0+0x1650>
100000b18 ldxdw r2, [r1 + 0x79e8]
100000b20 lddw r3, 0xffffffff
100000b30 jgt r2, r3, +0x163 <PT_LOAD#0+0x1650>
100000b38 ldxdw r2, [r1 + 0x79f0]
100000b40 lddw r3, 0xffffffff
100000b50 jgt r2, r3, +0x15f <PT_LOAD#0+0x1650>
100000b58 ldxdw r2, [r1 + 0x79e8]
100000b60 ldxdw r3, [r1 + 0x90]
100000b68 mov64 r0, r2
100000b70 mul64 r2, r3
100000b78 jeq r3, 0x0, +0x3 <PT_LOAD#0+0xb98>
100000b80 mov64 r4, r2
100000b88 div64 r4, r3
100000b90 jne r4, r0, +0x14f <PT_LOAD#0+0x1610>
100000b98 stxdw [r10 - 0x8], r2
100000ba0 ldxdw r2, [r1 + 0x88]
100000ba8 stxdw [r10 - 0x10], r2
100000bb0 ldxdw r2, [r10 - 0x8]
100000bb8 ldxdw r3, [r10 - 0x10]
100000bc0 add64 r2, r3
100000bc8 jlt r2, r3, +0x148 <PT_LOAD#0+0x1610>
100000bd0 mov64 r3, 0x1
100000bd8 jlt r2, r3, +0x146 <PT_LOAD#0+0x1610>
100000be0 sub64 r2, r3
100000be8 ldxdw r3, [r10 - 0x10]
100000bf0 jeq r3, 0x0, +0x143 <PT_LOAD#0+0x1610>
100000bf8 div64 r2, r3
100000c00 stxdw [r10 - 0x18], r2
100000c08 ldxdw r2, [r1 + 0x79e8]
100000c10 stxdw [r10 - 0x20], r2
100000c18 ldxdw r2, [r1 + 0x98]
100000c20 stxdw [r10 - 0x28], r2
100000c28 ldxdw r2, [r1 + 0x88]
100000c30 stxdw [r10 - 0x30], r2
100000c38 ldxdw r6, [r10 - 0x20]
100000c40 ldxdw r7, [r10 - 0x28]
100000c48 ldxdw r8, [r10 - 0x30]
100000c50 call 0x173
100000c58 jne r5, 0x0, +0x136 <PT_LOAD#0+0x1610>
100000c60 mov64 r2, r0
100000c68 stxdw [r10 - 0x38], r2
100000c70 ldxdw r2, [r10 - 0x18]
100000c78 lddw r3, 0xffffffff
100000c88 jgt r2, r3, +0x13a <PT_LOAD#0+0x1660>
100000c90 ldxdw r2, [r1 + 0x88]
100000c98 ldxdw r3, [r1 + 0x79e8]
100000ca0 add64 r2, r3
100000ca8 jlt r2, r3, +0x12c <PT_LOAD#0+0x1610>
100000cb0 lddw r3, 0xffffffff
100000cc0 jgt r2, r3, +0x135 <PT_LOAD#0+0x1670>
100000cc8 ldxdw r2, [r1 + 0x90]
100000cd0 ldxdw r3, [r10 - 0x18]
100000cd8 add64 r2, r3
100000ce0 jlt r2, r3, +0x125 <PT_LOAD#0+0x1610>
100000ce8 lddw r3, 0xffffffff
100000cf8 jgt r2, r3, +0x130 <PT_LOAD#0+0x1680>
100000d00 ldxdw r2, [r1 + 0x98]
100000d08 ldxdw r3, [r10 - 0x38]
100000d10 add64 r2, r3
100000d18 jlt r2, r3, +0x11e <PT_LOAD#0+0x1610>
100000d20 lddw r3, 0xffffffff
100000d30 jgt r2, r3, +0x12b <PT_LOAD#0+0x1690>
100000d38 ldxdw r2, [r10 - 0x38]
100000d40 jle r2, 0x0, +0x12b <PT_LOAD#0+0x16a0>
100000d48 ldxdw r2, [r10 - 0x18]
100000d50 ldxdw r3, [r1 + 0x79f0]
100000d58 jgt r2, r3, +0x12a <PT_LOAD#0+0x16b0>
100000d60 ldxdw r2, [r1 + 0x2968]
100000d68 ldxdw r3, [r1 + 0x98]
100000d70 jgt r2, r3, +0x129 <PT_LOAD#0+0x16c0>
100000d78 ldxdw r2, [r1 + 0x2968]
100000d80 ldxdw r3, [r10 - 0x38]
100000d88 add64 r2, r3
100000d90 jlt r2, r3, +0x10f <PT_LOAD#0+0x1610>
100000d98 lddw r3, 0xffffffff
100000da8 jgt r2, r3, +0x124 <PT_LOAD#0+0x16d0>
100000db0 ldxdw r2, [r1 + 0x88]
100000db8 ldxdw r3, [r1 + 0x79e8]
100000dc0 add64 r2, r3
100000dc8 jlt r2, r3, +0x108 <PT_LOAD#0+0x1610>
100000dd0 stxdw [r1 + 0x88], r2
100000dd8 ldxdw r2, [r1 + 0x90]
100000de0 ldxdw r3, [r10 - 0x18]
100000de8 add64 r2, r3
100000df0 jlt r2, r3, +0x103 <PT_LOAD#0+0x1610>
100000df8 stxdw [r1 + 0x90], r2
100000e00 ldxdw r2, [r1 + 0x98]
100000e08 ldxdw r3, [r10 - 0x38]
100000e10 add64 r2, r3
100000e18 jlt r2, r3, +0xfe <PT_LOAD#0+0x1610>
100000e20 stxdw [r1 + 0x98], r2
100000e28 ldxdw r2, [r1 + 0x2968]
100000e30 ldxdw r3, [r10 - 0x38]
100000e38 add64 r2, r3
100000e40 jlt r2, r3, +0xf9 <PT_LOAD#0+0x1610>
100000e48 stxdw [r1 + 0x2968], r2
100000e50 mov64 r0, 0x0
100000e58 exit
100000e60 ldxdw r2, [r1 + 0x98]
100000e68 jle r2, 0x0, +0x110 <PT_LOAD#0+0x16f0>
100000e70 ldxdw r2, [r1 + 0x88]
100000e78 jle r2, 0x0, +0x10e <PT_LOAD#0+0x16f0>
100000e80 ldxdw r2, [r1 + 0x90]
100000e88 jle r2, 0x0, +0x10c <PT_LOAD#0+0x16f0>
100000e90 ldxdw r2, [r1 + 0x79e8]
100000e98 jle r2, 0x0, +0x10c <PT_LOAD#0+0x1700>
100000ea0 ldxdw r2, [r1 + 0x79e8]
100000ea8 lddw r3, 0xffffffff
100000eb8 jgt r2, r3, +0x108 <PT_LOAD#0+0x1700>
100000ec0 ldxdw r2, [r1 + 0x79e8]
100000ec8 ldxdw r3, [r1 + 0x2968]
100000ed0 jgt r2, r3, +0x107 <PT_LOAD#0+0x1710>
100000ed8 ldxdw r2, [r1 + 0x79e8]
100000ee0 stxdw [r10 - 0x8], r2
100000ee8 ldxdw r2, [r1 + 0x88]
100000ef0 stxdw [r10 - 0x10], r2
100000ef8 ldxdw r2, [r1 + 0x98]
100000f00 stxdw [r10 - 0x18], r2
100000f08 ldxdw r6, [r10 - 0x8]
100000f10 ldxdw r7, [r10 - 0x10]
100000f18 ldxdw r8, [r10 - 0x18]
100000f20 call 0x119
100000f28 jne r5, 0x0, +0xdc <PT_LOAD#0+0x1610>
100000f30 mov64 r2, r0
100000f38 stxdw [r10 - 0x20], r2
100000f40 ldxdw r2, [r1 + 0x79e8]
100000f48 stxdw [r10 - 0x28], r2
100000f50 ldxdw r2, [r1 + 0x90]
100000f58 stxdw [r10 - 0x30], r2
100000f60 ldxdw r2, [r1 + 0x98]
100000f68 stxdw [r10 - 0x38], r2
100000f70 ldxdw r6, [r10 - 0x28]
100000f78 ldxdw r7, [r10 - 0x30]
100000f80 ldxdw r8, [r10 - 0x38]
100000f88 call 0x10c
100000f90 jne r5, 0x0, +0xcf <PT_LOAD#0+0x1610>
100000f98 mov64 r2, r0
100000fa0 stxdw [r10 - 0x40], r2
100000fa8 ldxdw r2, [r10 - 0x20]
100000fb0 jgt r2, 0x0, +0x2 <PT_LOAD#0+0xfc8>
100000fb8 ldxdw r2, [r10 - 0x40]
100000fc0 jle r2, 0x0, +0xeb <PT_LOAD#0+0x1720>
100000fc8 ldxdw r2, [r1 + 0x88]
100000fd0 ldxdw r3, [r10 - 0x20]
100000fd8 jlt r2, r3, +0xc6 <PT_LOAD#0+0x1610>
100000fe0 sub64 r2, r3
100000fe8 stxdw [r1 + 0x88], r2
100000ff0 ldxdw r2, [r1 + 0x90]
100000ff8 ldxdw r3, [r10 - 0x40]
100001000 jlt r2, r3, +0xc1 <PT_LOAD#0+0x1610>
100001008 sub64 r2, r3
100001010 stxdw [r1 + 0x90], r2
100001018 ldxdw r2, [r1 + 0x98]
100001020 ldxdw r3, [r1 + 0x79e8]
100001028 jlt r2, r3, +0xbc <PT_LOAD#0+0x1610>
100001030 sub64 r2, r3
100001038 stxdw [r1 + 0x98], r2
100001040 ldxdw r2, [r1 + 0x2968]
100001048 ldxdw r3, [r1 + 0x79e8]
100001050 jlt r2, r3, +0xb7 <PT_LOAD#0+0x1610>
100001058 sub64 r2, r3
100001060 stxdw [r1 + 0x2968], r2
100001068 mov64 r0, 0x0
100001070 exit
100001078 ldxdw r2, [r1 + 0x0]
100001080 jne r2, 0x1, +0x9b <PT_LOAD#0+0x1560>
100001088 ldxb r2, [r1 + 0x8]
100001090 jne r2, 0xff, +0x99 <PT_LOAD#0+0x1560>
100001098 ldxdw r2, [r1 + 0x58]
1000010a0 jne r2, 0x60, +0x97 <PT_LOAD#0+0x1560>
1000010a8 ldxdw r2, [r1 + 0x28c8]
1000010b0 jne r2, 0x18, +0x95 <PT_LOAD#0+0x1560>
1000010b8 ldxdw r2, [r1 + 0x28d0]
1000010c0 lddw r3, 0x607eecad9d530539
1000010d0 jne r2, r3, +0x16f <PT_LOAD#0+0x1c50>
1000010d8 ldxb r2, [r1 + 0xa]
1000010e0 jne r2, 0x1, +0x91 <PT_LOAD#0+0x1570>
1000010e8 ldxdw r2, [r1 + 0x30]
1000010f0 ldxdw r3, [r1 + 0x28e8]
1000010f8 jne r2, r3, +0x8e <PT_LOAD#0+0x1570>
100001100 ldxdw r2, [r1 + 0x38]
100001108 ldxdw r3, [r1 + 0x28f0]
100001110 jne r2, r3, +0x8b <PT_LOAD#0+0x1570>
100001118 ldxdw r2, [r1 + 0x40]
100001120 ldxdw r3, [r1 + 0x28f8]
100001128 jne r2, r3, +0x88 <PT_LOAD#0+0x1570>
100001130 ldxdw r2, [r1 + 0x48]
100001138 ldxdw r3, [r1 + 0x2900]
100001140 jne r2, r3, +0x85 <PT_LOAD#0+0x1570>
100001148 ldxdw r2, [r1 + 0x60]
100001150 lddw r3, -0x43924eeefb92650f
100001160 jne r2, r3, +0x81 <PT_LOAD#0+0x1570>
100001168 ldxdw r2, [r1 + 0x98]
100001170 jle r2, 0x0, +0xb7 <PT_LOAD#0+0x1730>
100001178 ldxdw r2, [r1 + 0x88]
100001180 jle r2, 0x0, +0xb5 <PT_LOAD#0+0x1730>
100001188 ldxdw r2, [r1 + 0x90]
100001190 jle r2, 0x0, +0xb3 <PT_LOAD#0+0x1730>
100001198 ldxdw r2, [r1 + 0xb0]
1000011a0 jgt r2, 0x3e8, +0xb3 <PT_LOAD#0+0x1740>
1000011a8 ldxdw r2, [r1 + 0xb8]
1000011b0 ldxdw r3, [r1 + 0xb0]
1000011b8 jgt r2, r3, +0xb0 <PT_LOAD#0+0x1740>
1000011c0 ldxdw r2, [r1 + 0x28d8]
1000011c8 jle r2, 0x0, +0xb0 <PT_LOAD#0+0x1750>
1000011d0 ldxdw r2, [r1 + 0x28d8]
1000011d8 lddw r3, 0xffffffff
1000011e8 jgt r2, r3, +0xac <PT_LOAD#0+0x1750>
1000011f0 ldxdw r2, [r1 + 0x28e0]
1000011f8 lddw r3, 0xffffffff
100001208 jgt r2, r3, +0xa8 <PT_LOAD#0+0x1750>
100001210 ldxdw r2, [r1 + 0xb0]
100001218 jne r2, 0x0, +0x2 <PT_LOAD#0+0x1230>
100001220 mov64 r2, 0x0
100001228 ja +0x15 <PT_LOAD#0+0x12d8>
100001230 ldxdw r2, [r1 + 0x28d8]
100001238 ldxdw r3, [r1 + 0xb0]
100001240 mov64 r0, r2
100001248 mul64 r2, r3
100001250 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x1270>
100001258 mov64 r4, r2
100001260 div64 r4, r3
100001268 jne r4, r0, +0x74 <PT_LOAD#0+0x1610>
100001270 stxdw [r10 - 0x8], r2
100001278 mov64 r2, 0x2710
100001280 stxdw [r10 - 0x10], r2
100001288 ldxdw r2, [r10 - 0x8]
100001290 ldxdw r3, [r10 - 0x10]
100001298 add64 r2, r3
1000012a0 jlt r2, r3, +0x6d <PT_LOAD#0+0x1610>
1000012a8 mov64 r3, 0x1
1000012b0 jlt r2, r3, +0x6b <PT_LOAD#0+0x1610>
1000012b8 sub64 r2, r3
1000012c0 ldxdw r3, [r10 - 0x10]
1000012c8 jeq r3, 0x0, +0x68 <PT_LOAD#0+0x1610>
1000012d0 div64 r2, r3
1000012d8 stxdw [r10 - 0x18], r2
1000012e0 ldxdw r2, [r1 + 0xb0]
1000012e8 jne r2, 0x0, +0x2 <PT_LOAD#0+0x1300>
1000012f0 mov64 r2, 0x0
1000012f8 ja +0xc <PT_LOAD#0+0x1360>
100001300 ldxdw r2, [r10 - 0x18]
100001308 stxdw [r10 - 0x20], r2
100001310 ldxdw r2, [r1 + 0xb8]
100001318 stxdw [r10 - 0x28], r2
100001320 ldxdw r2, [r1 + 0xb0]
100001328 stxdw [r10 - 0x30], r2
100001330 ldxdw r6, [r10 - 0x20]
100001338 ldxdw r7, [r10 - 0x28]
100001340 ldxdw r8, [r10 - 0x30]
100001348 call 0x94
100001350 jne r5, 0x0, +0x57 <PT_LOAD#0+0x1610>
100001358 mov64 r2, r0
100001360 stxdw [r10 - 0x38], r2
100001368 ldxdw r2, [r1 + 0x28d8]
100001370 ldxdw r3, [r10 - 0x18]
100001378 jlt r2, r3, +0x52 <PT_LOAD#0+0x1610>
100001380 sub64 r2, r3
100001388 stxdw [r10 - 0x40], r2
100001390 ldxdw r2, [r1 + 0x90]
100001398 stxdw [r10 - 0x48], r2
1000013a0 ldxdw r2, [r10 - 0x40]
1000013a8 stxdw [r10 - 0x50], r2
1000013b0 ldxdw r2, [r1 + 0x88]
1000013b8 ldxdw r3, [r10 - 0x40]
1000013c0 add64 r2, r3
1000013c8 jlt r2, r3, +0x48 <PT_LOAD#0+0x1610>
1000013d0 stxdw [r10 - 0x58], r2
1000013d8 ldxdw r6, [r10 - 0x48]
1000013e0 ldxdw r7, [r10 - 0x50]
1000013e8 ldxdw r8, [r10 - 0x58]
1000013f0 call 0x7f
1000013f8 jne r5, 0x0, +0x42 <PT_LOAD#0+0x1610>
100001400 mov64 r2, r0
100001408 stxdw [r10 - 0x60], r2
100001410 ldxdw r2, [r1 + 0x88]
100001418 ldxdw r3, [r1 + 0x28d8]
100001420 add64 r2, r3
100001428 jlt r2, r3, +0x3c <PT_LOAD#0+0x1610>
100001430 ldxdw r3, [r10 - 0x38]
100001438 jlt r2, r3, +0x3a <PT_LOAD#0+0x1610>
100001440 sub64 r2, r3
100001448 lddw r3, 0xffffffff
100001458 jgt r2, r3, +0x60 <PT_LOAD#0+0x1760>
100001460 ldxdw r2, [r1 + 0xa0]
100001468 ldxdw r3, [r10 - 0x38]
100001470 add64 r2, r3
100001478 jlt r2, r3, +0x32 <PT_LOAD#0+0x1610>
100001480 lddw r3, 0xffffffff
100001490 jgt r2, r3, +0x5b <PT_LOAD#0+0x1770>
100001498 ldxdw r2, [r10 - 0x60]
1000014a0 jle r2, 0x0, +0x5b <PT_LOAD#0+0x1780>
1000014a8 ldxdw r2, [r10 - 0x60]
1000014b0 ldxdw r3, [r1 + 0x28e0]
1000014b8 jlt r2, r3, +0x58 <PT_LOAD#0+0x1780>
1000014c0 ldxdw r2, [r1 + 0x88]
1000014c8 ldxdw r3, [r1 + 0x28d8]
1000014d0 add64 r2, r3
1000014d8 jlt r2, r3, +0x26 <PT_LOAD#0+0x1610>
1000014e0 ldxdw r3, [r10 - 0x38]
1000014e8 jlt r2, r3, +0x24 <PT_LOAD#0+0x1610>
1000014f0 sub64 r2, r3
1000014f8 stxdw [r1 + 0x88], r2
100001500 ldxdw r2, [r1 + 0x90]
100001508 ldxdw r3, [r10 - 0x60]
100001510 jlt r2, r3, +0x1f <PT_LOAD#0+0x1610>
100001518 sub64 r2, r3
100001520 stxdw [r1 + 0x90], r2
100001528 ldxdw r2, [r1 + 0xa0]
100001530 ldxdw r3, [r10 - 0x38]
100001538 add64 r2, r3
100001540 jlt r2, r3, +0x19 <PT_LOAD#0+0x1610>
100001548 stxdw [r1 + 0xa0], r2
100001550 mov64 r0, 0x0
100001558 ja +0xeb <PT_LOAD#0+0x1cb8>
100001560 mov64 r0, 0x3
100001568 ja +0xe9 <PT_LOAD#0+0x1cb8>
100001570 mov64 r0, 0x1
100001578 ja +0xe7 <PT_LOAD#0+0x1cb8>
100001580 mov64 r0, 0x1770
100001588 ja +0xe5 <PT_LOAD#0+0x1cb8>
100001590 mov64 r0, 0x1771
100001598 ja +0xe3 <PT_LOAD#0+0x1cb8>
1000015a0 mov64 r0, 0x1772
1000015a8 ja +0xe1 <PT_LOAD#0+0x1cb8>
1000015b0 mov64 r0, 0x1773
1000015b8 ja +0xdf <PT_LOAD#0+0x1cb8>
1000015c0 mov64 r0, 0x1774
1000015c8 ja +0xdd <PT_LOAD#0+0x1cb8>
1000015d0 mov64 r0, 0x1775
1000015d8 ja +0xdb <PT_LOAD#0+0x1cb8>
1000015e0 mov64 r0, 0x1776
1000015e8 ja +0xd9 <PT_LOAD#0+0x1cb8>
1000015f0 mov64 r0, 0x1777
1000015f8 ja +0xd7 <PT_LOAD#0+0x1cb8>
100001600 mov64 r0, 0x1778
100001608 ja +0xd5 <PT_LOAD#0+0x1cb8>
100001610 mov64 r0, 0x2
100001618 ja +0xd3 <PT_LOAD#0+0x1cb8>
100001620 mov64 r0, 0x1779
100001628 ja +0xd1 <PT_LOAD#0+0x1cb8>
100001630 mov64 r0, 0x177a
100001638 ja +0xcf <PT_LOAD#0+0x1cb8>
100001640 mov64 r0, 0x177b
100001648 ja +0xcd <PT_LOAD#0+0x1cb8>
100001650 mov64 r0, 0x177c
100001658 ja +0xcb <PT_LOAD#0+0x1cb8>
100001660 mov64 r0, 0x177d
100001668 ja +0xc9 <PT_LOAD#0+0x1cb8>
100001670 mov64 r0, 0x177e
100001678 ja +0xc7 <PT_LOAD#0+0x1cb8>
100001680 mov64 r0, 0x177f
100001688 ja +0xc5 <PT_LOAD#0+0x1cb8>
100001690 mov64 r0, 0x1780
100001698 ja +0xc3 <PT_LOAD#0+0x1cb8>
1000016a0 mov64 r0, 0x1781
1000016a8 ja +0xc1 <PT_LOAD#0+0x1cb8>
1000016b0 mov64 r0, 0x1782
1000016b8 ja +0xbf <PT_LOAD#0+0x1cb8>
1000016c0 mov64 r0, 0x1783
1000016c8 ja +0xbd <PT_LOAD#0+0x1cb8>
1000016d0 mov64 r0, 0x1784
1000016d8 ja +0xbb <PT_LOAD#0+0x1cb8>
1000016e0 mov64 r0, 0x1785
1000016e8 ja +0xb9 <PT_LOAD#0+0x1cb8>
1000016f0 mov64 r0, 0x1786
1000016f8 ja +0xb7 <PT_LOAD#0+0x1cb8>
100001700 mov64 r0, 0x1787
100001708 ja +0xb5 <PT_LOAD#0+0x1cb8>
100001710 mov64 r0, 0x1788
100001718 ja +0xb3 <PT_LOAD#0+0x1cb8>
100001720 mov64 r0, 0x1789
100001728 ja +0xb1 <PT_LOAD#0+0x1cb8>
100001730 mov64 r0, 0x178a
100001738 ja +0xaf <PT_LOAD#0+0x1cb8>
100001740 mov64 r0, 0x178b
100001748 ja +0xad <PT_LOAD#0+0x1cb8>
100001750 mov64 r0, 0x178c
100001758 ja +0xab <PT_LOAD#0+0x1cb8>
100001760 mov64 r0, 0x178d
100001768 ja +0xa9 <PT_LOAD#0+0x1cb8>
100001770 mov64 r0, 0x178e
100001778 ja +0xa7 <PT_LOAD#0+0x1cb8>
100001780 mov64 r0, 0x178f
100001788 ja +0xa5 <PT_LOAD#0+0x1cb8>
100001790 mov64 r0, 0x1790
100001798 ja +0xa3 <PT_LOAD#0+0x1cb8>
1000017a0 mov64 r0, 0x1791
1000017a8 ja +0xa1 <PT_LOAD#0+0x1cb8>
1000017b0 mov64 r0, 0x1792
1000017b8 ja +0x9f <PT_LOAD#0+0x1cb8>
1000017c0 mov64 r0, 0x1793
1000017c8 ja +0x9d <PT_LOAD#0+0x1cb8>
1000017d0 mov64 r0, 0x1794
1000017d8 ja +0x9b <PT_LOAD#0+0x1cb8>
1000017e0 mov64 r0, 0x1795
1000017e8 ja +0x99 <PT_LOAD#0+0x1cb8>
1000017f0 jeq r8, 0x0, +0x89 <PT_LOAD#0+0x1c40>
1000017f8 mov64 r4, -0x1
100001800 rsh64 r4, 0x20
100001808 mov64 r2, r6
100001810 and64 r2, r4
100001818 mov64 r3, r6
100001820 rsh64 r3, 0x20
100001828 mov64 r0, r7
100001830 and64 r0, r4
100001838 mov64 r9, r7
100001840 rsh64 r9, 0x20
100001848 mov64 r5, r6
100001850 mul64 r5, r7
100001858 mov64 r6, r2
100001860 mul64 r6, r0
100001868 rsh64 r6, 0x20
100001870 mul64 r0, r3
100001878 add64 r0, r6
100001880 mov64 r6, r0
100001888 and64 r6, r4
100001890 rsh64 r0, 0x20
100001898 mul64 r2, r9
1000018a0 add64 r2, r6
1000018a8 rsh64 r2, 0x20
1000018b0 mul64 r9, r3
1000018b8 add64 r9, r0
1000018c0 add64 r9, r2
1000018c8 mov64 r2, r8
1000018d0 jne r9, 0x0, +0x3 <PT_LOAD#0+0x18f0>
1000018d8 div64 r5, r2
1000018e0 mov64 r0, r5
1000018e8 ja +0x68 <PT_LOAD#0+0x1c30>
1000018f0 jge r9, r2, +0x69 <PT_LOAD#0+0x1c40>
1000018f8 jgt r2, r4, +0xf <PT_LOAD#0+0x1978>
100001900 lsh64 r9, 0x20
100001908 mov64 r0, r5
100001910 rsh64 r0, 0x20
100001918 or64 r9, r0
100001920 mov64 r6, r9
100001928 div64 r6, r2
100001930 mod64 r9, r2
100001938 lsh64 r9, 0x20
100001940 and64 r5, r4
100001948 or64 r9, r5
100001950 div64 r9, r2
100001958 lsh64 r6, 0x20
100001960 add64 r6, r9
100001968 mov64 r0, r6
100001970 ja +0x57 <PT_LOAD#0+0x1c30>
100001978 jslt r2, 0x0, +0x21 <PT_LOAD#0+0x1a88>
100001980 mov64 r8, 0x0
100001988 mov64 r0, r2
100001990 rsh64 r0, 0x30
100001998 jne r0, 0x0, +0x2 <PT_LOAD#0+0x19b0>
1000019a0 lsh64 r2, 0x10
1000019a8 add64 r8, 0x10
1000019b0 mov64 r0, r2
1000019b8 rsh64 r0, 0x38
1000019c0 jne r0, 0x0, +0x2 <PT_LOAD#0+0x19d8>
1000019c8 lsh64 r2, 0x8
1000019d0 add64 r8, 0x8
1000019d8 mov64 r0, r2
1000019e0 rsh64 r0, 0x3c
1000019e8 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1a00>
1000019f0 lsh64 r2, 0x4
1000019f8 add64 r8, 0x4
100001a00 mov64 r0, r2
100001a08 rsh64 r0, 0x3e
100001a10 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1a28>
100001a18 lsh64 r2, 0x2
100001a20 add64 r8, 0x2
100001a28 mov64 r0, r2
100001a30 rsh64 r0, 0x3f
100001a38 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1a50>
100001a40 lsh64 r2, 0x1
100001a48 add64 r8, 0x1
100001a50 mov64 r0, 0x40
100001a58 sub64 r0, r8
100001a60 mov64 r7, r5
100001a68 rsh64 r7, r0
100001a70 lsh64 r9, r8
100001a78 or64 r9, r7
100001a80 lsh64 r5, r8
100001a88 mov64 r3, r2
100001a90 rsh64 r3, 0x20
100001a98 mov64 r8, r2
100001aa0 and64 r8, r4
100001aa8 mov64 r6, r5
100001ab0 rsh64 r6, 0x20
100001ab8 and64 r5, r4
100001ac0 mov64 r7, r9
100001ac8 div64 r7, r3
100001ad0 mov64 r2, r9
100001ad8 mod64 r2, r3
100001ae0 jeq r7, 0x0, +0x26 <PT_LOAD#0+0x1c18>
100001ae8 jgt r7, r4, +0x16 <PT_LOAD#0+0x1ba0>
100001af0 mov64 r9, r2
100001af8 lsh64 r9, 0x20
100001b00 or64 r9, r6
100001b08 mov64 r0, r8
100001b10 mul64 r0, r7
100001b18 jgt r0, r9, +0x10 <PT_LOAD#0+0x1ba0>
100001b20 sub64 r9, r0
100001b28 lsh64 r7, 0x20
100001b30 mov64 r6, r9
100001b38 div64 r6, r3
100001b40 mov64 r2, r9
100001b48 mod64 r2, r3
100001b50 jgt r6, r4, +0x14 <PT_LOAD#0+0x1bf8>
100001b58 mov64 r9, r2
100001b60 lsh64 r9, 0x20
100001b68 or64 r9, r5
100001b70 mov64 r0, r8
100001b78 mul64 r0, r6
100001b80 jgt r0, r9, +0xe <PT_LOAD#0+0x1bf8>
100001b88 add64 r7, r6
100001b90 mov64 r0, r7
100001b98 ja +0x12 <PT_LOAD#0+0x1c30>
100001ba0 add64 r7, -0x1
100001ba8 add64 r2, r3
100001bb0 jgt r2, r4, +0x1 <PT_LOAD#0+0x1bc0>
100001bb8 ja -0x1b <PT_LOAD#0+0x1ae8>
100001bc0 mov64 r9, r2
100001bc8 lsh64 r9, 0x20
100001bd0 or64 r9, r6
100001bd8 mov64 r0, r8
100001be0 mul64 r0, r7
100001be8 sub64 r9, r0
100001bf0 ja -0x1a <PT_LOAD#0+0x1b28>
100001bf8 add64 r6, -0x1
100001c00 add64 r2, r3
100001c08 jgt r2, r4, -0x11 <PT_LOAD#0+0x1b88>
100001c10 ja -0x19 <PT_LOAD#0+0x1b50>
100001c18 lsh64 r9, 0x20
100001c20 or64 r9, r6
100001c28 ja -0x21 <PT_LOAD#0+0x1b28>
100001c30 mov64 r5, 0x0
100001c38 exit
100001c40 mov64 r5, 0x1
100001c48 exit
100001c50 lddw r3, -0x5ddb7f9997b53655
100001c60 jne r2, r3, -0xe1 <PT_LOAD#0+0x1560>
100001c68 ldxdw r2, [r1 + 0x88]
100001c70 ldxdw r3, [r1 + 0x90]
100001c78 stxdw [r1 + 0x88], r3
100001c80 stxdw [r1 + 0x90], r2
100001c88 ldxdw r2, [r1 + 0xa0]
100001c90 ldxdw r3, [r1 + 0xa8]
100001c98 stxdw [r1 + 0xa0], r3
100001ca0 stxdw [r1 + 0xa8], r2
100001ca8 stdw [r10 - 0x68], 0x1
100001cb0 ja -0x17c <PT_LOAD#0+0x10d8>
100001cb8 ldxdw r5, [r10 - 0x68]
100001cc0 jeq r5, 0x0, +0x8 <PT_LOAD#0+0x1d08>
100001cc8 ldxdw r2, [r1 + 0x88]
100001cd0 ldxdw r3, [r1 + 0x90]
100001cd8 stxdw [r1 + 0x88], r3
100001ce0 stxdw [r1 + 0x90], r2
100001ce8 ldxdw r2, [r1 + 0xa0]
100001cf0 ldxdw r3, [r1 + 0xa8]
100001cf8 stxdw [r1 + 0xa0], r3
100001d00 stxdw [r1 + 0xa8], r2
100001d08 exit
