
lp-shrunk.so:	file format elf64-bpf

Disassembly of section PT_LOAD#0:

0000000100000000 <PT_LOAD#0>:
100000000 stdw [r10 - 0x68], 0x0
100000008 ldxdw r2, [r1 + 0x0]
100000010 jne r2, 0x2, +0x3b <PT_LOAD#0+0x1f0>
100000018 ldxb r2, [r1 + 0x8]
100000020 jne r2, 0xff, +0x39 <PT_LOAD#0+0x1f0>
100000028 ldxdw r2, [r1 + 0x58]
100000030 jne r2, 0x60, +0x37 <PT_LOAD#0+0x1f0>
100000038 ldxb r2, [r1 + 0x28c8]
100000040 jne r2, 0xff, +0x35 <PT_LOAD#0+0x1f0>
100000048 ldxdw r2, [r1 + 0x2918]
100000050 jne r2, 0x0, +0x33 <PT_LOAD#0+0x1f0>
100000058 ldxdw r2, [r1 + 0x5128]
100000060 jne r2, 0x18, +0x31 <PT_LOAD#0+0x1f0>
100000068 ldxdw r2, [r1 + 0x5130]
100000070 lddw r3, -0x43bf9730712e6d17
100000080 jne r2, r3, +0x2d <PT_LOAD#0+0x1f0>
100000088 ldxb r2, [r1 + 0x9]
100000090 jne r2, 0x1, +0x26a <PT_LOAD#0+0x13e8>
100000098 ldxb r2, [r1 + 0xa]
1000000a0 jne r2, 0x1, +0x268 <PT_LOAD#0+0x13e8>
1000000a8 ldxdw r2, [r1 + 0x30]
1000000b0 ldxdw r3, [r1 + 0x5148]
1000000b8 jne r2, r3, +0x265 <PT_LOAD#0+0x13e8>
1000000c0 ldxdw r2, [r1 + 0x38]
1000000c8 ldxdw r3, [r1 + 0x5150]
1000000d0 jne r2, r3, +0x262 <PT_LOAD#0+0x13e8>
1000000d8 ldxdw r2, [r1 + 0x40]
1000000e0 ldxdw r3, [r1 + 0x5158]
1000000e8 jne r2, r3, +0x25f <PT_LOAD#0+0x13e8>
1000000f0 ldxdw r2, [r1 + 0x48]
1000000f8 ldxdw r3, [r1 + 0x5160]
100000100 jne r2, r3, +0x25c <PT_LOAD#0+0x13e8>
100000108 ldxdw r2, [r1 + 0x60]
100000110 jne r2, 0x0, +0x25a <PT_LOAD#0+0x13e8>
100000118 ldxb r2, [r1 + 0x28c9]
100000120 jne r2, 0x1, +0x258 <PT_LOAD#0+0x13e8>
100000128 lddw r2, -0x43924eeefb92650f
100000138 stxdw [r1 + 0x60], r2
100000140 ldxdw r2, [r1 + 0x5138]
100000148 jgt r2, 0x3e8, +0x255 <PT_LOAD#0+0x13f8>
100000150 ldxdw r3, [r1 + 0x5140]
100000158 jgt r3, r2, +0x255 <PT_LOAD#0+0x1408>
100000160 ldxdw r4, [r1 + 0x28d0]
100000168 ldxdw r5, [r1 + 0x28d8]
100000170 ldxdw r6, [r1 + 0x28e0]
100000178 ldxdw r7, [r1 + 0x28e8]
100000180 stxdw [r1 + 0x68], r4
100000188 stxdw [r1 + 0x70], r5
100000190 stxdw [r1 + 0x78], r6
100000198 stxdw [r1 + 0x80], r7
1000001a0 stxdw [r1 + 0xb0], r2
1000001a8 stxdw [r1 + 0xb8], r3
1000001b0 mov64 r3, 0x0
1000001b8 stxdw [r1 + 0x88], r3
1000001c0 stxdw [r1 + 0x90], r3
1000001c8 stxdw [r1 + 0x98], r3
1000001d0 stxdw [r1 + 0xa0], r3
1000001d8 stxdw [r1 + 0xa8], r3
1000001e0 mov64 r0, 0x0
1000001e8 exit
1000001f0 ldxdw r2, [r1 + 0x0]
1000001f8 jne r2, 0x3, +0x4d <PT_LOAD#0+0x468>
100000200 ldxb r2, [r1 + 0x8]
100000208 jne r2, 0xff, +0x4b <PT_LOAD#0+0x468>
100000210 ldxdw r2, [r1 + 0x58]
100000218 jne r2, 0x50, +0x49 <PT_LOAD#0+0x468>
100000220 ldxb r2, [r1 + 0x28b8]
100000228 jne r2, 0xff, +0x47 <PT_LOAD#0+0x468>
100000230 ldxdw r2, [r1 + 0x2908]
100000238 jne r2, 0x60, +0x45 <PT_LOAD#0+0x468>
100000240 ldxb r2, [r1 + 0x5178]
100000248 jne r2, 0xff, +0x43 <PT_LOAD#0+0x468>
100000250 ldxdw r2, [r1 + 0x51c8]
100000258 jne r2, 0x0, +0x41 <PT_LOAD#0+0x468>
100000260 ldxdw r2, [r1 + 0x79d8]
100000268 jne r2, 0x8, +0x3f <PT_LOAD#0+0x468>
100000270 ldxdw r2, [r1 + 0x79e0]
100000278 lddw r3, 0x31f0980f4d2f8087
100000288 jne r2, r3, +0x3b <PT_LOAD#0+0x468>
100000290 ldxb r2, [r1 + 0x9]
100000298 jne r2, 0x1, +0x229 <PT_LOAD#0+0x13e8>
1000002a0 ldxb r2, [r1 + 0xa]
1000002a8 jne r2, 0x1, +0x227 <PT_LOAD#0+0x13e8>
1000002b0 ldxdw r2, [r1 + 0x30]
1000002b8 ldxdw r3, [r1 + 0x79e8]
1000002c0 jne r2, r3, +0x224 <PT_LOAD#0+0x13e8>
1000002c8 ldxdw r2, [r1 + 0x38]
1000002d0 ldxdw r3, [r1 + 0x79f0]
1000002d8 jne r2, r3, +0x221 <PT_LOAD#0+0x13e8>
1000002e0 ldxdw r2, [r1 + 0x40]
1000002e8 ldxdw r3, [r1 + 0x79f8]
1000002f0 jne r2, r3, +0x21e <PT_LOAD#0+0x13e8>
1000002f8 ldxdw r2, [r1 + 0x48]
100000300 ldxdw r3, [r1 + 0x7a00]
100000308 jne r2, r3, +0x21b <PT_LOAD#0+0x13e8>
100000310 ldxdw r2, [r1 + 0x60]
100000318 jne r2, 0x0, +0x219 <PT_LOAD#0+0x13e8>
100000320 ldxdw r2, [r1 + 0x28e0]
100000328 ldxdw r3, [r1 + 0x79e8]
100000330 jne r2, r3, +0x216 <PT_LOAD#0+0x13e8>
100000338 ldxdw r2, [r1 + 0x28e8]
100000340 ldxdw r3, [r1 + 0x79f0]
100000348 jne r2, r3, +0x213 <PT_LOAD#0+0x13e8>
100000350 ldxdw r2, [r1 + 0x28f0]
100000358 ldxdw r3, [r1 + 0x79f8]
100000360 jne r2, r3, +0x210 <PT_LOAD#0+0x13e8>
100000368 ldxdw r2, [r1 + 0x28f8]
100000370 ldxdw r3, [r1 + 0x7a00]
100000378 jne r2, r3, +0x20d <PT_LOAD#0+0x13e8>
100000380 ldxdw r2, [r1 + 0x2910]
100000388 lddw r3, -0x43924eeefb92650f
100000398 jne r2, r3, +0x209 <PT_LOAD#0+0x13e8>
1000003a0 ldxb r2, [r1 + 0x5179]
1000003a8 jne r2, 0x1, +0x207 <PT_LOAD#0+0x13e8>
1000003b0 lddw r2, -0x2f08bf851b704356
1000003c0 stxdw [r1 + 0x60], r2
1000003c8 ldxdw r2, [r1 + 0x28c0]
1000003d0 ldxdw r3, [r1 + 0x28c8]
1000003d8 ldxdw r4, [r1 + 0x28d0]
1000003e0 ldxdw r5, [r1 + 0x28d8]
1000003e8 stxdw [r1 + 0x68], r2
1000003f0 stxdw [r1 + 0x70], r3
1000003f8 stxdw [r1 + 0x78], r4
100000400 stxdw [r1 + 0x80], r5
100000408 ldxdw r2, [r1 + 0x5180]
100000410 ldxdw r3, [r1 + 0x5188]
100000418 ldxdw r4, [r1 + 0x5190]
100000420 ldxdw r5, [r1 + 0x5198]
100000428 stxdw [r1 + 0x88], r2
100000430 stxdw [r1 + 0x90], r3
100000438 stxdw [r1 + 0x98], r4
100000440 stxdw [r1 + 0xa0], r5
100000448 mov64 r2, 0x0
100000450 stxdw [r1 + 0xa8], r2
100000458 mov64 r0, 0x0
100000460 exit
100000468 ldxdw r2, [r1 + 0x0]
100000470 jne r2, 0x3, +0x15a <PT_LOAD#0+0xf48>
100000478 ldxb r2, [r1 + 0x8]
100000480 jne r2, 0xff, +0x158 <PT_LOAD#0+0xf48>
100000488 ldxdw r2, [r1 + 0x58]
100000490 jne r2, 0x60, +0x156 <PT_LOAD#0+0xf48>
100000498 ldxb r2, [r1 + 0x28c8]
1000004a0 jne r2, 0xff, +0x154 <PT_LOAD#0+0xf48>
1000004a8 ldxdw r2, [r1 + 0x2918]
1000004b0 jne r2, 0x50, +0x152 <PT_LOAD#0+0xf48>
1000004b8 ldxb r2, [r1 + 0x5178]
1000004c0 jne r2, 0xff, +0x150 <PT_LOAD#0+0xf48>
1000004c8 ldxdw r2, [r1 + 0x51c8]
1000004d0 jne r2, 0x0, +0x14e <PT_LOAD#0+0xf48>
1000004d8 ldxdw r2, [r1 + 0x79d8]
1000004e0 jeq r2, 0x20, +0x3 <PT_LOAD#0+0x500>
1000004e8 jeq r2, 0x18, +0x2 <PT_LOAD#0+0x500>
1000004f0 jeq r2, 0x10, +0x1 <PT_LOAD#0+0x500>
1000004f8 ja +0x149 <PT_LOAD#0+0xf48>
100000500 ldxdw r2, [r1 + 0x79e0]
100000508 stxdw [r10 - 0x40], r2
100000510 ldxb r2, [r1 + 0xa]
100000518 jne r2, 0x1, +0x1d9 <PT_LOAD#0+0x13e8>
100000520 ldxdw r2, [r1 + 0x30]
100000528 ldxdw r9, [r1 + 0x79d8]
100000530 mov64 r4, r1
100000538 add64 r4, r9
100000540 ldxdw r3, [r4 + 0x79e0]
100000548 jne r2, r3, +0x1d3 <PT_LOAD#0+0x13e8>
100000550 ldxdw r2, [r1 + 0x38]
100000558 ldxdw r3, [r4 + 0x79e8]
100000560 jne r2, r3, +0x1d0 <PT_LOAD#0+0x13e8>
100000568 ldxdw r2, [r1 + 0x40]
100000570 ldxdw r3, [r4 + 0x79f0]
100000578 jne r2, r3, +0x1cd <PT_LOAD#0+0x13e8>
100000580 ldxdw r2, [r1 + 0x48]
100000588 ldxdw r3, [r4 + 0x79f8]
100000590 jne r2, r3, +0x1ca <PT_LOAD#0+0x13e8>
100000598 ldxdw r2, [r1 + 0x60]
1000005a0 lddw r3, -0x43924eeefb92650f
1000005b0 jne r2, r3, +0x1c6 <PT_LOAD#0+0x13e8>
1000005b8 ldxb r2, [r1 + 0x28ca]
1000005c0 jne r2, 0x1, +0x1c4 <PT_LOAD#0+0x13e8>
1000005c8 ldxdw r2, [r1 + 0x28f0]
1000005d0 ldxdw r3, [r4 + 0x79e0]
1000005d8 jne r2, r3, +0x1c1 <PT_LOAD#0+0x13e8>
1000005e0 ldxdw r2, [r1 + 0x28f8]
1000005e8 ldxdw r3, [r4 + 0x79e8]
1000005f0 jne r2, r3, +0x1be <PT_LOAD#0+0x13e8>
1000005f8 ldxdw r2, [r1 + 0x2900]
100000600 ldxdw r3, [r4 + 0x79f0]
100000608 jne r2, r3, +0x1bb <PT_LOAD#0+0x13e8>
100000610 ldxdw r2, [r1 + 0x2908]
100000618 ldxdw r3, [r4 + 0x79f8]
100000620 jne r2, r3, +0x1b8 <PT_LOAD#0+0x13e8>
100000628 ldxdw r2, [r1 + 0x2920]
100000630 lddw r3, -0x2f08bf851b704356
100000640 jne r2, r3, +0x1b4 <PT_LOAD#0+0x13e8>
100000648 ldxb r2, [r1 + 0x5179]
100000650 jne r2, 0x1, +0x1b2 <PT_LOAD#0+0x13e8>
100000658 ldxdw r2, [r1 + 0x2928]
100000660 ldxdw r3, [r1 + 0x10]
100000668 jne r2, r3, +0x1b5 <PT_LOAD#0+0x1418>
100000670 ldxdw r2, [r1 + 0x2930]
100000678 ldxdw r3, [r1 + 0x18]
100000680 jne r2, r3, +0x1b2 <PT_LOAD#0+0x1418>
100000688 ldxdw r2, [r1 + 0x2938]
100000690 ldxdw r3, [r1 + 0x20]
100000698 jne r2, r3, +0x1af <PT_LOAD#0+0x1418>
1000006a0 ldxdw r2, [r1 + 0x2940]
1000006a8 ldxdw r3, [r1 + 0x28]
1000006b0 jne r2, r3, +0x1ac <PT_LOAD#0+0x1418>
1000006b8 ldxdw r2, [r1 + 0x2948]
1000006c0 ldxdw r3, [r1 + 0x5180]
1000006c8 jne r2, r3, +0x1a9 <PT_LOAD#0+0x1418>
1000006d0 ldxdw r2, [r1 + 0x2950]
1000006d8 ldxdw r3, [r1 + 0x5188]
1000006e0 jne r2, r3, +0x1a6 <PT_LOAD#0+0x1418>
1000006e8 ldxdw r2, [r1 + 0x2958]
1000006f0 ldxdw r3, [r1 + 0x5190]
1000006f8 jne r2, r3, +0x1a3 <PT_LOAD#0+0x1418>
100000700 ldxdw r2, [r1 + 0x2960]
100000708 ldxdw r3, [r1 + 0x5198]
100000710 jne r2, r3, +0x1a0 <PT_LOAD#0+0x1418>
100000718 ldxdw r2, [r10 - 0x40]
100000720 lddw r3, -0x2bce856fc3f9e4c5
100000730 jeq r2, r3, +0x7 <PT_LOAD#0+0x770>
100000738 lddw r3, -0x490d1ead7639dc0e
100000748 jeq r2, r3, +0x7 <PT_LOAD#0+0x788>
100000750 lddw r3, -0x1e9e3bb96aa9f348
100000760 jeq r2, r3, +0x7 <PT_LOAD#0+0x7a0>
100000768 ja +0xfb <PT_LOAD#0+0xf48>
100000770 ldxdw r2, [r1 + 0x79d8]
100000778 jeq r2, 0x20, +0x7 <PT_LOAD#0+0x7b8>
100000780 ja +0xf8 <PT_LOAD#0+0xf48>
100000788 ldxdw r2, [r1 + 0x79d8]
100000790 jeq r2, 0x18, +0x54 <PT_LOAD#0+0xa38>
100000798 ja +0xf5 <PT_LOAD#0+0xf48>
1000007a0 ldxdw r2, [r1 + 0x79d8]
1000007a8 jeq r2, 0x10, +0xbc <PT_LOAD#0+0xd90>
1000007b0 ja +0xf2 <PT_LOAD#0+0xf48>
1000007b8 ldxdw r2, [r1 + 0x98]
1000007c0 jne r2, 0x0, +0x18c <PT_LOAD#0+0x1428>
1000007c8 ldxdw r2, [r1 + 0x88]
1000007d0 jne r2, 0x0, +0x18a <PT_LOAD#0+0x1428>
1000007d8 ldxdw r2, [r1 + 0x90]
1000007e0 jne r2, 0x0, +0x188 <PT_LOAD#0+0x1428>
1000007e8 ldxdw r2, [r1 + 0x79e8]
1000007f0 jle r2, 0x0, +0x188 <PT_LOAD#0+0x1438>
1000007f8 ldxdw r2, [r1 + 0x79f0]
100000800 jle r2, 0x0, +0x186 <PT_LOAD#0+0x1438>
100000808 ldxdw r2, [r1 + 0x79e8]
100000810 lddw r3, 0xffffffff
100000820 jgt r2, r3, +0x184 <PT_LOAD#0+0x1448>
100000828 ldxdw r2, [r1 + 0x79f0]
100000830 lddw r3, 0xffffffff
100000840 jgt r2, r3, +0x180 <PT_LOAD#0+0x1448>
100000848 ldxdw r2, [r1 + 0x79f8]
100000850 jle r2, 0x0, +0x180 <PT_LOAD#0+0x1458>
100000858 ldxdw r2, [r1 + 0x79f8]
100000860 lddw r3, 0xffffffff
100000870 jgt r2, r3, +0x17c <PT_LOAD#0+0x1458>
100000878 ldxdw r2, [r1 + 0x2968]
100000880 jne r2, 0x0, +0x17c <PT_LOAD#0+0x1468>
100000888 ldxdw r2, [r1 + 0x79f8]
100000890 ldxdw r3, [r1 + 0x79f8]
100000898 mov64 r0, r2
1000008a0 mul64 r2, r3
1000008a8 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x8c8>
1000008b0 mov64 r4, r2
1000008b8 div64 r4, r3
1000008c0 jne r4, r0, +0x178 <PT_LOAD#0+0x1488>
1000008c8 ldxdw r3, [r1 + 0x79e8]
1000008d0 ldxdw r4, [r1 + 0x79f0]
1000008d8 mov64 r0, r3
1000008e0 mul64 r3, r4
1000008e8 jeq r4, 0x0, +0x3 <PT_LOAD#0+0x908>
1000008f0 mov64 r5, r3
1000008f8 div64 r5, r4
100000900 jne r5, r0, +0x170 <PT_LOAD#0+0x1488>
100000908 jgt r2, r3, +0x16d <PT_LOAD#0+0x1478>
100000910 ldxdw r2, [r1 + 0x79f8]
100000918 lddw r3, 0xffffffff
100000928 jge r2, r3, +0x17 <PT_LOAD#0+0x9e8>
100000930 ldxdw r2, [r1 + 0x79f8]
100000938 mov64 r3, 0x1
100000940 add64 r2, r3
100000948 jlt r2, r3, +0x167 <PT_LOAD#0+0x1488>
100000950 ldxdw r3, [r1 + 0x79f8]
100000958 mov64 r4, 0x1
100000960 add64 r3, r4
100000968 jlt r3, r4, +0x163 <PT_LOAD#0+0x1488>
100000970 mov64 r0, r2
100000978 mul64 r2, r3
100000980 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x9a0>
100000988 mov64 r4, r2
100000990 div64 r4, r3
100000998 jne r4, r0, +0x15d <PT_LOAD#0+0x1488>
1000009a0 ldxdw r3, [r1 + 0x79e8]
1000009a8 ldxdw r4, [r1 + 0x79f0]
1000009b0 mov64 r0, r3
1000009b8 mul64 r3, r4
1000009c0 jeq r4, 0x0, +0x3 <PT_LOAD#0+0x9e0>
1000009c8 mov64 r5, r3
1000009d0 div64 r5, r4
1000009d8 jne r5, r0, +0x155 <PT_LOAD#0+0x1488>
1000009e0 jle r2, r3, +0x156 <PT_LOAD#0+0x1498>
1000009e8 ldxdw r2, [r1 + 0x79e8]
1000009f0 stxdw [r1 + 0x88], r2
1000009f8 ldxdw r2, [r1 + 0x79f0]
100000a00 stxdw [r1 + 0x90], r2
100000a08 ldxdw r2, [r1 + 0x79f8]
100000a10 stxdw [r1 + 0x98], r2
100000a18 ldxdw r2, [r1 + 0x79f8]
100000a20 stxdw [r1 + 0x2968], r2
100000a28 mov64 r0, 0x0
100000a30 exit
100000a38 ldxdw r2, [r1 + 0x98]
100000a40 jle r2, 0x0, +0x14e <PT_LOAD#0+0x14b8>
100000a48 ldxdw r2, [r1 + 0x88]
100000a50 jle r2, 0x0, +0x14c <PT_LOAD#0+0x14b8>
100000a58 ldxdw r2, [r1 + 0x90]
100000a60 jle r2, 0x0, +0x14a <PT_LOAD#0+0x14b8>
100000a68 ldxdw r2, [r1 + 0x79e8]
100000a70 jle r2, 0x0, +0x14a <PT_LOAD#0+0x14c8>
100000a78 ldxdw r2, [r1 + 0x79e8]
100000a80 lddw r3, 0xffffffff
100000a90 jgt r2, r3, +0x146 <PT_LOAD#0+0x14c8>
100000a98 ldxdw r2, [r1 + 0x79f0]
100000aa0 lddw r3, 0xffffffff
100000ab0 jgt r2, r3, +0x142 <PT_LOAD#0+0x14c8>
100000ab8 ldxdw r2, [r1 + 0x79e8]
100000ac0 ldxdw r3, [r1 + 0x90]
100000ac8 mov64 r0, r2
100000ad0 mul64 r2, r3
100000ad8 jeq r3, 0x0, +0x3 <PT_LOAD#0+0xaf8>
100000ae0 mov64 r4, r2
100000ae8 div64 r4, r3
100000af0 jne r4, r0, +0x132 <PT_LOAD#0+0x1488>
100000af8 stxdw [r10 - 0x8], r2
100000b00 ldxdw r2, [r1 + 0x88]
100000b08 stxdw [r10 - 0x10], r2
100000b10 ldxdw r2, [r10 - 0x8]
100000b18 ldxdw r3, [r10 - 0x10]
100000b20 add64 r2, r3
100000b28 jlt r2, r3, +0x12b <PT_LOAD#0+0x1488>
100000b30 mov64 r3, 0x1
100000b38 jlt r2, r3, +0x129 <PT_LOAD#0+0x1488>
100000b40 sub64 r2, r3
100000b48 ldxdw r3, [r10 - 0x10]
100000b50 jeq r3, 0x0, +0x126 <PT_LOAD#0+0x1488>
100000b58 div64 r2, r3
100000b60 stxdw [r10 - 0x18], r2
100000b68 ldxdw r6, [r1 + 0x79e8]
100000b70 ldxdw r7, [r1 + 0x98]
100000b78 ldxdw r8, [r1 + 0x88]
100000b80 call 0x15c
100000b88 jne r5, 0x0, +0x11f <PT_LOAD#0+0x1488>
100000b90 mov64 r2, r0
100000b98 stxdw [r10 - 0x38], r2
100000ba0 ldxdw r2, [r10 - 0x18]
100000ba8 lddw r3, 0xffffffff
100000bb8 jgt r2, r3, +0x123 <PT_LOAD#0+0x14d8>
100000bc0 ldxdw r2, [r1 + 0x88]
100000bc8 ldxdw r3, [r1 + 0x79e8]
100000bd0 add64 r2, r3
100000bd8 jlt r2, r3, +0x115 <PT_LOAD#0+0x1488>
100000be0 lddw r3, 0xffffffff
100000bf0 jgt r2, r3, +0x11e <PT_LOAD#0+0x14e8>
100000bf8 ldxdw r2, [r1 + 0x90]
100000c00 ldxdw r3, [r10 - 0x18]
100000c08 add64 r2, r3
100000c10 jlt r2, r3, +0x10e <PT_LOAD#0+0x1488>
100000c18 lddw r3, 0xffffffff
100000c28 jgt r2, r3, +0x119 <PT_LOAD#0+0x14f8>
100000c30 ldxdw r2, [r1 + 0x98]
100000c38 ldxdw r3, [r10 - 0x38]
100000c40 add64 r2, r3
100000c48 jlt r2, r3, +0x107 <PT_LOAD#0+0x1488>
100000c50 lddw r3, 0xffffffff
100000c60 jgt r2, r3, +0x114 <PT_LOAD#0+0x1508>
100000c68 ldxdw r2, [r10 - 0x38]
100000c70 jle r2, 0x0, +0x114 <PT_LOAD#0+0x1518>
100000c78 ldxdw r2, [r10 - 0x18]
100000c80 ldxdw r3, [r1 + 0x79f0]
100000c88 jgt r2, r3, +0x113 <PT_LOAD#0+0x1528>
100000c90 ldxdw r2, [r1 + 0x2968]
100000c98 ldxdw r3, [r1 + 0x98]
100000ca0 jgt r2, r3, +0x112 <PT_LOAD#0+0x1538>
100000ca8 ldxdw r2, [r1 + 0x2968]
100000cb0 ldxdw r3, [r10 - 0x38]
100000cb8 add64 r2, r3
100000cc0 jlt r2, r3, +0xf8 <PT_LOAD#0+0x1488>
100000cc8 lddw r3, 0xffffffff
100000cd8 jgt r2, r3, +0x10d <PT_LOAD#0+0x1548>
100000ce0 ldxdw r2, [r1 + 0x88]
100000ce8 ldxdw r3, [r1 + 0x79e8]
100000cf0 add64 r2, r3
100000cf8 jlt r2, r3, +0xf1 <PT_LOAD#0+0x1488>
100000d00 stxdw [r1 + 0x88], r2
100000d08 ldxdw r2, [r1 + 0x90]
100000d10 ldxdw r3, [r10 - 0x18]
100000d18 add64 r2, r3
100000d20 jlt r2, r3, +0xec <PT_LOAD#0+0x1488>
100000d28 stxdw [r1 + 0x90], r2
100000d30 ldxdw r2, [r1 + 0x98]
100000d38 ldxdw r3, [r10 - 0x38]
100000d40 add64 r2, r3
100000d48 jlt r2, r3, +0xe7 <PT_LOAD#0+0x1488>
100000d50 stxdw [r1 + 0x98], r2
100000d58 ldxdw r2, [r1 + 0x2968]
100000d60 ldxdw r3, [r10 - 0x38]
100000d68 add64 r2, r3
100000d70 jlt r2, r3, +0xe2 <PT_LOAD#0+0x1488>
100000d78 stxdw [r1 + 0x2968], r2
100000d80 mov64 r0, 0x0
100000d88 exit
100000d90 ldxdw r2, [r1 + 0x98]
100000d98 jle r2, 0x0, +0xf9 <PT_LOAD#0+0x1568>
100000da0 ldxdw r2, [r1 + 0x88]
100000da8 jle r2, 0x0, +0xf7 <PT_LOAD#0+0x1568>
100000db0 ldxdw r2, [r1 + 0x90]
100000db8 jle r2, 0x0, +0xf5 <PT_LOAD#0+0x1568>
100000dc0 ldxdw r2, [r1 + 0x79e8]
100000dc8 jle r2, 0x0, +0xf5 <PT_LOAD#0+0x1578>
100000dd0 ldxdw r2, [r1 + 0x79e8]
100000dd8 lddw r3, 0xffffffff
100000de8 jgt r2, r3, +0xf1 <PT_LOAD#0+0x1578>
100000df0 ldxdw r2, [r1 + 0x79e8]
100000df8 ldxdw r3, [r1 + 0x2968]
100000e00 jgt r2, r3, +0xf0 <PT_LOAD#0+0x1588>
100000e08 ldxdw r6, [r1 + 0x79e8]
100000e10 ldxdw r7, [r1 + 0x88]
100000e18 ldxdw r8, [r1 + 0x98]
100000e20 call 0x108
100000e28 jne r5, 0x0, +0xcb <PT_LOAD#0+0x1488>
100000e30 mov64 r2, r0
100000e38 stxdw [r10 - 0x20], r2
100000e40 ldxdw r6, [r1 + 0x79e8]
100000e48 ldxdw r7, [r1 + 0x90]
100000e50 ldxdw r8, [r1 + 0x98]
100000e58 call 0x101
100000e60 jne r5, 0x0, +0xc4 <PT_LOAD#0+0x1488>
100000e68 mov64 r2, r0
100000e70 stxdw [r10 - 0x40], r2
100000e78 ldxdw r2, [r10 - 0x20]
100000e80 jgt r2, 0x0, +0x2 <PT_LOAD#0+0xe98>
100000e88 ldxdw r2, [r10 - 0x40]
100000e90 jle r2, 0x0, +0xe0 <PT_LOAD#0+0x1598>
100000e98 ldxdw r2, [r1 + 0x88]
100000ea0 ldxdw r3, [r10 - 0x20]
100000ea8 jlt r2, r3, +0xbb <PT_LOAD#0+0x1488>
100000eb0 sub64 r2, r3
100000eb8 stxdw [r1 + 0x88], r2
100000ec0 ldxdw r2, [r1 + 0x90]
100000ec8 ldxdw r3, [r10 - 0x40]
100000ed0 jlt r2, r3, +0xb6 <PT_LOAD#0+0x1488>
100000ed8 sub64 r2, r3
100000ee0 stxdw [r1 + 0x90], r2
100000ee8 ldxdw r2, [r1 + 0x98]
100000ef0 ldxdw r3, [r1 + 0x79e8]
100000ef8 jlt r2, r3, +0xb1 <PT_LOAD#0+0x1488>
100000f00 sub64 r2, r3
100000f08 stxdw [r1 + 0x98], r2
100000f10 ldxdw r2, [r1 + 0x2968]
100000f18 ldxdw r3, [r1 + 0x79e8]
100000f20 jlt r2, r3, +0xac <PT_LOAD#0+0x1488>
100000f28 sub64 r2, r3
100000f30 stxdw [r1 + 0x2968], r2
100000f38 mov64 r0, 0x0
100000f40 exit
100000f48 ldxdw r2, [r1 + 0x0]
100000f50 jne r2, 0x1, +0x90 <PT_LOAD#0+0x13d8>
100000f58 ldxb r2, [r1 + 0x8]
100000f60 jne r2, 0xff, +0x8e <PT_LOAD#0+0x13d8>
100000f68 ldxdw r2, [r1 + 0x58]
100000f70 jne r2, 0x60, +0x8c <PT_LOAD#0+0x13d8>
100000f78 ldxdw r2, [r1 + 0x28c8]
100000f80 jne r2, 0x18, +0x8a <PT_LOAD#0+0x13d8>
100000f88 ldxdw r2, [r1 + 0x28d0]
100000f90 lddw r3, 0x607eecad9d530539
100000fa0 jne r2, r3, +0x164 <PT_LOAD#0+0x1ac8>
100000fa8 ldxb r2, [r1 + 0xa]
100000fb0 jne r2, 0x1, +0x86 <PT_LOAD#0+0x13e8>
100000fb8 ldxdw r2, [r1 + 0x30]
100000fc0 ldxdw r3, [r1 + 0x28e8]
100000fc8 jne r2, r3, +0x83 <PT_LOAD#0+0x13e8>
100000fd0 ldxdw r2, [r1 + 0x38]
100000fd8 ldxdw r3, [r1 + 0x28f0]
100000fe0 jne r2, r3, +0x80 <PT_LOAD#0+0x13e8>
100000fe8 ldxdw r2, [r1 + 0x40]
100000ff0 ldxdw r3, [r1 + 0x28f8]
100000ff8 jne r2, r3, +0x7d <PT_LOAD#0+0x13e8>
100001000 ldxdw r2, [r1 + 0x48]
100001008 ldxdw r3, [r1 + 0x2900]
100001010 jne r2, r3, +0x7a <PT_LOAD#0+0x13e8>
100001018 ldxdw r2, [r1 + 0x60]
100001020 lddw r3, -0x43924eeefb92650f
100001030 jne r2, r3, +0x76 <PT_LOAD#0+0x13e8>
100001038 ldxdw r2, [r1 + 0x98]
100001040 jle r2, 0x0, +0xac <PT_LOAD#0+0x15a8>
100001048 ldxdw r2, [r1 + 0x88]
100001050 jle r2, 0x0, +0xaa <PT_LOAD#0+0x15a8>
100001058 ldxdw r2, [r1 + 0x90]
100001060 jle r2, 0x0, +0xa8 <PT_LOAD#0+0x15a8>
100001068 ldxdw r2, [r1 + 0xb0]
100001070 jgt r2, 0x3e8, +0xa8 <PT_LOAD#0+0x15b8>
100001078 ldxdw r2, [r1 + 0xb8]
100001080 ldxdw r3, [r1 + 0xb0]
100001088 jgt r2, r3, +0xa5 <PT_LOAD#0+0x15b8>
100001090 ldxdw r2, [r1 + 0x28d8]
100001098 jle r2, 0x0, +0xa5 <PT_LOAD#0+0x15c8>
1000010a0 ldxdw r2, [r1 + 0x28d8]
1000010a8 lddw r3, 0xffffffff
1000010b8 jgt r2, r3, +0xa1 <PT_LOAD#0+0x15c8>
1000010c0 ldxdw r2, [r1 + 0x28e0]
1000010c8 lddw r3, 0xffffffff
1000010d8 jgt r2, r3, +0x9d <PT_LOAD#0+0x15c8>
1000010e0 ldxdw r2, [r1 + 0xb0]
1000010e8 jne r2, 0x0, +0x2 <PT_LOAD#0+0x1100>
1000010f0 mov64 r2, 0x0
1000010f8 ja +0x15 <PT_LOAD#0+0x11a8>
100001100 ldxdw r2, [r1 + 0x28d8]
100001108 ldxdw r3, [r1 + 0xb0]
100001110 mov64 r0, r2
100001118 mul64 r2, r3
100001120 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x1140>
100001128 mov64 r4, r2
100001130 div64 r4, r3
100001138 jne r4, r0, +0x69 <PT_LOAD#0+0x1488>
100001140 stxdw [r10 - 0x8], r2
100001148 mov64 r2, 0x2710
100001150 stxdw [r10 - 0x10], r2
100001158 ldxdw r2, [r10 - 0x8]
100001160 ldxdw r3, [r10 - 0x10]
100001168 add64 r2, r3
100001170 jlt r2, r3, +0x62 <PT_LOAD#0+0x1488>
100001178 mov64 r3, 0x1
100001180 jlt r2, r3, +0x60 <PT_LOAD#0+0x1488>
100001188 sub64 r2, r3
100001190 ldxdw r3, [r10 - 0x10]
100001198 jeq r3, 0x0, +0x5d <PT_LOAD#0+0x1488>
1000011a0 div64 r2, r3
1000011a8 stxdw [r10 - 0x18], r2
1000011b0 ldxdw r2, [r1 + 0xb0]
1000011b8 jne r2, 0x0, +0x2 <PT_LOAD#0+0x11d0>
1000011c0 mov64 r2, 0x0
1000011c8 ja +0x6 <PT_LOAD#0+0x1200>
1000011d0 ldxdw r6, [r10 - 0x18]
1000011d8 ldxdw r7, [r1 + 0xb8]
1000011e0 ldxdw r8, [r1 + 0xb0]
1000011e8 call 0x8f
1000011f0 jne r5, 0x0, +0x52 <PT_LOAD#0+0x1488>
1000011f8 mov64 r2, r0
100001200 stxdw [r10 - 0x38], r2
100001208 ldxdw r2, [r1 + 0x28d8]
100001210 ldxdw r3, [r10 - 0x18]
100001218 jlt r2, r3, +0x4d <PT_LOAD#0+0x1488>
100001220 sub64 r2, r3
100001228 stxdw [r10 - 0x40], r2
100001230 ldxdw r6, [r1 + 0x90]
100001238 ldxdw r7, [r10 - 0x40]
100001240 ldxdw r2, [r1 + 0x88]
100001248 ldxdw r3, [r10 - 0x40]
100001250 add64 r2, r3
100001258 jlt r2, r3, +0x45 <PT_LOAD#0+0x1488>
100001260 mov64 r8, r2
100001268 call 0x7f
100001270 jne r5, 0x0, +0x42 <PT_LOAD#0+0x1488>
100001278 mov64 r2, r0
100001280 stxdw [r10 - 0x60], r2
100001288 ldxdw r2, [r1 + 0x88]
100001290 ldxdw r3, [r1 + 0x28d8]
100001298 add64 r2, r3
1000012a0 jlt r2, r3, +0x3c <PT_LOAD#0+0x1488>
1000012a8 ldxdw r3, [r10 - 0x38]
1000012b0 jlt r2, r3, +0x3a <PT_LOAD#0+0x1488>
1000012b8 sub64 r2, r3
1000012c0 lddw r3, 0xffffffff
1000012d0 jgt r2, r3, +0x60 <PT_LOAD#0+0x15d8>
1000012d8 ldxdw r2, [r1 + 0xa0]
1000012e0 ldxdw r3, [r10 - 0x38]
1000012e8 add64 r2, r3
1000012f0 jlt r2, r3, +0x32 <PT_LOAD#0+0x1488>
1000012f8 lddw r3, 0xffffffff
100001308 jgt r2, r3, +0x5b <PT_LOAD#0+0x15e8>
100001310 ldxdw r2, [r10 - 0x60]
100001318 jle r2, 0x0, +0x5b <PT_LOAD#0+0x15f8>
100001320 ldxdw r2, [r10 - 0x60]
100001328 ldxdw r3, [r1 + 0x28e0]
100001330 jlt r2, r3, +0x58 <PT_LOAD#0+0x15f8>
100001338 ldxdw r2, [r1 + 0x88]
100001340 ldxdw r3, [r1 + 0x28d8]
100001348 add64 r2, r3
100001350 jlt r2, r3, +0x26 <PT_LOAD#0+0x1488>
100001358 ldxdw r3, [r10 - 0x38]
100001360 jlt r2, r3, +0x24 <PT_LOAD#0+0x1488>
100001368 sub64 r2, r3
100001370 stxdw [r1 + 0x88], r2
100001378 ldxdw r2, [r1 + 0x90]
100001380 ldxdw r3, [r10 - 0x60]
100001388 jlt r2, r3, +0x1f <PT_LOAD#0+0x1488>
100001390 sub64 r2, r3
100001398 stxdw [r1 + 0x90], r2
1000013a0 ldxdw r2, [r1 + 0xa0]
1000013a8 ldxdw r3, [r10 - 0x38]
1000013b0 add64 r2, r3
1000013b8 jlt r2, r3, +0x19 <PT_LOAD#0+0x1488>
1000013c0 stxdw [r1 + 0xa0], r2
1000013c8 mov64 r0, 0x0
1000013d0 ja +0xeb <PT_LOAD#0+0x1b30>
1000013d8 mov64 r0, 0x3
1000013e0 ja +0xe9 <PT_LOAD#0+0x1b30>
1000013e8 mov64 r0, 0x1
1000013f0 ja +0xe7 <PT_LOAD#0+0x1b30>
1000013f8 mov64 r0, 0x1770
100001400 ja +0xe5 <PT_LOAD#0+0x1b30>
100001408 mov64 r0, 0x1771
100001410 ja +0xe3 <PT_LOAD#0+0x1b30>
100001418 mov64 r0, 0x1772
100001420 ja +0xe1 <PT_LOAD#0+0x1b30>
100001428 mov64 r0, 0x1773
100001430 ja +0xdf <PT_LOAD#0+0x1b30>
100001438 mov64 r0, 0x1774
100001440 ja +0xdd <PT_LOAD#0+0x1b30>
100001448 mov64 r0, 0x1775
100001450 ja +0xdb <PT_LOAD#0+0x1b30>
100001458 mov64 r0, 0x1776
100001460 ja +0xd9 <PT_LOAD#0+0x1b30>
100001468 mov64 r0, 0x1777
100001470 ja +0xd7 <PT_LOAD#0+0x1b30>
100001478 mov64 r0, 0x1778
100001480 ja +0xd5 <PT_LOAD#0+0x1b30>
100001488 mov64 r0, 0x2
100001490 ja +0xd3 <PT_LOAD#0+0x1b30>
100001498 mov64 r0, 0x1779
1000014a0 ja +0xd1 <PT_LOAD#0+0x1b30>
1000014a8 mov64 r0, 0x177a
1000014b0 ja +0xcf <PT_LOAD#0+0x1b30>
1000014b8 mov64 r0, 0x177b
1000014c0 ja +0xcd <PT_LOAD#0+0x1b30>
1000014c8 mov64 r0, 0x177c
1000014d0 ja +0xcb <PT_LOAD#0+0x1b30>
1000014d8 mov64 r0, 0x177d
1000014e0 ja +0xc9 <PT_LOAD#0+0x1b30>
1000014e8 mov64 r0, 0x177e
1000014f0 ja +0xc7 <PT_LOAD#0+0x1b30>
1000014f8 mov64 r0, 0x177f
100001500 ja +0xc5 <PT_LOAD#0+0x1b30>
100001508 mov64 r0, 0x1780
100001510 ja +0xc3 <PT_LOAD#0+0x1b30>
100001518 mov64 r0, 0x1781
100001520 ja +0xc1 <PT_LOAD#0+0x1b30>
100001528 mov64 r0, 0x1782
100001530 ja +0xbf <PT_LOAD#0+0x1b30>
100001538 mov64 r0, 0x1783
100001540 ja +0xbd <PT_LOAD#0+0x1b30>
100001548 mov64 r0, 0x1784
100001550 ja +0xbb <PT_LOAD#0+0x1b30>
100001558 mov64 r0, 0x1785
100001560 ja +0xb9 <PT_LOAD#0+0x1b30>
100001568 mov64 r0, 0x1786
100001570 ja +0xb7 <PT_LOAD#0+0x1b30>
100001578 mov64 r0, 0x1787
100001580 ja +0xb5 <PT_LOAD#0+0x1b30>
100001588 mov64 r0, 0x1788
100001590 ja +0xb3 <PT_LOAD#0+0x1b30>
100001598 mov64 r0, 0x1789
1000015a0 ja +0xb1 <PT_LOAD#0+0x1b30>
1000015a8 mov64 r0, 0x178a
1000015b0 ja +0xaf <PT_LOAD#0+0x1b30>
1000015b8 mov64 r0, 0x178b
1000015c0 ja +0xad <PT_LOAD#0+0x1b30>
1000015c8 mov64 r0, 0x178c
1000015d0 ja +0xab <PT_LOAD#0+0x1b30>
1000015d8 mov64 r0, 0x178d
1000015e0 ja +0xa9 <PT_LOAD#0+0x1b30>
1000015e8 mov64 r0, 0x178e
1000015f0 ja +0xa7 <PT_LOAD#0+0x1b30>
1000015f8 mov64 r0, 0x178f
100001600 ja +0xa5 <PT_LOAD#0+0x1b30>
100001608 mov64 r0, 0x1790
100001610 ja +0xa3 <PT_LOAD#0+0x1b30>
100001618 mov64 r0, 0x1791
100001620 ja +0xa1 <PT_LOAD#0+0x1b30>
100001628 mov64 r0, 0x1792
100001630 ja +0x9f <PT_LOAD#0+0x1b30>
100001638 mov64 r0, 0x1793
100001640 ja +0x9d <PT_LOAD#0+0x1b30>
100001648 mov64 r0, 0x1794
100001650 ja +0x9b <PT_LOAD#0+0x1b30>
100001658 mov64 r0, 0x1795
100001660 ja +0x99 <PT_LOAD#0+0x1b30>
100001668 jeq r8, 0x0, +0x89 <PT_LOAD#0+0x1ab8>
100001670 mov64 r4, -0x1
100001678 rsh64 r4, 0x20
100001680 mov64 r2, r6
100001688 and64 r2, r4
100001690 mov64 r3, r6
100001698 rsh64 r3, 0x20
1000016a0 mov64 r0, r7
1000016a8 and64 r0, r4
1000016b0 mov64 r9, r7
1000016b8 rsh64 r9, 0x20
1000016c0 mov64 r5, r6
1000016c8 mul64 r5, r7
1000016d0 mov64 r6, r2
1000016d8 mul64 r6, r0
1000016e0 rsh64 r6, 0x20
1000016e8 mul64 r0, r3
1000016f0 add64 r0, r6
1000016f8 mov64 r6, r0
100001700 and64 r6, r4
100001708 rsh64 r0, 0x20
100001710 mul64 r2, r9
100001718 add64 r2, r6
100001720 rsh64 r2, 0x20
100001728 mul64 r9, r3
100001730 add64 r9, r0
100001738 add64 r9, r2
100001740 mov64 r2, r8
100001748 jne r9, 0x0, +0x3 <PT_LOAD#0+0x1768>
100001750 div64 r5, r2
100001758 mov64 r0, r5
100001760 ja +0x68 <PT_LOAD#0+0x1aa8>
100001768 jge r9, r2, +0x69 <PT_LOAD#0+0x1ab8>
100001770 jgt r2, r4, +0xf <PT_LOAD#0+0x17f0>
100001778 lsh64 r9, 0x20
100001780 mov64 r0, r5
100001788 rsh64 r0, 0x20
100001790 or64 r9, r0
100001798 mov64 r6, r9
1000017a0 div64 r6, r2
1000017a8 mod64 r9, r2
1000017b0 lsh64 r9, 0x20
1000017b8 and64 r5, r4
1000017c0 or64 r9, r5
1000017c8 div64 r9, r2
1000017d0 lsh64 r6, 0x20
1000017d8 add64 r6, r9
1000017e0 mov64 r0, r6
1000017e8 ja +0x57 <PT_LOAD#0+0x1aa8>
1000017f0 jslt r2, 0x0, +0x21 <PT_LOAD#0+0x1900>
1000017f8 mov64 r8, 0x0
100001800 mov64 r0, r2
100001808 rsh64 r0, 0x30
100001810 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1828>
100001818 lsh64 r2, 0x10
100001820 add64 r8, 0x10
100001828 mov64 r0, r2
100001830 rsh64 r0, 0x38
100001838 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1850>
100001840 lsh64 r2, 0x8
100001848 add64 r8, 0x8
100001850 mov64 r0, r2
100001858 rsh64 r0, 0x3c
100001860 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1878>
100001868 lsh64 r2, 0x4
100001870 add64 r8, 0x4
100001878 mov64 r0, r2
100001880 rsh64 r0, 0x3e
100001888 jne r0, 0x0, +0x2 <PT_LOAD#0+0x18a0>
100001890 lsh64 r2, 0x2
100001898 add64 r8, 0x2
1000018a0 mov64 r0, r2
1000018a8 rsh64 r0, 0x3f
1000018b0 jne r0, 0x0, +0x2 <PT_LOAD#0+0x18c8>
1000018b8 lsh64 r2, 0x1
1000018c0 add64 r8, 0x1
1000018c8 mov64 r0, 0x40
1000018d0 sub64 r0, r8
1000018d8 mov64 r7, r5
1000018e0 rsh64 r7, r0
1000018e8 lsh64 r9, r8
1000018f0 or64 r9, r7
1000018f8 lsh64 r5, r8
100001900 mov64 r3, r2
100001908 rsh64 r3, 0x20
100001910 mov64 r8, r2
100001918 and64 r8, r4
100001920 mov64 r6, r5
100001928 rsh64 r6, 0x20
100001930 and64 r5, r4
100001938 mov64 r7, r9
100001940 div64 r7, r3
100001948 mov64 r2, r9
100001950 mod64 r2, r3
100001958 jeq r7, 0x0, +0x26 <PT_LOAD#0+0x1a90>
100001960 jgt r7, r4, +0x16 <PT_LOAD#0+0x1a18>
100001968 mov64 r9, r2
100001970 lsh64 r9, 0x20
100001978 or64 r9, r6
100001980 mov64 r0, r8
100001988 mul64 r0, r7
100001990 jgt r0, r9, +0x10 <PT_LOAD#0+0x1a18>
100001998 sub64 r9, r0
1000019a0 lsh64 r7, 0x20
1000019a8 mov64 r6, r9
1000019b0 div64 r6, r3
1000019b8 mov64 r2, r9
1000019c0 mod64 r2, r3
1000019c8 jgt r6, r4, +0x14 <PT_LOAD#0+0x1a70>
1000019d0 mov64 r9, r2
1000019d8 lsh64 r9, 0x20
1000019e0 or64 r9, r5
1000019e8 mov64 r0, r8
1000019f0 mul64 r0, r6
1000019f8 jgt r0, r9, +0xe <PT_LOAD#0+0x1a70>
100001a00 add64 r7, r6
100001a08 mov64 r0, r7
100001a10 ja +0x12 <PT_LOAD#0+0x1aa8>
100001a18 add64 r7, -0x1
100001a20 add64 r2, r3
100001a28 jgt r2, r4, +0x1 <PT_LOAD#0+0x1a38>
100001a30 ja -0x1b <PT_LOAD#0+0x1960>
100001a38 mov64 r9, r2
100001a40 lsh64 r9, 0x20
100001a48 or64 r9, r6
100001a50 mov64 r0, r8
100001a58 mul64 r0, r7
100001a60 sub64 r9, r0
100001a68 ja -0x1a <PT_LOAD#0+0x19a0>
100001a70 add64 r6, -0x1
100001a78 add64 r2, r3
100001a80 jgt r2, r4, -0x11 <PT_LOAD#0+0x1a00>
100001a88 ja -0x19 <PT_LOAD#0+0x19c8>
100001a90 lsh64 r9, 0x20
100001a98 or64 r9, r6
100001aa0 ja -0x21 <PT_LOAD#0+0x19a0>
100001aa8 mov64 r5, 0x0
100001ab0 exit
100001ab8 mov64 r5, 0x1
100001ac0 exit
100001ac8 lddw r3, -0x5ddb7f9997b53655
100001ad8 jne r2, r3, -0xe1 <PT_LOAD#0+0x13d8>
100001ae0 ldxdw r2, [r1 + 0x88]
100001ae8 ldxdw r3, [r1 + 0x90]
100001af0 stxdw [r1 + 0x88], r3
100001af8 stxdw [r1 + 0x90], r2
100001b00 ldxdw r2, [r1 + 0xa0]
100001b08 ldxdw r3, [r1 + 0xa8]
100001b10 stxdw [r1 + 0xa0], r3
100001b18 stxdw [r1 + 0xa8], r2
100001b20 stdw [r10 - 0x68], 0x1
100001b28 ja -0x171 <PT_LOAD#0+0xfa8>
100001b30 ldxdw r5, [r10 - 0x68]
100001b38 jeq r5, 0x0, +0x8 <PT_LOAD#0+0x1b80>
100001b40 ldxdw r2, [r1 + 0x88]
100001b48 ldxdw r3, [r1 + 0x90]
100001b50 stxdw [r1 + 0x88], r3
100001b58 stxdw [r1 + 0x90], r2
100001b60 ldxdw r2, [r1 + 0xa0]
100001b68 ldxdw r3, [r1 + 0xa8]
100001b70 stxdw [r1 + 0xa0], r3
100001b78 stxdw [r1 + 0xa8], r2
100001b80 exit
