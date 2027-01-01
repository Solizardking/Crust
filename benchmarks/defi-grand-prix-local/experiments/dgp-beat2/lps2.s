
lp-shrunk2.so:	file format elf64-bpf

Disassembly of section PT_LOAD#0:

0000000100000000 <PT_LOAD#0>:
100000000 stdw [r10 - 0x68], 0x0
100000008 lddw r0, 0xffffffff
100000018 stxdw [r10 - 0x70], r0
100000020 ldxdw r2, [r1 + 0x0]
100000028 jne r2, 0x2, +0x3b <PT_LOAD#0+0x208>
100000030 ldxb r2, [r1 + 0x8]
100000038 jne r2, 0xff, +0x39 <PT_LOAD#0+0x208>
100000040 ldxdw r2, [r1 + 0x58]
100000048 jne r2, 0x60, +0x37 <PT_LOAD#0+0x208>
100000050 ldxb r2, [r1 + 0x28c8]
100000058 jne r2, 0xff, +0x35 <PT_LOAD#0+0x208>
100000060 ldxdw r2, [r1 + 0x2918]
100000068 jne r2, 0x0, +0x33 <PT_LOAD#0+0x208>
100000070 ldxdw r2, [r1 + 0x5128]
100000078 jne r2, 0x18, +0x31 <PT_LOAD#0+0x208>
100000080 ldxdw r2, [r1 + 0x5130]
100000088 lddw r3, -0x43bf9730712e6d17
100000098 jne r2, r3, +0x2d <PT_LOAD#0+0x208>
1000000a0 ldxb r2, [r1 + 0x9]
1000000a8 jne r2, 0x1, +0x251 <PT_LOAD#0+0x1338>
1000000b0 ldxb r2, [r1 + 0xa]
1000000b8 jne r2, 0x1, +0x24f <PT_LOAD#0+0x1338>
1000000c0 ldxdw r2, [r1 + 0x30]
1000000c8 ldxdw r3, [r1 + 0x5148]
1000000d0 jne r2, r3, +0x24c <PT_LOAD#0+0x1338>
1000000d8 ldxdw r2, [r1 + 0x38]
1000000e0 ldxdw r3, [r1 + 0x5150]
1000000e8 jne r2, r3, +0x249 <PT_LOAD#0+0x1338>
1000000f0 ldxdw r2, [r1 + 0x40]
1000000f8 ldxdw r3, [r1 + 0x5158]
100000100 jne r2, r3, +0x246 <PT_LOAD#0+0x1338>
100000108 ldxdw r2, [r1 + 0x48]
100000110 ldxdw r3, [r1 + 0x5160]
100000118 jne r2, r3, +0x243 <PT_LOAD#0+0x1338>
100000120 ldxdw r2, [r1 + 0x60]
100000128 jne r2, 0x0, +0x241 <PT_LOAD#0+0x1338>
100000130 ldxb r2, [r1 + 0x28c9]
100000138 jne r2, 0x1, +0x23f <PT_LOAD#0+0x1338>
100000140 lddw r2, -0x43924eeefb92650f
100000150 stxdw [r1 + 0x60], r2
100000158 ldxdw r2, [r1 + 0x5138]
100000160 jgt r2, 0x3e8, +0x23c <PT_LOAD#0+0x1348>
100000168 ldxdw r3, [r1 + 0x5140]
100000170 jgt r3, r2, +0x23c <PT_LOAD#0+0x1358>
100000178 ldxdw r4, [r1 + 0x28d0]
100000180 ldxdw r5, [r1 + 0x28d8]
100000188 ldxdw r6, [r1 + 0x28e0]
100000190 ldxdw r7, [r1 + 0x28e8]
100000198 stxdw [r1 + 0x68], r4
1000001a0 stxdw [r1 + 0x70], r5
1000001a8 stxdw [r1 + 0x78], r6
1000001b0 stxdw [r1 + 0x80], r7
1000001b8 stxdw [r1 + 0xb0], r2
1000001c0 stxdw [r1 + 0xb8], r3
1000001c8 mov64 r3, 0x0
1000001d0 stxdw [r1 + 0x88], r3
1000001d8 stxdw [r1 + 0x90], r3
1000001e0 stxdw [r1 + 0x98], r3
1000001e8 stxdw [r1 + 0xa0], r3
1000001f0 stxdw [r1 + 0xa8], r3
1000001f8 mov64 r0, 0x0
100000200 exit
100000208 ldxdw r2, [r1 + 0x0]
100000210 jne r2, 0x3, +0x4d <PT_LOAD#0+0x480>
100000218 ldxb r2, [r1 + 0x8]
100000220 jne r2, 0xff, +0x4b <PT_LOAD#0+0x480>
100000228 ldxdw r2, [r1 + 0x58]
100000230 jne r2, 0x50, +0x49 <PT_LOAD#0+0x480>
100000238 ldxb r2, [r1 + 0x28b8]
100000240 jne r2, 0xff, +0x47 <PT_LOAD#0+0x480>
100000248 ldxdw r2, [r1 + 0x2908]
100000250 jne r2, 0x60, +0x45 <PT_LOAD#0+0x480>
100000258 ldxb r2, [r1 + 0x5178]
100000260 jne r2, 0xff, +0x43 <PT_LOAD#0+0x480>
100000268 ldxdw r2, [r1 + 0x51c8]
100000270 jne r2, 0x0, +0x41 <PT_LOAD#0+0x480>
100000278 ldxdw r2, [r1 + 0x79d8]
100000280 jne r2, 0x8, +0x3f <PT_LOAD#0+0x480>
100000288 ldxdw r2, [r1 + 0x79e0]
100000290 lddw r3, 0x31f0980f4d2f8087
1000002a0 jne r2, r3, +0x3b <PT_LOAD#0+0x480>
1000002a8 ldxb r2, [r1 + 0x9]
1000002b0 jne r2, 0x1, +0x210 <PT_LOAD#0+0x1338>
1000002b8 ldxb r2, [r1 + 0xa]
1000002c0 jne r2, 0x1, +0x20e <PT_LOAD#0+0x1338>
1000002c8 ldxdw r2, [r1 + 0x30]
1000002d0 ldxdw r3, [r1 + 0x79e8]
1000002d8 jne r2, r3, +0x20b <PT_LOAD#0+0x1338>
1000002e0 ldxdw r2, [r1 + 0x38]
1000002e8 ldxdw r3, [r1 + 0x79f0]
1000002f0 jne r2, r3, +0x208 <PT_LOAD#0+0x1338>
1000002f8 ldxdw r2, [r1 + 0x40]
100000300 ldxdw r3, [r1 + 0x79f8]
100000308 jne r2, r3, +0x205 <PT_LOAD#0+0x1338>
100000310 ldxdw r2, [r1 + 0x48]
100000318 ldxdw r3, [r1 + 0x7a00]
100000320 jne r2, r3, +0x202 <PT_LOAD#0+0x1338>
100000328 ldxdw r2, [r1 + 0x60]
100000330 jne r2, 0x0, +0x200 <PT_LOAD#0+0x1338>
100000338 ldxdw r2, [r1 + 0x28e0]
100000340 ldxdw r3, [r1 + 0x79e8]
100000348 jne r2, r3, +0x1fd <PT_LOAD#0+0x1338>
100000350 ldxdw r2, [r1 + 0x28e8]
100000358 ldxdw r3, [r1 + 0x79f0]
100000360 jne r2, r3, +0x1fa <PT_LOAD#0+0x1338>
100000368 ldxdw r2, [r1 + 0x28f0]
100000370 ldxdw r3, [r1 + 0x79f8]
100000378 jne r2, r3, +0x1f7 <PT_LOAD#0+0x1338>
100000380 ldxdw r2, [r1 + 0x28f8]
100000388 ldxdw r3, [r1 + 0x7a00]
100000390 jne r2, r3, +0x1f4 <PT_LOAD#0+0x1338>
100000398 ldxdw r2, [r1 + 0x2910]
1000003a0 lddw r3, -0x43924eeefb92650f
1000003b0 jne r2, r3, +0x1f0 <PT_LOAD#0+0x1338>
1000003b8 ldxb r2, [r1 + 0x5179]
1000003c0 jne r2, 0x1, +0x1ee <PT_LOAD#0+0x1338>
1000003c8 lddw r2, -0x2f08bf851b704356
1000003d8 stxdw [r1 + 0x60], r2
1000003e0 ldxdw r2, [r1 + 0x28c0]
1000003e8 ldxdw r3, [r1 + 0x28c8]
1000003f0 ldxdw r4, [r1 + 0x28d0]
1000003f8 ldxdw r5, [r1 + 0x28d8]
100000400 stxdw [r1 + 0x68], r2
100000408 stxdw [r1 + 0x70], r3
100000410 stxdw [r1 + 0x78], r4
100000418 stxdw [r1 + 0x80], r5
100000420 ldxdw r2, [r1 + 0x5180]
100000428 ldxdw r3, [r1 + 0x5188]
100000430 ldxdw r4, [r1 + 0x5190]
100000438 ldxdw r5, [r1 + 0x5198]
100000440 stxdw [r1 + 0x88], r2
100000448 stxdw [r1 + 0x90], r3
100000450 stxdw [r1 + 0x98], r4
100000458 stxdw [r1 + 0xa0], r5
100000460 mov64 r2, 0x0
100000468 stxdw [r1 + 0xa8], r2
100000470 mov64 r0, 0x0
100000478 exit
100000480 ldxdw r2, [r1 + 0x0]
100000488 jne r2, 0x3, +0x14a <PT_LOAD#0+0xee0>
100000490 ldxb r2, [r1 + 0x8]
100000498 jne r2, 0xff, +0x148 <PT_LOAD#0+0xee0>
1000004a0 ldxdw r2, [r1 + 0x58]
1000004a8 jne r2, 0x60, +0x146 <PT_LOAD#0+0xee0>
1000004b0 ldxb r2, [r1 + 0x28c8]
1000004b8 jne r2, 0xff, +0x144 <PT_LOAD#0+0xee0>
1000004c0 ldxdw r2, [r1 + 0x2918]
1000004c8 jne r2, 0x50, +0x142 <PT_LOAD#0+0xee0>
1000004d0 ldxb r2, [r1 + 0x5178]
1000004d8 jne r2, 0xff, +0x140 <PT_LOAD#0+0xee0>
1000004e0 ldxdw r2, [r1 + 0x51c8]
1000004e8 jne r2, 0x0, +0x13e <PT_LOAD#0+0xee0>
1000004f0 ldxdw r2, [r1 + 0x79d8]
1000004f8 jeq r2, 0x20, +0x3 <PT_LOAD#0+0x518>
100000500 jeq r2, 0x18, +0x2 <PT_LOAD#0+0x518>
100000508 jeq r2, 0x10, +0x1 <PT_LOAD#0+0x518>
100000510 ja +0x139 <PT_LOAD#0+0xee0>
100000518 ldxdw r2, [r1 + 0x79e0]
100000520 stxdw [r10 - 0x40], r2
100000528 ldxb r2, [r1 + 0xa]
100000530 jne r2, 0x1, +0x1c0 <PT_LOAD#0+0x1338>
100000538 ldxdw r2, [r1 + 0x30]
100000540 ldxdw r9, [r1 + 0x79d8]
100000548 mov64 r4, r1
100000550 add64 r4, r9
100000558 ldxdw r3, [r4 + 0x79e0]
100000560 jne r2, r3, +0x1ba <PT_LOAD#0+0x1338>
100000568 ldxdw r2, [r1 + 0x38]
100000570 ldxdw r3, [r4 + 0x79e8]
100000578 jne r2, r3, +0x1b7 <PT_LOAD#0+0x1338>
100000580 ldxdw r2, [r1 + 0x40]
100000588 ldxdw r3, [r4 + 0x79f0]
100000590 jne r2, r3, +0x1b4 <PT_LOAD#0+0x1338>
100000598 ldxdw r2, [r1 + 0x48]
1000005a0 ldxdw r3, [r4 + 0x79f8]
1000005a8 jne r2, r3, +0x1b1 <PT_LOAD#0+0x1338>
1000005b0 ldxdw r2, [r1 + 0x60]
1000005b8 lddw r3, -0x43924eeefb92650f
1000005c8 jne r2, r3, +0x1ad <PT_LOAD#0+0x1338>
1000005d0 ldxb r2, [r1 + 0x28ca]
1000005d8 jne r2, 0x1, +0x1ab <PT_LOAD#0+0x1338>
1000005e0 ldxdw r2, [r1 + 0x28f0]
1000005e8 ldxdw r3, [r4 + 0x79e0]
1000005f0 jne r2, r3, +0x1a8 <PT_LOAD#0+0x1338>
1000005f8 ldxdw r2, [r1 + 0x28f8]
100000600 ldxdw r3, [r4 + 0x79e8]
100000608 jne r2, r3, +0x1a5 <PT_LOAD#0+0x1338>
100000610 ldxdw r2, [r1 + 0x2900]
100000618 ldxdw r3, [r4 + 0x79f0]
100000620 jne r2, r3, +0x1a2 <PT_LOAD#0+0x1338>
100000628 ldxdw r2, [r1 + 0x2908]
100000630 ldxdw r3, [r4 + 0x79f8]
100000638 jne r2, r3, +0x19f <PT_LOAD#0+0x1338>
100000640 ldxdw r2, [r1 + 0x2920]
100000648 lddw r3, -0x2f08bf851b704356
100000658 jne r2, r3, +0x19b <PT_LOAD#0+0x1338>
100000660 ldxb r2, [r1 + 0x5179]
100000668 jne r2, 0x1, +0x199 <PT_LOAD#0+0x1338>
100000670 ldxdw r2, [r1 + 0x2928]
100000678 ldxdw r3, [r1 + 0x10]
100000680 jne r2, r3, +0x19c <PT_LOAD#0+0x1368>
100000688 ldxdw r2, [r1 + 0x2930]
100000690 ldxdw r3, [r1 + 0x18]
100000698 jne r2, r3, +0x199 <PT_LOAD#0+0x1368>
1000006a0 ldxdw r2, [r1 + 0x2938]
1000006a8 ldxdw r3, [r1 + 0x20]
1000006b0 jne r2, r3, +0x196 <PT_LOAD#0+0x1368>
1000006b8 ldxdw r2, [r1 + 0x2940]
1000006c0 ldxdw r3, [r1 + 0x28]
1000006c8 jne r2, r3, +0x193 <PT_LOAD#0+0x1368>
1000006d0 ldxdw r2, [r1 + 0x2948]
1000006d8 ldxdw r3, [r1 + 0x5180]
1000006e0 jne r2, r3, +0x190 <PT_LOAD#0+0x1368>
1000006e8 ldxdw r2, [r1 + 0x2950]
1000006f0 ldxdw r3, [r1 + 0x5188]
1000006f8 jne r2, r3, +0x18d <PT_LOAD#0+0x1368>
100000700 ldxdw r2, [r1 + 0x2958]
100000708 ldxdw r3, [r1 + 0x5190]
100000710 jne r2, r3, +0x18a <PT_LOAD#0+0x1368>
100000718 ldxdw r2, [r1 + 0x2960]
100000720 ldxdw r3, [r1 + 0x5198]
100000728 jne r2, r3, +0x187 <PT_LOAD#0+0x1368>
100000730 ldxdw r2, [r10 - 0x40]
100000738 lddw r3, -0x2bce856fc3f9e4c5
100000748 jeq r2, r3, +0x7 <PT_LOAD#0+0x788>
100000750 lddw r3, -0x490d1ead7639dc0e
100000760 jeq r2, r3, +0x7 <PT_LOAD#0+0x7a0>
100000768 lddw r3, -0x1e9e3bb96aa9f348
100000778 jeq r2, r3, +0x7 <PT_LOAD#0+0x7b8>
100000780 ja +0xeb <PT_LOAD#0+0xee0>
100000788 ldxdw r2, [r1 + 0x79d8]
100000790 jeq r2, 0x20, +0x7 <PT_LOAD#0+0x7d0>
100000798 ja +0xe8 <PT_LOAD#0+0xee0>
1000007a0 ldxdw r2, [r1 + 0x79d8]
1000007a8 jeq r2, 0x18, +0x50 <PT_LOAD#0+0xa30>
1000007b0 ja +0xe5 <PT_LOAD#0+0xee0>
1000007b8 ldxdw r2, [r1 + 0x79d8]
1000007c0 jeq r2, 0x10, +0xad <PT_LOAD#0+0xd30>
1000007c8 ja +0xe2 <PT_LOAD#0+0xee0>
1000007d0 ldxdw r2, [r1 + 0x98]
1000007d8 jne r2, 0x0, +0x173 <PT_LOAD#0+0x1378>
1000007e0 ldxdw r2, [r1 + 0x88]
1000007e8 jne r2, 0x0, +0x171 <PT_LOAD#0+0x1378>
1000007f0 ldxdw r2, [r1 + 0x90]
1000007f8 jne r2, 0x0, +0x16f <PT_LOAD#0+0x1378>
100000800 ldxdw r2, [r1 + 0x79e8]
100000808 jle r2, 0x0, +0x16f <PT_LOAD#0+0x1388>
100000810 ldxdw r2, [r1 + 0x79f0]
100000818 jle r2, 0x0, +0x16d <PT_LOAD#0+0x1388>
100000820 ldxdw r2, [r1 + 0x79e8]
100000828 ldxdw r3, [r10 - 0x70]
100000830 jgt r2, r3, +0x16c <PT_LOAD#0+0x1398>
100000838 ldxdw r2, [r1 + 0x79f0]
100000840 ldxdw r3, [r10 - 0x70]
100000848 jgt r2, r3, +0x169 <PT_LOAD#0+0x1398>
100000850 ldxdw r2, [r1 + 0x79f8]
100000858 jle r2, 0x0, +0x169 <PT_LOAD#0+0x13a8>
100000860 ldxdw r2, [r1 + 0x79f8]
100000868 ldxdw r3, [r10 - 0x70]
100000870 jgt r2, r3, +0x166 <PT_LOAD#0+0x13a8>
100000878 ldxdw r2, [r1 + 0x2968]
100000880 jne r2, 0x0, +0x166 <PT_LOAD#0+0x13b8>
100000888 ldxdw r2, [r1 + 0x79f8]
100000890 ldxdw r3, [r1 + 0x79f8]
100000898 mov64 r0, r2
1000008a0 mul64 r2, r3
1000008a8 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x8c8>
1000008b0 mov64 r4, r2
1000008b8 div64 r4, r3
1000008c0 jne r4, r0, +0x162 <PT_LOAD#0+0x13d8>
1000008c8 ldxdw r3, [r1 + 0x79e8]
1000008d0 ldxdw r4, [r1 + 0x79f0]
1000008d8 mov64 r0, r3
1000008e0 mul64 r3, r4
1000008e8 jeq r4, 0x0, +0x3 <PT_LOAD#0+0x908>
1000008f0 mov64 r5, r3
1000008f8 div64 r5, r4
100000900 jne r5, r0, +0x15a <PT_LOAD#0+0x13d8>
100000908 jgt r2, r3, +0x157 <PT_LOAD#0+0x13c8>
100000910 ldxdw r2, [r1 + 0x79f8]
100000918 ldxdw r3, [r10 - 0x70]
100000920 jge r2, r3, +0x17 <PT_LOAD#0+0x9e0>
100000928 ldxdw r2, [r1 + 0x79f8]
100000930 mov64 r3, 0x1
100000938 add64 r2, r3
100000940 jlt r2, r3, +0x152 <PT_LOAD#0+0x13d8>
100000948 ldxdw r3, [r1 + 0x79f8]
100000950 mov64 r4, 0x1
100000958 add64 r3, r4
100000960 jlt r3, r4, +0x14e <PT_LOAD#0+0x13d8>
100000968 mov64 r0, r2
100000970 mul64 r2, r3
100000978 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x998>
100000980 mov64 r4, r2
100000988 div64 r4, r3
100000990 jne r4, r0, +0x148 <PT_LOAD#0+0x13d8>
100000998 ldxdw r3, [r1 + 0x79e8]
1000009a0 ldxdw r4, [r1 + 0x79f0]
1000009a8 mov64 r0, r3
1000009b0 mul64 r3, r4
1000009b8 jeq r4, 0x0, +0x3 <PT_LOAD#0+0x9d8>
1000009c0 mov64 r5, r3
1000009c8 div64 r5, r4
1000009d0 jne r5, r0, +0x140 <PT_LOAD#0+0x13d8>
1000009d8 jle r2, r3, +0x141 <PT_LOAD#0+0x13e8>
1000009e0 ldxdw r2, [r1 + 0x79e8]
1000009e8 stxdw [r1 + 0x88], r2
1000009f0 ldxdw r2, [r1 + 0x79f0]
1000009f8 stxdw [r1 + 0x90], r2
100000a00 ldxdw r2, [r1 + 0x79f8]
100000a08 stxdw [r1 + 0x98], r2
100000a10 ldxdw r2, [r1 + 0x79f8]
100000a18 stxdw [r1 + 0x2968], r2
100000a20 mov64 r0, 0x0
100000a28 exit
100000a30 ldxdw r2, [r1 + 0x98]
100000a38 jle r2, 0x0, +0x137 <PT_LOAD#0+0x13f8>
100000a40 ldxdw r2, [r1 + 0x88]
100000a48 jle r2, 0x0, +0x135 <PT_LOAD#0+0x13f8>
100000a50 ldxdw r2, [r1 + 0x90]
100000a58 jle r2, 0x0, +0x133 <PT_LOAD#0+0x13f8>
100000a60 ldxdw r2, [r1 + 0x79e8]
100000a68 jle r2, 0x0, +0x133 <PT_LOAD#0+0x1408>
100000a70 ldxdw r2, [r1 + 0x79e8]
100000a78 ldxdw r3, [r10 - 0x70]
100000a80 jgt r2, r3, +0x130 <PT_LOAD#0+0x1408>
100000a88 ldxdw r2, [r1 + 0x79f0]
100000a90 ldxdw r3, [r10 - 0x70]
100000a98 jgt r2, r3, +0x12d <PT_LOAD#0+0x1408>
100000aa0 ldxdw r2, [r1 + 0x79e8]
100000aa8 ldxdw r3, [r1 + 0x90]
100000ab0 mov64 r0, r2
100000ab8 mul64 r2, r3
100000ac0 jeq r3, 0x0, +0x3 <PT_LOAD#0+0xae0>
100000ac8 mov64 r4, r2
100000ad0 div64 r4, r3
100000ad8 jne r4, r0, +0x11f <PT_LOAD#0+0x13d8>
100000ae0 ldxdw r5, [r1 + 0x88]
100000ae8 add64 r2, r5
100000af0 jlt r2, r5, +0x11c <PT_LOAD#0+0x13d8>
100000af8 mov64 r3, 0x1
100000b00 jlt r2, r3, +0x11a <PT_LOAD#0+0x13d8>
100000b08 sub64 r2, r3
100000b10 ldxdw r5, [r10 - 0x10]
100000b18 jeq r5, 0x0, +0x117 <PT_LOAD#0+0x13d8>
100000b20 div64 r2, r5
100000b28 stxdw [r10 - 0x18], r2
100000b30 ldxdw r6, [r1 + 0x79e8]
100000b38 ldxdw r7, [r1 + 0x98]
100000b40 ldxdw r8, [r1 + 0x88]
100000b48 call 0x13d
100000b50 jne r5, 0x0, +0x110 <PT_LOAD#0+0x13d8>
100000b58 mov64 r2, r0
100000b60 stxdw [r10 - 0x38], r2
100000b68 ldxdw r2, [r10 - 0x18]
100000b70 ldxdw r3, [r10 - 0x70]
100000b78 jgt r2, r3, +0x113 <PT_LOAD#0+0x1418>
100000b80 ldxdw r2, [r1 + 0x88]
100000b88 ldxdw r3, [r1 + 0x79e8]
100000b90 add64 r2, r3
100000b98 jlt r2, r3, +0x107 <PT_LOAD#0+0x13d8>
100000ba0 ldxdw r3, [r10 - 0x70]
100000ba8 jgt r2, r3, +0x10f <PT_LOAD#0+0x1428>
100000bb0 ldxdw r2, [r1 + 0x90]
100000bb8 ldxdw r3, [r10 - 0x18]
100000bc0 add64 r2, r3
100000bc8 jlt r2, r3, +0x101 <PT_LOAD#0+0x13d8>
100000bd0 ldxdw r3, [r10 - 0x70]
100000bd8 jgt r2, r3, +0x10b <PT_LOAD#0+0x1438>
100000be0 ldxdw r2, [r1 + 0x98]
100000be8 ldxdw r3, [r10 - 0x38]
100000bf0 add64 r2, r3
100000bf8 jlt r2, r3, +0xfb <PT_LOAD#0+0x13d8>
100000c00 ldxdw r3, [r10 - 0x70]
100000c08 jgt r2, r3, +0x107 <PT_LOAD#0+0x1448>
100000c10 ldxdw r2, [r10 - 0x38]
100000c18 jle r2, 0x0, +0x107 <PT_LOAD#0+0x1458>
100000c20 ldxdw r2, [r10 - 0x18]
100000c28 ldxdw r3, [r1 + 0x79f0]
100000c30 jgt r2, r3, +0x106 <PT_LOAD#0+0x1468>
100000c38 ldxdw r2, [r1 + 0x2968]
100000c40 ldxdw r3, [r1 + 0x98]
100000c48 jgt r2, r3, +0x105 <PT_LOAD#0+0x1478>
100000c50 ldxdw r2, [r1 + 0x2968]
100000c58 ldxdw r3, [r10 - 0x38]
100000c60 add64 r2, r3
100000c68 jlt r2, r3, +0xed <PT_LOAD#0+0x13d8>
100000c70 ldxdw r3, [r10 - 0x70]
100000c78 jgt r2, r3, +0x101 <PT_LOAD#0+0x1488>
100000c80 ldxdw r2, [r1 + 0x88]
100000c88 ldxdw r3, [r1 + 0x79e8]
100000c90 add64 r2, r3
100000c98 jlt r2, r3, +0xe7 <PT_LOAD#0+0x13d8>
100000ca0 stxdw [r1 + 0x88], r2
100000ca8 ldxdw r2, [r1 + 0x90]
100000cb0 ldxdw r3, [r10 - 0x18]
100000cb8 add64 r2, r3
100000cc0 jlt r2, r3, +0xe2 <PT_LOAD#0+0x13d8>
100000cc8 stxdw [r1 + 0x90], r2
100000cd0 ldxdw r2, [r1 + 0x98]
100000cd8 ldxdw r3, [r10 - 0x38]
100000ce0 add64 r2, r3
100000ce8 jlt r2, r3, +0xdd <PT_LOAD#0+0x13d8>
100000cf0 stxdw [r1 + 0x98], r2
100000cf8 ldxdw r2, [r1 + 0x2968]
100000d00 ldxdw r3, [r10 - 0x38]
100000d08 add64 r2, r3
100000d10 jlt r2, r3, +0xd8 <PT_LOAD#0+0x13d8>
100000d18 stxdw [r1 + 0x2968], r2
100000d20 mov64 r0, 0x0
100000d28 exit
100000d30 ldxdw r2, [r1 + 0x98]
100000d38 jle r2, 0x0, +0xeb <PT_LOAD#0+0x1498>
100000d40 ldxdw r2, [r1 + 0x88]
100000d48 jle r2, 0x0, +0xe9 <PT_LOAD#0+0x1498>
100000d50 ldxdw r2, [r1 + 0x90]
100000d58 jle r2, 0x0, +0xe7 <PT_LOAD#0+0x1498>
100000d60 ldxdw r2, [r1 + 0x79e8]
100000d68 jle r2, 0x0, +0xe7 <PT_LOAD#0+0x14a8>
100000d70 ldxdw r2, [r1 + 0x79e8]
100000d78 ldxdw r3, [r10 - 0x70]
100000d80 jgt r2, r3, +0xe4 <PT_LOAD#0+0x14a8>
100000d88 ldxdw r2, [r1 + 0x79e8]
100000d90 ldxdw r3, [r1 + 0x2968]
100000d98 jgt r2, r3, +0xe3 <PT_LOAD#0+0x14b8>
100000da0 ldxdw r6, [r1 + 0x79e8]
100000da8 ldxdw r7, [r1 + 0x88]
100000db0 ldxdw r8, [r1 + 0x98]
100000db8 call 0xef
100000dc0 jne r5, 0x0, +0xc2 <PT_LOAD#0+0x13d8>
100000dc8 mov64 r2, r0
100000dd0 stxdw [r10 - 0x20], r2
100000dd8 ldxdw r6, [r1 + 0x79e8]
100000de0 ldxdw r7, [r1 + 0x90]
100000de8 ldxdw r8, [r1 + 0x98]
100000df0 call 0xe8
100000df8 jne r5, 0x0, +0xbb <PT_LOAD#0+0x13d8>
100000e00 mov64 r2, r0
100000e08 stxdw [r10 - 0x40], r2
100000e10 ldxdw r2, [r10 - 0x20]
100000e18 jgt r2, 0x0, +0x2 <PT_LOAD#0+0xe30>
100000e20 ldxdw r2, [r10 - 0x40]
100000e28 jle r2, 0x0, +0xd3 <PT_LOAD#0+0x14c8>
100000e30 ldxdw r2, [r1 + 0x88]
100000e38 ldxdw r3, [r10 - 0x20]
100000e40 jlt r2, r3, +0xb2 <PT_LOAD#0+0x13d8>
100000e48 sub64 r2, r3
100000e50 stxdw [r1 + 0x88], r2
100000e58 ldxdw r2, [r1 + 0x90]
100000e60 ldxdw r3, [r10 - 0x40]
100000e68 jlt r2, r3, +0xad <PT_LOAD#0+0x13d8>
100000e70 sub64 r2, r3
100000e78 stxdw [r1 + 0x90], r2
100000e80 ldxdw r2, [r1 + 0x98]
100000e88 ldxdw r3, [r1 + 0x79e8]
100000e90 jlt r2, r3, +0xa8 <PT_LOAD#0+0x13d8>
100000e98 sub64 r2, r3
100000ea0 stxdw [r1 + 0x98], r2
100000ea8 ldxdw r2, [r1 + 0x2968]
100000eb0 ldxdw r3, [r1 + 0x79e8]
100000eb8 jlt r2, r3, +0xa3 <PT_LOAD#0+0x13d8>
100000ec0 sub64 r2, r3
100000ec8 stxdw [r1 + 0x2968], r2
100000ed0 mov64 r0, 0x0
100000ed8 exit
100000ee0 ldxdw r2, [r1 + 0x0]
100000ee8 jne r2, 0x1, +0x87 <PT_LOAD#0+0x1328>
100000ef0 ldxb r2, [r1 + 0x8]
100000ef8 jne r2, 0xff, +0x85 <PT_LOAD#0+0x1328>
100000f00 ldxdw r2, [r1 + 0x58]
100000f08 jne r2, 0x60, +0x83 <PT_LOAD#0+0x1328>
100000f10 ldxdw r2, [r1 + 0x28c8]
100000f18 jne r2, 0x18, +0x81 <PT_LOAD#0+0x1328>
100000f20 ldxdw r2, [r1 + 0x28d0]
100000f28 lddw r3, 0x607eecad9d530539
100000f38 jne r2, r3, +0x14b <PT_LOAD#0+0x1998>
100000f40 ldxb r2, [r1 + 0xa]
100000f48 jne r2, 0x1, +0x7d <PT_LOAD#0+0x1338>
100000f50 ldxdw r2, [r1 + 0x30]
100000f58 ldxdw r3, [r1 + 0x28e8]
100000f60 jne r2, r3, +0x7a <PT_LOAD#0+0x1338>
100000f68 ldxdw r2, [r1 + 0x38]
100000f70 ldxdw r3, [r1 + 0x28f0]
100000f78 jne r2, r3, +0x77 <PT_LOAD#0+0x1338>
100000f80 ldxdw r2, [r1 + 0x40]
100000f88 ldxdw r3, [r1 + 0x28f8]
100000f90 jne r2, r3, +0x74 <PT_LOAD#0+0x1338>
100000f98 ldxdw r2, [r1 + 0x48]
100000fa0 ldxdw r3, [r1 + 0x2900]
100000fa8 jne r2, r3, +0x71 <PT_LOAD#0+0x1338>
100000fb0 ldxdw r2, [r1 + 0x60]
100000fb8 lddw r3, -0x43924eeefb92650f
100000fc8 jne r2, r3, +0x6d <PT_LOAD#0+0x1338>
100000fd0 ldxdw r2, [r1 + 0x98]
100000fd8 jle r2, 0x0, +0x9f <PT_LOAD#0+0x14d8>
100000fe0 ldxdw r2, [r1 + 0x88]
100000fe8 jle r2, 0x0, +0x9d <PT_LOAD#0+0x14d8>
100000ff0 ldxdw r2, [r1 + 0x90]
100000ff8 jle r2, 0x0, +0x9b <PT_LOAD#0+0x14d8>
100001000 ldxdw r2, [r1 + 0xb0]
100001008 jgt r2, 0x3e8, +0x9b <PT_LOAD#0+0x14e8>
100001010 ldxdw r2, [r1 + 0xb8]
100001018 ldxdw r3, [r1 + 0xb0]
100001020 jgt r2, r3, +0x98 <PT_LOAD#0+0x14e8>
100001028 ldxdw r2, [r1 + 0x28d8]
100001030 jle r2, 0x0, +0x98 <PT_LOAD#0+0x14f8>
100001038 ldxdw r2, [r1 + 0x28d8]
100001040 ldxdw r3, [r10 - 0x70]
100001048 jgt r2, r3, +0x95 <PT_LOAD#0+0x14f8>
100001050 ldxdw r2, [r1 + 0x28e0]
100001058 ldxdw r3, [r10 - 0x70]
100001060 jgt r2, r3, +0x92 <PT_LOAD#0+0x14f8>
100001068 ldxdw r2, [r1 + 0xb0]
100001070 jne r2, 0x0, +0x2 <PT_LOAD#0+0x1088>
100001078 mov64 r2, 0x0
100001080 ja +0x10 <PT_LOAD#0+0x1108>
100001088 ldxdw r2, [r1 + 0x28d8]
100001090 ldxdw r3, [r1 + 0xb0]
100001098 mov64 r0, r2
1000010a0 mul64 r2, r3
1000010a8 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x10c8>
1000010b0 mov64 r4, r2
1000010b8 div64 r4, r3
1000010c0 jne r4, r0, +0x62 <PT_LOAD#0+0x13d8>
1000010c8 mov64 r5, 0x2710
1000010d0 add64 r2, r5
1000010d8 jlt r2, r5, +0x5f <PT_LOAD#0+0x13d8>
1000010e0 mov64 r3, 0x1
1000010e8 jlt r2, r3, +0x5d <PT_LOAD#0+0x13d8>
1000010f0 sub64 r2, r3
1000010f8 jeq r5, 0x0, +0x5b <PT_LOAD#0+0x13d8>
100001100 div64 r2, r5
100001108 stxdw [r10 - 0x18], r2
100001110 ldxdw r2, [r1 + 0xb0]
100001118 jne r2, 0x0, +0x2 <PT_LOAD#0+0x1130>
100001120 mov64 r2, 0x0
100001128 ja +0x6 <PT_LOAD#0+0x1160>
100001130 ldxdw r6, [r10 - 0x18]
100001138 ldxdw r7, [r1 + 0xb8]
100001140 ldxdw r8, [r1 + 0xb0]
100001148 call 0x7d
100001150 jne r5, 0x0, +0x50 <PT_LOAD#0+0x13d8>
100001158 mov64 r2, r0
100001160 stxdw [r10 - 0x38], r2
100001168 ldxdw r2, [r1 + 0x28d8]
100001170 ldxdw r3, [r10 - 0x18]
100001178 jlt r2, r3, +0x4b <PT_LOAD#0+0x13d8>
100001180 sub64 r2, r3
100001188 stxdw [r10 - 0x40], r2
100001190 ldxdw r6, [r1 + 0x90]
100001198 ldxdw r7, [r10 - 0x40]
1000011a0 ldxdw r2, [r1 + 0x88]
1000011a8 ldxdw r3, [r10 - 0x40]
1000011b0 add64 r2, r3
1000011b8 jlt r2, r3, +0x43 <PT_LOAD#0+0x13d8>
1000011c0 mov64 r8, r2
1000011c8 call 0x6d
1000011d0 jne r5, 0x0, +0x40 <PT_LOAD#0+0x13d8>
1000011d8 mov64 r2, r0
1000011e0 stxdw [r10 - 0x60], r2
1000011e8 ldxdw r2, [r1 + 0x88]
1000011f0 ldxdw r3, [r1 + 0x28d8]
1000011f8 add64 r2, r3
100001200 jlt r2, r3, +0x3a <PT_LOAD#0+0x13d8>
100001208 ldxdw r3, [r10 - 0x38]
100001210 jlt r2, r3, +0x38 <PT_LOAD#0+0x13d8>
100001218 sub64 r2, r3
100001220 ldxdw r3, [r10 - 0x70]
100001228 jgt r2, r3, +0x5b <PT_LOAD#0+0x1508>
100001230 ldxdw r2, [r1 + 0xa0]
100001238 ldxdw r3, [r10 - 0x38]
100001240 add64 r2, r3
100001248 jlt r2, r3, +0x31 <PT_LOAD#0+0x13d8>
100001250 ldxdw r3, [r10 - 0x70]
100001258 jgt r2, r3, +0x57 <PT_LOAD#0+0x1518>
100001260 ldxdw r2, [r10 - 0x60]
100001268 jle r2, 0x0, +0x57 <PT_LOAD#0+0x1528>
100001270 ldxdw r2, [r10 - 0x60]
100001278 ldxdw r3, [r1 + 0x28e0]
100001280 jlt r2, r3, +0x54 <PT_LOAD#0+0x1528>
100001288 ldxdw r2, [r1 + 0x88]
100001290 ldxdw r3, [r1 + 0x28d8]
100001298 add64 r2, r3
1000012a0 jlt r2, r3, +0x26 <PT_LOAD#0+0x13d8>
1000012a8 ldxdw r3, [r10 - 0x38]
1000012b0 jlt r2, r3, +0x24 <PT_LOAD#0+0x13d8>
1000012b8 sub64 r2, r3
1000012c0 stxdw [r1 + 0x88], r2
1000012c8 ldxdw r2, [r1 + 0x90]
1000012d0 ldxdw r3, [r10 - 0x60]
1000012d8 jlt r2, r3, +0x1f <PT_LOAD#0+0x13d8>
1000012e0 sub64 r2, r3
1000012e8 stxdw [r1 + 0x90], r2
1000012f0 ldxdw r2, [r1 + 0xa0]
1000012f8 ldxdw r3, [r10 - 0x38]
100001300 add64 r2, r3
100001308 jlt r2, r3, +0x19 <PT_LOAD#0+0x13d8>
100001310 stxdw [r1 + 0xa0], r2
100001318 mov64 r0, 0x0
100001320 ja +0xdb <PT_LOAD#0+0x1a00>
100001328 mov64 r0, 0x3
100001330 ja +0xd9 <PT_LOAD#0+0x1a00>
100001338 mov64 r0, 0x1
100001340 ja +0xd7 <PT_LOAD#0+0x1a00>
100001348 mov64 r0, 0x1770
100001350 ja +0xd5 <PT_LOAD#0+0x1a00>
100001358 mov64 r0, 0x1771
100001360 ja +0xd3 <PT_LOAD#0+0x1a00>
100001368 mov64 r0, 0x1772
100001370 ja +0xd1 <PT_LOAD#0+0x1a00>
100001378 mov64 r0, 0x1773
100001380 ja +0xcf <PT_LOAD#0+0x1a00>
100001388 mov64 r0, 0x1774
100001390 ja +0xcd <PT_LOAD#0+0x1a00>
100001398 mov64 r0, 0x1775
1000013a0 ja +0xcb <PT_LOAD#0+0x1a00>
1000013a8 mov64 r0, 0x1776
1000013b0 ja +0xc9 <PT_LOAD#0+0x1a00>
1000013b8 mov64 r0, 0x1777
1000013c0 ja +0xc7 <PT_LOAD#0+0x1a00>
1000013c8 mov64 r0, 0x1778
1000013d0 ja +0xc5 <PT_LOAD#0+0x1a00>
1000013d8 mov64 r0, 0x2
1000013e0 ja +0xc3 <PT_LOAD#0+0x1a00>
1000013e8 mov64 r0, 0x1779
1000013f0 ja +0xc1 <PT_LOAD#0+0x1a00>
1000013f8 mov64 r0, 0x177b
100001400 ja +0xbf <PT_LOAD#0+0x1a00>
100001408 mov64 r0, 0x177c
100001410 ja +0xbd <PT_LOAD#0+0x1a00>
100001418 mov64 r0, 0x177d
100001420 ja +0xbb <PT_LOAD#0+0x1a00>
100001428 mov64 r0, 0x177e
100001430 ja +0xb9 <PT_LOAD#0+0x1a00>
100001438 mov64 r0, 0x177f
100001440 ja +0xb7 <PT_LOAD#0+0x1a00>
100001448 mov64 r0, 0x1780
100001450 ja +0xb5 <PT_LOAD#0+0x1a00>
100001458 mov64 r0, 0x1781
100001460 ja +0xb3 <PT_LOAD#0+0x1a00>
100001468 mov64 r0, 0x1782
100001470 ja +0xb1 <PT_LOAD#0+0x1a00>
100001478 mov64 r0, 0x1783
100001480 ja +0xaf <PT_LOAD#0+0x1a00>
100001488 mov64 r0, 0x1784
100001490 ja +0xad <PT_LOAD#0+0x1a00>
100001498 mov64 r0, 0x1786
1000014a0 ja +0xab <PT_LOAD#0+0x1a00>
1000014a8 mov64 r0, 0x1787
1000014b0 ja +0xa9 <PT_LOAD#0+0x1a00>
1000014b8 mov64 r0, 0x1788
1000014c0 ja +0xa7 <PT_LOAD#0+0x1a00>
1000014c8 mov64 r0, 0x1789
1000014d0 ja +0xa5 <PT_LOAD#0+0x1a00>
1000014d8 mov64 r0, 0x178a
1000014e0 ja +0xa3 <PT_LOAD#0+0x1a00>
1000014e8 mov64 r0, 0x178b
1000014f0 ja +0xa1 <PT_LOAD#0+0x1a00>
1000014f8 mov64 r0, 0x178c
100001500 ja +0x9f <PT_LOAD#0+0x1a00>
100001508 mov64 r0, 0x178d
100001510 ja +0x9d <PT_LOAD#0+0x1a00>
100001518 mov64 r0, 0x178e
100001520 ja +0x9b <PT_LOAD#0+0x1a00>
100001528 mov64 r0, 0x178f
100001530 ja +0x99 <PT_LOAD#0+0x1a00>
100001538 jeq r8, 0x0, +0x89 <PT_LOAD#0+0x1988>
100001540 mov64 r4, -0x1
100001548 rsh64 r4, 0x20
100001550 mov64 r2, r6
100001558 and64 r2, r4
100001560 mov64 r3, r6
100001568 rsh64 r3, 0x20
100001570 mov64 r0, r7
100001578 and64 r0, r4
100001580 mov64 r9, r7
100001588 rsh64 r9, 0x20
100001590 mov64 r5, r6
100001598 mul64 r5, r7
1000015a0 mov64 r6, r2
1000015a8 mul64 r6, r0
1000015b0 rsh64 r6, 0x20
1000015b8 mul64 r0, r3
1000015c0 add64 r0, r6
1000015c8 mov64 r6, r0
1000015d0 and64 r6, r4
1000015d8 rsh64 r0, 0x20
1000015e0 mul64 r2, r9
1000015e8 add64 r2, r6
1000015f0 rsh64 r2, 0x20
1000015f8 mul64 r9, r3
100001600 add64 r9, r0
100001608 add64 r9, r2
100001610 mov64 r2, r8
100001618 jne r9, 0x0, +0x3 <PT_LOAD#0+0x1638>
100001620 div64 r5, r2
100001628 mov64 r0, r5
100001630 ja +0x68 <PT_LOAD#0+0x1978>
100001638 jge r9, r2, +0x69 <PT_LOAD#0+0x1988>
100001640 jgt r2, r4, +0xf <PT_LOAD#0+0x16c0>
100001648 lsh64 r9, 0x20
100001650 mov64 r0, r5
100001658 rsh64 r0, 0x20
100001660 or64 r9, r0
100001668 mov64 r6, r9
100001670 div64 r6, r2
100001678 mod64 r9, r2
100001680 lsh64 r9, 0x20
100001688 and64 r5, r4
100001690 or64 r9, r5
100001698 div64 r9, r2
1000016a0 lsh64 r6, 0x20
1000016a8 add64 r6, r9
1000016b0 mov64 r0, r6
1000016b8 ja +0x57 <PT_LOAD#0+0x1978>
1000016c0 jslt r2, 0x0, +0x21 <PT_LOAD#0+0x17d0>
1000016c8 mov64 r8, 0x0
1000016d0 mov64 r0, r2
1000016d8 rsh64 r0, 0x30
1000016e0 jne r0, 0x0, +0x2 <PT_LOAD#0+0x16f8>
1000016e8 lsh64 r2, 0x10
1000016f0 add64 r8, 0x10
1000016f8 mov64 r0, r2
100001700 rsh64 r0, 0x38
100001708 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1720>
100001710 lsh64 r2, 0x8
100001718 add64 r8, 0x8
100001720 mov64 r0, r2
100001728 rsh64 r0, 0x3c
100001730 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1748>
100001738 lsh64 r2, 0x4
100001740 add64 r8, 0x4
100001748 mov64 r0, r2
100001750 rsh64 r0, 0x3e
100001758 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1770>
100001760 lsh64 r2, 0x2
100001768 add64 r8, 0x2
100001770 mov64 r0, r2
100001778 rsh64 r0, 0x3f
100001780 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1798>
100001788 lsh64 r2, 0x1
100001790 add64 r8, 0x1
100001798 mov64 r0, 0x40
1000017a0 sub64 r0, r8
1000017a8 mov64 r7, r5
1000017b0 rsh64 r7, r0
1000017b8 lsh64 r9, r8
1000017c0 or64 r9, r7
1000017c8 lsh64 r5, r8
1000017d0 mov64 r3, r2
1000017d8 rsh64 r3, 0x20
1000017e0 mov64 r8, r2
1000017e8 and64 r8, r4
1000017f0 mov64 r6, r5
1000017f8 rsh64 r6, 0x20
100001800 and64 r5, r4
100001808 mov64 r7, r9
100001810 div64 r7, r3
100001818 mov64 r2, r9
100001820 mod64 r2, r3
100001828 jeq r7, 0x0, +0x26 <PT_LOAD#0+0x1960>
100001830 jgt r7, r4, +0x16 <PT_LOAD#0+0x18e8>
100001838 mov64 r9, r2
100001840 lsh64 r9, 0x20
100001848 or64 r9, r6
100001850 mov64 r0, r8
100001858 mul64 r0, r7
100001860 jgt r0, r9, +0x10 <PT_LOAD#0+0x18e8>
100001868 sub64 r9, r0
100001870 lsh64 r7, 0x20
100001878 mov64 r6, r9
100001880 div64 r6, r3
100001888 mov64 r2, r9
100001890 mod64 r2, r3
100001898 jgt r6, r4, +0x14 <PT_LOAD#0+0x1940>
1000018a0 mov64 r9, r2
1000018a8 lsh64 r9, 0x20
1000018b0 or64 r9, r5
1000018b8 mov64 r0, r8
1000018c0 mul64 r0, r6
1000018c8 jgt r0, r9, +0xe <PT_LOAD#0+0x1940>
1000018d0 add64 r7, r6
1000018d8 mov64 r0, r7
1000018e0 ja +0x12 <PT_LOAD#0+0x1978>
1000018e8 add64 r7, -0x1
1000018f0 add64 r2, r3
1000018f8 jgt r2, r4, +0x1 <PT_LOAD#0+0x1908>
100001900 ja -0x1b <PT_LOAD#0+0x1830>
100001908 mov64 r9, r2
100001910 lsh64 r9, 0x20
100001918 or64 r9, r6
100001920 mov64 r0, r8
100001928 mul64 r0, r7
100001930 sub64 r9, r0
100001938 ja -0x1a <PT_LOAD#0+0x1870>
100001940 add64 r6, -0x1
100001948 add64 r2, r3
100001950 jgt r2, r4, -0x11 <PT_LOAD#0+0x18d0>
100001958 ja -0x19 <PT_LOAD#0+0x1898>
100001960 lsh64 r9, 0x20
100001968 or64 r9, r6
100001970 ja -0x21 <PT_LOAD#0+0x1870>
100001978 mov64 r5, 0x0
100001980 exit
100001988 mov64 r5, 0x1
100001990 exit
100001998 lddw r3, -0x5ddb7f9997b53655
1000019a8 jne r2, r3, -0xd1 <PT_LOAD#0+0x1328>
1000019b0 ldxdw r2, [r1 + 0x88]
1000019b8 ldxdw r3, [r1 + 0x90]
1000019c0 stxdw [r1 + 0x88], r3
1000019c8 stxdw [r1 + 0x90], r2
1000019d0 ldxdw r2, [r1 + 0xa0]
1000019d8 ldxdw r3, [r1 + 0xa8]
1000019e0 stxdw [r1 + 0xa0], r3
1000019e8 stxdw [r1 + 0xa8], r2
1000019f0 stdw [r10 - 0x68], 0x1
1000019f8 ja -0x158 <PT_LOAD#0+0xf40>
100001a00 ldxdw r5, [r10 - 0x68]
100001a08 jeq r5, 0x0, +0x8 <PT_LOAD#0+0x1a50>
100001a10 ldxdw r2, [r1 + 0x88]
100001a18 ldxdw r3, [r1 + 0x90]
100001a20 stxdw [r1 + 0x88], r3
100001a28 stxdw [r1 + 0x90], r2
100001a30 ldxdw r2, [r1 + 0xa0]
100001a38 ldxdw r3, [r1 + 0xa8]
100001a40 stxdw [r1 + 0xa0], r3
100001a48 stxdw [r1 + 0xa8], r2
100001a50 exit
