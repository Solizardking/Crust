
lp.so:	file format elf64-bpf

Disassembly of section PT_LOAD#0:

0000000100000000 <PT_LOAD#0>:
100000000 ldxdw r2, [r1 + 0x0]
100000008 jne r2, 0x2, +0x46 <PT_LOAD#0+0x240>
100000010 ldxb r2, [r1 + 0x8]
100000018 jne r2, 0xff, +0x44 <PT_LOAD#0+0x240>
100000020 ldxdw r2, [r1 + 0x58]
100000028 jne r2, 0x60, +0x42 <PT_LOAD#0+0x240>
100000030 ldxb r2, [r1 + 0x28c8]
100000038 jne r2, 0xff, +0x40 <PT_LOAD#0+0x240>
100000040 ldxdw r2, [r1 + 0x2918]
100000048 jne r2, 0x0, +0x3e <PT_LOAD#0+0x240>
100000050 ldxdw r2, [r1 + 0x5128]
100000058 jne r2, 0x18, +0x3c <PT_LOAD#0+0x240>
100000060 ldxdw r2, [r1 + 0x5130]
100000068 lddw r3, -0x43bf9730712e6d17
100000078 jne r2, r3, +0x38 <PT_LOAD#0+0x240>
100000080 ldxb r2, [r1 + 0x9]
100000088 jne r2, 0x1, +0x338 <PT_LOAD#0+0x1a50>
100000090 ldxb r2, [r1 + 0xa]
100000098 jne r2, 0x1, +0x336 <PT_LOAD#0+0x1a50>
1000000a0 ldxdw r2, [r1 + 0x30]
1000000a8 ldxdw r3, [r1 + 0x5148]
1000000b0 jne r2, r3, +0x333 <PT_LOAD#0+0x1a50>
1000000b8 ldxdw r2, [r1 + 0x38]
1000000c0 ldxdw r3, [r1 + 0x5150]
1000000c8 jne r2, r3, +0x330 <PT_LOAD#0+0x1a50>
1000000d0 ldxdw r2, [r1 + 0x40]
1000000d8 ldxdw r3, [r1 + 0x5158]
1000000e0 jne r2, r3, +0x32d <PT_LOAD#0+0x1a50>
1000000e8 ldxdw r2, [r1 + 0x48]
1000000f0 ldxdw r3, [r1 + 0x5160]
1000000f8 jne r2, r3, +0x32a <PT_LOAD#0+0x1a50>
100000100 ldxdw r2, [r1 + 0x60]
100000108 jne r2, 0x0, +0x328 <PT_LOAD#0+0x1a50>
100000110 ldxb r2, [r1 + 0x28c9]
100000118 jne r2, 0x1, +0x326 <PT_LOAD#0+0x1a50>
100000120 lddw r2, -0x43924eeefb92650f
100000130 stxdw [r1 + 0x60], r2
100000138 stdw [r1 + 0x68], 0x0
100000140 stdw [r1 + 0x70], 0x0
100000148 stdw [r1 + 0x78], 0x0
100000150 stdw [r1 + 0x80], 0x0
100000158 stdw [r1 + 0x88], 0x0
100000160 stdw [r1 + 0x90], 0x0
100000168 stdw [r1 + 0x98], 0x0
100000170 stdw [r1 + 0xa0], 0x0
100000178 stdw [r1 + 0xa8], 0x0
100000180 stdw [r1 + 0xb0], 0x0
100000188 stdw [r1 + 0xb8], 0x0
100000190 ldxdw r2, [r1 + 0x5138]
100000198 jgt r2, 0x3e8, +0x318 <PT_LOAD#0+0x1a60>
1000001a0 ldxdw r3, [r1 + 0x5140]
1000001a8 jgt r3, r2, +0x318 <PT_LOAD#0+0x1a70>
1000001b0 ldxdw r4, [r1 + 0x28d0]
1000001b8 ldxdw r5, [r1 + 0x28d8]
1000001c0 ldxdw r6, [r1 + 0x28e0]
1000001c8 ldxdw r7, [r1 + 0x28e8]
1000001d0 stxdw [r1 + 0x68], r4
1000001d8 stxdw [r1 + 0x70], r5
1000001e0 stxdw [r1 + 0x78], r6
1000001e8 stxdw [r1 + 0x80], r7
1000001f0 stxdw [r1 + 0xb0], r2
1000001f8 stxdw [r1 + 0xb8], r3
100000200 mov64 r3, 0x0
100000208 stxdw [r1 + 0x88], r3
100000210 stxdw [r1 + 0x90], r3
100000218 stxdw [r1 + 0x98], r3
100000220 stxdw [r1 + 0xa0], r3
100000228 stxdw [r1 + 0xa8], r3
100000230 mov64 r0, 0x0
100000238 exit
100000240 ldxdw r2, [r1 + 0x0]
100000248 jne r2, 0x3, +0x56 <PT_LOAD#0+0x500>
100000250 ldxb r2, [r1 + 0x8]
100000258 jne r2, 0xff, +0x54 <PT_LOAD#0+0x500>
100000260 ldxdw r2, [r1 + 0x58]
100000268 jne r2, 0x50, +0x52 <PT_LOAD#0+0x500>
100000270 ldxb r2, [r1 + 0x28b8]
100000278 jne r2, 0xff, +0x50 <PT_LOAD#0+0x500>
100000280 ldxdw r2, [r1 + 0x2908]
100000288 jne r2, 0x60, +0x4e <PT_LOAD#0+0x500>
100000290 ldxb r2, [r1 + 0x5178]
100000298 jne r2, 0xff, +0x4c <PT_LOAD#0+0x500>
1000002a0 ldxdw r2, [r1 + 0x51c8]
1000002a8 jne r2, 0x0, +0x4a <PT_LOAD#0+0x500>
1000002b0 ldxdw r2, [r1 + 0x79d8]
1000002b8 jne r2, 0x8, +0x48 <PT_LOAD#0+0x500>
1000002c0 ldxdw r2, [r1 + 0x79e0]
1000002c8 lddw r3, 0x31f0980f4d2f8087
1000002d8 jne r2, r3, +0x44 <PT_LOAD#0+0x500>
1000002e0 ldxb r2, [r1 + 0x9]
1000002e8 jne r2, 0x1, +0x2ec <PT_LOAD#0+0x1a50>
1000002f0 ldxb r2, [r1 + 0xa]
1000002f8 jne r2, 0x1, +0x2ea <PT_LOAD#0+0x1a50>
100000300 ldxdw r2, [r1 + 0x30]
100000308 ldxdw r3, [r1 + 0x79e8]
100000310 jne r2, r3, +0x2e7 <PT_LOAD#0+0x1a50>
100000318 ldxdw r2, [r1 + 0x38]
100000320 ldxdw r3, [r1 + 0x79f0]
100000328 jne r2, r3, +0x2e4 <PT_LOAD#0+0x1a50>
100000330 ldxdw r2, [r1 + 0x40]
100000338 ldxdw r3, [r1 + 0x79f8]
100000340 jne r2, r3, +0x2e1 <PT_LOAD#0+0x1a50>
100000348 ldxdw r2, [r1 + 0x48]
100000350 ldxdw r3, [r1 + 0x7a00]
100000358 jne r2, r3, +0x2de <PT_LOAD#0+0x1a50>
100000360 ldxdw r2, [r1 + 0x60]
100000368 jne r2, 0x0, +0x2dc <PT_LOAD#0+0x1a50>
100000370 ldxdw r2, [r1 + 0x28e0]
100000378 ldxdw r3, [r1 + 0x79e8]
100000380 jne r2, r3, +0x2d9 <PT_LOAD#0+0x1a50>
100000388 ldxdw r2, [r1 + 0x28e8]
100000390 ldxdw r3, [r1 + 0x79f0]
100000398 jne r2, r3, +0x2d6 <PT_LOAD#0+0x1a50>
1000003a0 ldxdw r2, [r1 + 0x28f0]
1000003a8 ldxdw r3, [r1 + 0x79f8]
1000003b0 jne r2, r3, +0x2d3 <PT_LOAD#0+0x1a50>
1000003b8 ldxdw r2, [r1 + 0x28f8]
1000003c0 ldxdw r3, [r1 + 0x7a00]
1000003c8 jne r2, r3, +0x2d0 <PT_LOAD#0+0x1a50>
1000003d0 ldxdw r2, [r1 + 0x2910]
1000003d8 lddw r3, -0x43924eeefb92650f
1000003e8 jne r2, r3, +0x2cc <PT_LOAD#0+0x1a50>
1000003f0 ldxb r2, [r1 + 0x5179]
1000003f8 jne r2, 0x1, +0x2ca <PT_LOAD#0+0x1a50>
100000400 lddw r2, -0x2f08bf851b704356
100000410 stxdw [r1 + 0x60], r2
100000418 stdw [r1 + 0x68], 0x0
100000420 stdw [r1 + 0x70], 0x0
100000428 stdw [r1 + 0x78], 0x0
100000430 stdw [r1 + 0x80], 0x0
100000438 stdw [r1 + 0x88], 0x0
100000440 stdw [r1 + 0x90], 0x0
100000448 stdw [r1 + 0x98], 0x0
100000450 stdw [r1 + 0xa0], 0x0
100000458 stdw [r1 + 0xa8], 0x0
100000460 ldxdw r2, [r1 + 0x28c0]
100000468 ldxdw r3, [r1 + 0x28c8]
100000470 ldxdw r4, [r1 + 0x28d0]
100000478 ldxdw r5, [r1 + 0x28d8]
100000480 stxdw [r1 + 0x68], r2
100000488 stxdw [r1 + 0x70], r3
100000490 stxdw [r1 + 0x78], r4
100000498 stxdw [r1 + 0x80], r5
1000004a0 ldxdw r2, [r1 + 0x5180]
1000004a8 ldxdw r3, [r1 + 0x5188]
1000004b0 ldxdw r4, [r1 + 0x5190]
1000004b8 ldxdw r5, [r1 + 0x5198]
1000004c0 stxdw [r1 + 0x88], r2
1000004c8 stxdw [r1 + 0x90], r3
1000004d0 stxdw [r1 + 0x98], r4
1000004d8 stxdw [r1 + 0xa0], r5
1000004e0 mov64 r2, 0x0
1000004e8 stxdw [r1 + 0xa8], r2
1000004f0 mov64 r0, 0x0
1000004f8 exit
100000500 ldxdw r2, [r1 + 0x0]
100000508 jne r2, 0x3, +0x16c <PT_LOAD#0+0x1070>
100000510 ldxb r2, [r1 + 0x8]
100000518 jne r2, 0xff, +0x16a <PT_LOAD#0+0x1070>
100000520 ldxdw r2, [r1 + 0x58]
100000528 jne r2, 0x60, +0x168 <PT_LOAD#0+0x1070>
100000530 ldxb r2, [r1 + 0x28c8]
100000538 jne r2, 0xff, +0x166 <PT_LOAD#0+0x1070>
100000540 ldxdw r2, [r1 + 0x2918]
100000548 jne r2, 0x50, +0x164 <PT_LOAD#0+0x1070>
100000550 ldxb r2, [r1 + 0x5178]
100000558 jne r2, 0xff, +0x162 <PT_LOAD#0+0x1070>
100000560 ldxdw r2, [r1 + 0x51c8]
100000568 jne r2, 0x0, +0x160 <PT_LOAD#0+0x1070>
100000570 ldxdw r2, [r1 + 0x79d8]
100000578 jeq r2, 0x20, +0x3 <PT_LOAD#0+0x598>
100000580 jeq r2, 0x18, +0x2 <PT_LOAD#0+0x598>
100000588 jeq r2, 0x10, +0x1 <PT_LOAD#0+0x598>
100000590 ja +0x15b <PT_LOAD#0+0x1070>
100000598 ldxdw r2, [r1 + 0x79e0]
1000005a0 stxdw [r10 - 0x40], r2
1000005a8 ldxb r2, [r1 + 0xa]
1000005b0 jne r2, 0x1, +0x293 <PT_LOAD#0+0x1a50>
1000005b8 ldxdw r2, [r1 + 0x30]
1000005c0 ldxdw r9, [r1 + 0x79d8]
1000005c8 mov64 r4, r1
1000005d0 add64 r4, r9
1000005d8 ldxdw r3, [r4 + 0x79e0]
1000005e0 jne r2, r3, +0x28d <PT_LOAD#0+0x1a50>
1000005e8 ldxdw r2, [r1 + 0x38]
1000005f0 ldxdw r3, [r4 + 0x79e8]
1000005f8 jne r2, r3, +0x28a <PT_LOAD#0+0x1a50>
100000600 ldxdw r2, [r1 + 0x40]
100000608 ldxdw r3, [r4 + 0x79f0]
100000610 jne r2, r3, +0x287 <PT_LOAD#0+0x1a50>
100000618 ldxdw r2, [r1 + 0x48]
100000620 ldxdw r3, [r4 + 0x79f8]
100000628 jne r2, r3, +0x284 <PT_LOAD#0+0x1a50>
100000630 ldxdw r2, [r1 + 0x60]
100000638 lddw r3, -0x43924eeefb92650f
100000648 jne r2, r3, +0x280 <PT_LOAD#0+0x1a50>
100000650 ldxb r2, [r1 + 0x28ca]
100000658 jne r2, 0x1, +0x27e <PT_LOAD#0+0x1a50>
100000660 ldxdw r2, [r1 + 0x28f0]
100000668 ldxdw r3, [r4 + 0x79e0]
100000670 jne r2, r3, +0x27b <PT_LOAD#0+0x1a50>
100000678 ldxdw r2, [r1 + 0x28f8]
100000680 ldxdw r3, [r4 + 0x79e8]
100000688 jne r2, r3, +0x278 <PT_LOAD#0+0x1a50>
100000690 ldxdw r2, [r1 + 0x2900]
100000698 ldxdw r3, [r4 + 0x79f0]
1000006a0 jne r2, r3, +0x275 <PT_LOAD#0+0x1a50>
1000006a8 ldxdw r2, [r1 + 0x2908]
1000006b0 ldxdw r3, [r4 + 0x79f8]
1000006b8 jne r2, r3, +0x272 <PT_LOAD#0+0x1a50>
1000006c0 ldxdw r2, [r1 + 0x2920]
1000006c8 lddw r3, -0x2f08bf851b704356
1000006d8 jne r2, r3, +0x26e <PT_LOAD#0+0x1a50>
1000006e0 ldxb r2, [r1 + 0x5179]
1000006e8 jne r2, 0x1, +0x26c <PT_LOAD#0+0x1a50>
1000006f0 ldxdw r2, [r1 + 0x2928]
1000006f8 ldxdw r3, [r1 + 0x10]
100000700 jne r2, r3, +0x26f <PT_LOAD#0+0x1a80>
100000708 ldxdw r2, [r1 + 0x2930]
100000710 ldxdw r3, [r1 + 0x18]
100000718 jne r2, r3, +0x26c <PT_LOAD#0+0x1a80>
100000720 ldxdw r2, [r1 + 0x2938]
100000728 ldxdw r3, [r1 + 0x20]
100000730 jne r2, r3, +0x269 <PT_LOAD#0+0x1a80>
100000738 ldxdw r2, [r1 + 0x2940]
100000740 ldxdw r3, [r1 + 0x28]
100000748 jne r2, r3, +0x266 <PT_LOAD#0+0x1a80>
100000750 ldxdw r2, [r1 + 0x2948]
100000758 ldxdw r3, [r1 + 0x5180]
100000760 jne r2, r3, +0x263 <PT_LOAD#0+0x1a80>
100000768 ldxdw r2, [r1 + 0x2950]
100000770 ldxdw r3, [r1 + 0x5188]
100000778 jne r2, r3, +0x260 <PT_LOAD#0+0x1a80>
100000780 ldxdw r2, [r1 + 0x2958]
100000788 ldxdw r3, [r1 + 0x5190]
100000790 jne r2, r3, +0x25d <PT_LOAD#0+0x1a80>
100000798 ldxdw r2, [r1 + 0x2960]
1000007a0 ldxdw r3, [r1 + 0x5198]
1000007a8 jne r2, r3, +0x25a <PT_LOAD#0+0x1a80>
1000007b0 ldxdw r2, [r10 - 0x40]
1000007b8 lddw r3, -0x2bce856fc3f9e4c5
1000007c8 jeq r2, r3, +0x7 <PT_LOAD#0+0x808>
1000007d0 lddw r3, -0x490d1ead7639dc0e
1000007e0 jeq r2, r3, +0x7 <PT_LOAD#0+0x820>
1000007e8 lddw r3, -0x1e9e3bb96aa9f348
1000007f8 jeq r2, r3, +0x7 <PT_LOAD#0+0x838>
100000800 ja +0x10d <PT_LOAD#0+0x1070>
100000808 ldxdw r2, [r1 + 0x79d8]
100000810 jeq r2, 0x20, +0x7 <PT_LOAD#0+0x850>
100000818 ja +0x10a <PT_LOAD#0+0x1070>
100000820 ldxdw r2, [r1 + 0x79d8]
100000828 jeq r2, 0x18, +0x54 <PT_LOAD#0+0xad0>
100000830 ja +0x107 <PT_LOAD#0+0x1070>
100000838 ldxdw r2, [r1 + 0x79d8]
100000840 jeq r2, 0x10, +0xc2 <PT_LOAD#0+0xe58>
100000848 ja +0x104 <PT_LOAD#0+0x1070>
100000850 ldxdw r2, [r1 + 0x98]
100000858 jne r2, 0x0, +0x246 <PT_LOAD#0+0x1a90>
100000860 ldxdw r2, [r1 + 0x88]
100000868 jne r2, 0x0, +0x244 <PT_LOAD#0+0x1a90>
100000870 ldxdw r2, [r1 + 0x90]
100000878 jne r2, 0x0, +0x242 <PT_LOAD#0+0x1a90>
100000880 ldxdw r2, [r1 + 0x79e8]
100000888 jle r2, 0x0, +0x242 <PT_LOAD#0+0x1aa0>
100000890 ldxdw r2, [r1 + 0x79f0]
100000898 jle r2, 0x0, +0x240 <PT_LOAD#0+0x1aa0>
1000008a0 ldxdw r2, [r1 + 0x79e8]
1000008a8 lddw r3, 0xffffffff
1000008b8 jgt r2, r3, +0x23e <PT_LOAD#0+0x1ab0>
1000008c0 ldxdw r2, [r1 + 0x79f0]
1000008c8 lddw r3, 0xffffffff
1000008d8 jgt r2, r3, +0x23a <PT_LOAD#0+0x1ab0>
1000008e0 ldxdw r2, [r1 + 0x79f8]
1000008e8 jle r2, 0x0, +0x23a <PT_LOAD#0+0x1ac0>
1000008f0 ldxdw r2, [r1 + 0x79f8]
1000008f8 lddw r3, 0xffffffff
100000908 jgt r2, r3, +0x236 <PT_LOAD#0+0x1ac0>
100000910 ldxdw r2, [r1 + 0x2968]
100000918 jne r2, 0x0, +0x236 <PT_LOAD#0+0x1ad0>
100000920 ldxdw r2, [r1 + 0x79f8]
100000928 ldxdw r3, [r1 + 0x79f8]
100000930 mov64 r0, r2
100000938 mul64 r2, r3
100000940 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x960>
100000948 mov64 r4, r2
100000950 div64 r4, r3
100000958 jne r4, r0, +0x232 <PT_LOAD#0+0x1af0>
100000960 ldxdw r3, [r1 + 0x79e8]
100000968 ldxdw r4, [r1 + 0x79f0]
100000970 mov64 r0, r3
100000978 mul64 r3, r4
100000980 jeq r4, 0x0, +0x3 <PT_LOAD#0+0x9a0>
100000988 mov64 r5, r3
100000990 div64 r5, r4
100000998 jne r5, r0, +0x22a <PT_LOAD#0+0x1af0>
1000009a0 jgt r2, r3, +0x227 <PT_LOAD#0+0x1ae0>
1000009a8 ldxdw r2, [r1 + 0x79f8]
1000009b0 lddw r3, 0xffffffff
1000009c0 jge r2, r3, +0x17 <PT_LOAD#0+0xa80>
1000009c8 ldxdw r2, [r1 + 0x79f8]
1000009d0 mov64 r3, 0x1
1000009d8 add64 r2, r3
1000009e0 jlt r2, r3, +0x221 <PT_LOAD#0+0x1af0>
1000009e8 ldxdw r3, [r1 + 0x79f8]
1000009f0 mov64 r4, 0x1
1000009f8 add64 r3, r4
100000a00 jlt r3, r4, +0x21d <PT_LOAD#0+0x1af0>
100000a08 mov64 r0, r2
100000a10 mul64 r2, r3
100000a18 jeq r3, 0x0, +0x3 <PT_LOAD#0+0xa38>
100000a20 mov64 r4, r2
100000a28 div64 r4, r3
100000a30 jne r4, r0, +0x217 <PT_LOAD#0+0x1af0>
100000a38 ldxdw r3, [r1 + 0x79e8]
100000a40 ldxdw r4, [r1 + 0x79f0]
100000a48 mov64 r0, r3
100000a50 mul64 r3, r4
100000a58 jeq r4, 0x0, +0x3 <PT_LOAD#0+0xa78>
100000a60 mov64 r5, r3
100000a68 div64 r5, r4
100000a70 jne r5, r0, +0x20f <PT_LOAD#0+0x1af0>
100000a78 jle r2, r3, +0x210 <PT_LOAD#0+0x1b00>
100000a80 ldxdw r2, [r1 + 0x79e8]
100000a88 stxdw [r1 + 0x88], r2
100000a90 ldxdw r2, [r1 + 0x79f0]
100000a98 stxdw [r1 + 0x90], r2
100000aa0 ldxdw r2, [r1 + 0x79f8]
100000aa8 stxdw [r1 + 0x98], r2
100000ab0 ldxdw r2, [r1 + 0x79f8]
100000ab8 stxdw [r1 + 0x2968], r2
100000ac0 mov64 r0, 0x0
100000ac8 exit
100000ad0 ldxdw r2, [r1 + 0x98]
100000ad8 jle r2, 0x0, +0x208 <PT_LOAD#0+0x1b20>
100000ae0 ldxdw r2, [r1 + 0x88]
100000ae8 jle r2, 0x0, +0x206 <PT_LOAD#0+0x1b20>
100000af0 ldxdw r2, [r1 + 0x90]
100000af8 jle r2, 0x0, +0x204 <PT_LOAD#0+0x1b20>
100000b00 ldxdw r2, [r1 + 0x79e8]
100000b08 jle r2, 0x0, +0x204 <PT_LOAD#0+0x1b30>
100000b10 ldxdw r2, [r1 + 0x79e8]
100000b18 lddw r3, 0xffffffff
100000b28 jgt r2, r3, +0x200 <PT_LOAD#0+0x1b30>
100000b30 ldxdw r2, [r1 + 0x79f0]
100000b38 lddw r3, 0xffffffff
100000b48 jgt r2, r3, +0x1fc <PT_LOAD#0+0x1b30>
100000b50 ldxdw r2, [r1 + 0x79e8]
100000b58 ldxdw r3, [r1 + 0x90]
100000b60 mov64 r0, r2
100000b68 mul64 r2, r3
100000b70 jeq r3, 0x0, +0x3 <PT_LOAD#0+0xb90>
100000b78 mov64 r4, r2
100000b80 div64 r4, r3
100000b88 jne r4, r0, +0x1ec <PT_LOAD#0+0x1af0>
100000b90 stxdw [r10 - 0x8], r2
100000b98 ldxdw r2, [r1 + 0x88]
100000ba0 stxdw [r10 - 0x10], r2
100000ba8 ldxdw r2, [r10 - 0x8]
100000bb0 ldxdw r3, [r10 - 0x10]
100000bb8 add64 r2, r3
100000bc0 jlt r2, r3, +0x1e5 <PT_LOAD#0+0x1af0>
100000bc8 mov64 r3, 0x1
100000bd0 jlt r2, r3, +0x1e3 <PT_LOAD#0+0x1af0>
100000bd8 sub64 r2, r3
100000be0 ldxdw r3, [r10 - 0x10]
100000be8 jeq r3, 0x0, +0x1e0 <PT_LOAD#0+0x1af0>
100000bf0 div64 r2, r3
100000bf8 stxdw [r10 - 0x18], r2
100000c00 ldxdw r2, [r1 + 0x79e8]
100000c08 stxdw [r10 - 0x20], r2
100000c10 ldxdw r2, [r1 + 0x98]
100000c18 stxdw [r10 - 0x28], r2
100000c20 ldxdw r2, [r1 + 0x88]
100000c28 stxdw [r10 - 0x30], r2
100000c30 ldxdw r6, [r10 - 0x20]
100000c38 ldxdw r7, [r10 - 0x28]
100000c40 ldxdw r8, [r10 - 0x30]
100000c48 call 0x210
100000c50 jne r5, 0x0, +0x1d3 <PT_LOAD#0+0x1af0>
100000c58 mov64 r2, r0
100000c60 stxdw [r10 - 0x38], r2
100000c68 ldxdw r2, [r10 - 0x18]
100000c70 lddw r3, 0xffffffff
100000c80 jgt r2, r3, +0x1d7 <PT_LOAD#0+0x1b40>
100000c88 ldxdw r2, [r1 + 0x88]
100000c90 ldxdw r3, [r1 + 0x79e8]
100000c98 add64 r2, r3
100000ca0 jlt r2, r3, +0x1c9 <PT_LOAD#0+0x1af0>
100000ca8 lddw r3, 0xffffffff
100000cb8 jgt r2, r3, +0x1d2 <PT_LOAD#0+0x1b50>
100000cc0 ldxdw r2, [r1 + 0x90]
100000cc8 ldxdw r3, [r10 - 0x18]
100000cd0 add64 r2, r3
100000cd8 jlt r2, r3, +0x1c2 <PT_LOAD#0+0x1af0>
100000ce0 lddw r3, 0xffffffff
100000cf0 jgt r2, r3, +0x1cd <PT_LOAD#0+0x1b60>
100000cf8 ldxdw r2, [r1 + 0x98]
100000d00 ldxdw r3, [r10 - 0x38]
100000d08 add64 r2, r3
100000d10 jlt r2, r3, +0x1bb <PT_LOAD#0+0x1af0>
100000d18 lddw r3, 0xffffffff
100000d28 jgt r2, r3, +0x1c8 <PT_LOAD#0+0x1b70>
100000d30 ldxdw r2, [r10 - 0x38]
100000d38 jle r2, 0x0, +0x1c8 <PT_LOAD#0+0x1b80>
100000d40 ldxdw r2, [r10 - 0x18]
100000d48 ldxdw r3, [r1 + 0x79f0]
100000d50 jgt r2, r3, +0x1c7 <PT_LOAD#0+0x1b90>
100000d58 ldxdw r2, [r1 + 0x2968]
100000d60 ldxdw r3, [r1 + 0x98]
100000d68 jgt r2, r3, +0x1c6 <PT_LOAD#0+0x1ba0>
100000d70 ldxdw r2, [r1 + 0x2968]
100000d78 ldxdw r3, [r10 - 0x38]
100000d80 add64 r2, r3
100000d88 jlt r2, r3, +0x1ac <PT_LOAD#0+0x1af0>
100000d90 lddw r3, 0xffffffff
100000da0 jgt r2, r3, +0x1c1 <PT_LOAD#0+0x1bb0>
100000da8 ldxdw r2, [r1 + 0x88]
100000db0 ldxdw r3, [r1 + 0x79e8]
100000db8 add64 r2, r3
100000dc0 jlt r2, r3, +0x1a5 <PT_LOAD#0+0x1af0>
100000dc8 stxdw [r1 + 0x88], r2
100000dd0 ldxdw r2, [r1 + 0x90]
100000dd8 ldxdw r3, [r10 - 0x18]
100000de0 add64 r2, r3
100000de8 jlt r2, r3, +0x1a0 <PT_LOAD#0+0x1af0>
100000df0 stxdw [r1 + 0x90], r2
100000df8 ldxdw r2, [r1 + 0x98]
100000e00 ldxdw r3, [r10 - 0x38]
100000e08 add64 r2, r3
100000e10 jlt r2, r3, +0x19b <PT_LOAD#0+0x1af0>
100000e18 stxdw [r1 + 0x98], r2
100000e20 ldxdw r2, [r1 + 0x2968]
100000e28 ldxdw r3, [r10 - 0x38]
100000e30 add64 r2, r3
100000e38 jlt r2, r3, +0x196 <PT_LOAD#0+0x1af0>
100000e40 stxdw [r1 + 0x2968], r2
100000e48 mov64 r0, 0x0
100000e50 exit
100000e58 ldxdw r2, [r1 + 0x98]
100000e60 jle r2, 0x0, +0x1ad <PT_LOAD#0+0x1bd0>
100000e68 ldxdw r2, [r1 + 0x88]
100000e70 jle r2, 0x0, +0x1ab <PT_LOAD#0+0x1bd0>
100000e78 ldxdw r2, [r1 + 0x90]
100000e80 jle r2, 0x0, +0x1a9 <PT_LOAD#0+0x1bd0>
100000e88 ldxdw r2, [r1 + 0x79e8]
100000e90 jle r2, 0x0, +0x1a9 <PT_LOAD#0+0x1be0>
100000e98 ldxdw r2, [r1 + 0x79e8]
100000ea0 lddw r3, 0xffffffff
100000eb0 jgt r2, r3, +0x1a5 <PT_LOAD#0+0x1be0>
100000eb8 ldxdw r2, [r1 + 0x79e8]
100000ec0 ldxdw r3, [r1 + 0x2968]
100000ec8 jgt r2, r3, +0x1a4 <PT_LOAD#0+0x1bf0>
100000ed0 ldxdw r2, [r1 + 0x79e8]
100000ed8 stxdw [r10 - 0x8], r2
100000ee0 ldxdw r2, [r1 + 0x88]
100000ee8 stxdw [r10 - 0x10], r2
100000ef0 ldxdw r2, [r1 + 0x98]
100000ef8 stxdw [r10 - 0x18], r2
100000f00 ldxdw r6, [r10 - 0x8]
100000f08 ldxdw r7, [r10 - 0x10]
100000f10 ldxdw r8, [r10 - 0x18]
100000f18 call 0x1b6
100000f20 jne r5, 0x0, +0x179 <PT_LOAD#0+0x1af0>
100000f28 mov64 r2, r0
100000f30 stxdw [r10 - 0x20], r2
100000f38 ldxdw r2, [r1 + 0x79e8]
100000f40 stxdw [r10 - 0x28], r2
100000f48 ldxdw r2, [r1 + 0x90]
100000f50 stxdw [r10 - 0x30], r2
100000f58 ldxdw r2, [r1 + 0x98]
100000f60 stxdw [r10 - 0x38], r2
100000f68 ldxdw r6, [r10 - 0x28]
100000f70 ldxdw r7, [r10 - 0x30]
100000f78 ldxdw r8, [r10 - 0x38]
100000f80 call 0x1a9
100000f88 jne r5, 0x0, +0x16c <PT_LOAD#0+0x1af0>
100000f90 mov64 r2, r0
100000f98 stxdw [r10 - 0x40], r2
100000fa0 ldxdw r2, [r10 - 0x20]
100000fa8 jgt r2, 0x0, +0x2 <PT_LOAD#0+0xfc0>
100000fb0 ldxdw r2, [r10 - 0x40]
100000fb8 jle r2, 0x0, +0x188 <PT_LOAD#0+0x1c00>
100000fc0 ldxdw r2, [r1 + 0x88]
100000fc8 ldxdw r3, [r10 - 0x20]
100000fd0 jlt r2, r3, +0x163 <PT_LOAD#0+0x1af0>
100000fd8 sub64 r2, r3
100000fe0 stxdw [r1 + 0x88], r2
100000fe8 ldxdw r2, [r1 + 0x90]
100000ff0 ldxdw r3, [r10 - 0x40]
100000ff8 jlt r2, r3, +0x15e <PT_LOAD#0+0x1af0>
100001000 sub64 r2, r3
100001008 stxdw [r1 + 0x90], r2
100001010 ldxdw r2, [r1 + 0x98]
100001018 ldxdw r3, [r1 + 0x79e8]
100001020 jlt r2, r3, +0x159 <PT_LOAD#0+0x1af0>
100001028 sub64 r2, r3
100001030 stxdw [r1 + 0x98], r2
100001038 ldxdw r2, [r1 + 0x2968]
100001040 ldxdw r3, [r1 + 0x79e8]
100001048 jlt r2, r3, +0x154 <PT_LOAD#0+0x1af0>
100001050 sub64 r2, r3
100001058 stxdw [r1 + 0x2968], r2
100001060 mov64 r0, 0x0
100001068 exit
100001070 ldxdw r2, [r1 + 0x0]
100001078 jne r2, 0x1, +0x9b <PT_LOAD#0+0x1558>
100001080 ldxb r2, [r1 + 0x8]
100001088 jne r2, 0xff, +0x99 <PT_LOAD#0+0x1558>
100001090 ldxdw r2, [r1 + 0x58]
100001098 jne r2, 0x60, +0x97 <PT_LOAD#0+0x1558>
1000010a0 ldxdw r2, [r1 + 0x28c8]
1000010a8 jne r2, 0x18, +0x95 <PT_LOAD#0+0x1558>
1000010b0 ldxdw r2, [r1 + 0x28d0]
1000010b8 lddw r3, 0x607eecad9d530539
1000010c8 jne r2, r3, +0x91 <PT_LOAD#0+0x1558>
1000010d0 ldxb r2, [r1 + 0xa]
1000010d8 jne r2, 0x1, +0x12e <PT_LOAD#0+0x1a50>
1000010e0 ldxdw r2, [r1 + 0x30]
1000010e8 ldxdw r3, [r1 + 0x28e8]
1000010f0 jne r2, r3, +0x12b <PT_LOAD#0+0x1a50>
1000010f8 ldxdw r2, [r1 + 0x38]
100001100 ldxdw r3, [r1 + 0x28f0]
100001108 jne r2, r3, +0x128 <PT_LOAD#0+0x1a50>
100001110 ldxdw r2, [r1 + 0x40]
100001118 ldxdw r3, [r1 + 0x28f8]
100001120 jne r2, r3, +0x125 <PT_LOAD#0+0x1a50>
100001128 ldxdw r2, [r1 + 0x48]
100001130 ldxdw r3, [r1 + 0x2900]
100001138 jne r2, r3, +0x122 <PT_LOAD#0+0x1a50>
100001140 ldxdw r2, [r1 + 0x60]
100001148 lddw r3, -0x43924eeefb92650f
100001158 jne r2, r3, +0x11e <PT_LOAD#0+0x1a50>
100001160 ldxdw r2, [r1 + 0x98]
100001168 jle r2, 0x0, +0x154 <PT_LOAD#0+0x1c10>
100001170 ldxdw r2, [r1 + 0x88]
100001178 jle r2, 0x0, +0x152 <PT_LOAD#0+0x1c10>
100001180 ldxdw r2, [r1 + 0x90]
100001188 jle r2, 0x0, +0x150 <PT_LOAD#0+0x1c10>
100001190 ldxdw r2, [r1 + 0xb0]
100001198 jgt r2, 0x3e8, +0x150 <PT_LOAD#0+0x1c20>
1000011a0 ldxdw r2, [r1 + 0xb8]
1000011a8 ldxdw r3, [r1 + 0xb0]
1000011b0 jgt r2, r3, +0x14d <PT_LOAD#0+0x1c20>
1000011b8 ldxdw r2, [r1 + 0x28d8]
1000011c0 jle r2, 0x0, +0x14d <PT_LOAD#0+0x1c30>
1000011c8 ldxdw r2, [r1 + 0x28d8]
1000011d0 lddw r3, 0xffffffff
1000011e0 jgt r2, r3, +0x149 <PT_LOAD#0+0x1c30>
1000011e8 ldxdw r2, [r1 + 0x28e0]
1000011f0 lddw r3, 0xffffffff
100001200 jgt r2, r3, +0x145 <PT_LOAD#0+0x1c30>
100001208 ldxdw r2, [r1 + 0xb0]
100001210 jne r2, 0x0, +0x2 <PT_LOAD#0+0x1228>
100001218 mov64 r2, 0x0
100001220 ja +0x15 <PT_LOAD#0+0x12d0>
100001228 ldxdw r2, [r1 + 0x28d8]
100001230 ldxdw r3, [r1 + 0xb0]
100001238 mov64 r0, r2
100001240 mul64 r2, r3
100001248 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x1268>
100001250 mov64 r4, r2
100001258 div64 r4, r3
100001260 jne r4, r0, +0x111 <PT_LOAD#0+0x1af0>
100001268 stxdw [r10 - 0x8], r2
100001270 mov64 r2, 0x2710
100001278 stxdw [r10 - 0x10], r2
100001280 ldxdw r2, [r10 - 0x8]
100001288 ldxdw r3, [r10 - 0x10]
100001290 add64 r2, r3
100001298 jlt r2, r3, +0x10a <PT_LOAD#0+0x1af0>
1000012a0 mov64 r3, 0x1
1000012a8 jlt r2, r3, +0x108 <PT_LOAD#0+0x1af0>
1000012b0 sub64 r2, r3
1000012b8 ldxdw r3, [r10 - 0x10]
1000012c0 jeq r3, 0x0, +0x105 <PT_LOAD#0+0x1af0>
1000012c8 div64 r2, r3
1000012d0 stxdw [r10 - 0x18], r2
1000012d8 ldxdw r2, [r1 + 0xb0]
1000012e0 jne r2, 0x0, +0x2 <PT_LOAD#0+0x12f8>
1000012e8 mov64 r2, 0x0
1000012f0 ja +0xc <PT_LOAD#0+0x1358>
1000012f8 ldxdw r2, [r10 - 0x18]
100001300 stxdw [r10 - 0x20], r2
100001308 ldxdw r2, [r1 + 0xb8]
100001310 stxdw [r10 - 0x28], r2
100001318 ldxdw r2, [r1 + 0xb0]
100001320 stxdw [r10 - 0x30], r2
100001328 ldxdw r6, [r10 - 0x20]
100001330 ldxdw r7, [r10 - 0x28]
100001338 ldxdw r8, [r10 - 0x30]
100001340 call 0x131
100001348 jne r5, 0x0, +0xf4 <PT_LOAD#0+0x1af0>
100001350 mov64 r2, r0
100001358 stxdw [r10 - 0x38], r2
100001360 ldxdw r2, [r1 + 0x28d8]
100001368 ldxdw r3, [r10 - 0x18]
100001370 jlt r2, r3, +0xef <PT_LOAD#0+0x1af0>
100001378 sub64 r2, r3
100001380 stxdw [r10 - 0x40], r2
100001388 ldxdw r2, [r1 + 0x90]
100001390 stxdw [r10 - 0x48], r2
100001398 ldxdw r2, [r10 - 0x40]
1000013a0 stxdw [r10 - 0x50], r2
1000013a8 ldxdw r2, [r1 + 0x88]
1000013b0 ldxdw r3, [r10 - 0x40]
1000013b8 add64 r2, r3
1000013c0 jlt r2, r3, +0xe5 <PT_LOAD#0+0x1af0>
1000013c8 stxdw [r10 - 0x58], r2
1000013d0 ldxdw r6, [r10 - 0x48]
1000013d8 ldxdw r7, [r10 - 0x50]
1000013e0 ldxdw r8, [r10 - 0x58]
1000013e8 call 0x11c
1000013f0 jne r5, 0x0, +0xdf <PT_LOAD#0+0x1af0>
1000013f8 mov64 r2, r0
100001400 stxdw [r10 - 0x60], r2
100001408 ldxdw r2, [r1 + 0x88]
100001410 ldxdw r3, [r1 + 0x28d8]
100001418 add64 r2, r3
100001420 jlt r2, r3, +0xd9 <PT_LOAD#0+0x1af0>
100001428 ldxdw r3, [r10 - 0x38]
100001430 jlt r2, r3, +0xd7 <PT_LOAD#0+0x1af0>
100001438 sub64 r2, r3
100001440 lddw r3, 0xffffffff
100001450 jgt r2, r3, +0xfd <PT_LOAD#0+0x1c40>
100001458 ldxdw r2, [r1 + 0xa0]
100001460 ldxdw r3, [r10 - 0x38]
100001468 add64 r2, r3
100001470 jlt r2, r3, +0xcf <PT_LOAD#0+0x1af0>
100001478 lddw r3, 0xffffffff
100001488 jgt r2, r3, +0xf8 <PT_LOAD#0+0x1c50>
100001490 ldxdw r2, [r10 - 0x60]
100001498 jle r2, 0x0, +0xf8 <PT_LOAD#0+0x1c60>
1000014a0 ldxdw r2, [r10 - 0x60]
1000014a8 ldxdw r3, [r1 + 0x28e0]
1000014b0 jlt r2, r3, +0xf5 <PT_LOAD#0+0x1c60>
1000014b8 ldxdw r2, [r1 + 0x88]
1000014c0 ldxdw r3, [r1 + 0x28d8]
1000014c8 add64 r2, r3
1000014d0 jlt r2, r3, +0xc3 <PT_LOAD#0+0x1af0>
1000014d8 ldxdw r3, [r10 - 0x38]
1000014e0 jlt r2, r3, +0xc1 <PT_LOAD#0+0x1af0>
1000014e8 sub64 r2, r3
1000014f0 stxdw [r1 + 0x88], r2
1000014f8 ldxdw r2, [r1 + 0x90]
100001500 ldxdw r3, [r10 - 0x60]
100001508 jlt r2, r3, +0xbc <PT_LOAD#0+0x1af0>
100001510 sub64 r2, r3
100001518 stxdw [r1 + 0x90], r2
100001520 ldxdw r2, [r1 + 0xa0]
100001528 ldxdw r3, [r10 - 0x38]
100001530 add64 r2, r3
100001538 jlt r2, r3, +0xb6 <PT_LOAD#0+0x1af0>
100001540 stxdw [r1 + 0xa0], r2
100001548 mov64 r0, 0x0
100001550 exit
100001558 ldxdw r2, [r1 + 0x0]
100001560 jne r2, 0x1, +0x9b <PT_LOAD#0+0x1a40>
100001568 ldxb r2, [r1 + 0x8]
100001570 jne r2, 0xff, +0x99 <PT_LOAD#0+0x1a40>
100001578 ldxdw r2, [r1 + 0x58]
100001580 jne r2, 0x60, +0x97 <PT_LOAD#0+0x1a40>
100001588 ldxdw r2, [r1 + 0x28c8]
100001590 jne r2, 0x18, +0x95 <PT_LOAD#0+0x1a40>
100001598 ldxdw r2, [r1 + 0x28d0]
1000015a0 lddw r3, -0x5ddb7f9997b53655
1000015b0 jne r2, r3, +0x91 <PT_LOAD#0+0x1a40>
1000015b8 ldxb r2, [r1 + 0xa]
1000015c0 jne r2, 0x1, +0x91 <PT_LOAD#0+0x1a50>
1000015c8 ldxdw r2, [r1 + 0x30]
1000015d0 ldxdw r3, [r1 + 0x28e8]
1000015d8 jne r2, r3, +0x8e <PT_LOAD#0+0x1a50>
1000015e0 ldxdw r2, [r1 + 0x38]
1000015e8 ldxdw r3, [r1 + 0x28f0]
1000015f0 jne r2, r3, +0x8b <PT_LOAD#0+0x1a50>
1000015f8 ldxdw r2, [r1 + 0x40]
100001600 ldxdw r3, [r1 + 0x28f8]
100001608 jne r2, r3, +0x88 <PT_LOAD#0+0x1a50>
100001610 ldxdw r2, [r1 + 0x48]
100001618 ldxdw r3, [r1 + 0x2900]
100001620 jne r2, r3, +0x85 <PT_LOAD#0+0x1a50>
100001628 ldxdw r2, [r1 + 0x60]
100001630 lddw r3, -0x43924eeefb92650f
100001640 jne r2, r3, +0x81 <PT_LOAD#0+0x1a50>
100001648 ldxdw r2, [r1 + 0x98]
100001650 jle r2, 0x0, +0xc3 <PT_LOAD#0+0x1c70>
100001658 ldxdw r2, [r1 + 0x88]
100001660 jle r2, 0x0, +0xc1 <PT_LOAD#0+0x1c70>
100001668 ldxdw r2, [r1 + 0x90]
100001670 jle r2, 0x0, +0xbf <PT_LOAD#0+0x1c70>
100001678 ldxdw r2, [r1 + 0xb0]
100001680 jgt r2, 0x3e8, +0xbf <PT_LOAD#0+0x1c80>
100001688 ldxdw r2, [r1 + 0xb8]
100001690 ldxdw r3, [r1 + 0xb0]
100001698 jgt r2, r3, +0xbc <PT_LOAD#0+0x1c80>
1000016a0 ldxdw r2, [r1 + 0x28d8]
1000016a8 jle r2, 0x0, +0xbc <PT_LOAD#0+0x1c90>
1000016b0 ldxdw r2, [r1 + 0x28d8]
1000016b8 lddw r3, 0xffffffff
1000016c8 jgt r2, r3, +0xb8 <PT_LOAD#0+0x1c90>
1000016d0 ldxdw r2, [r1 + 0x28e0]
1000016d8 lddw r3, 0xffffffff
1000016e8 jgt r2, r3, +0xb4 <PT_LOAD#0+0x1c90>
1000016f0 ldxdw r2, [r1 + 0xb0]
1000016f8 jne r2, 0x0, +0x2 <PT_LOAD#0+0x1710>
100001700 mov64 r2, 0x0
100001708 ja +0x15 <PT_LOAD#0+0x17b8>
100001710 ldxdw r2, [r1 + 0x28d8]
100001718 ldxdw r3, [r1 + 0xb0]
100001720 mov64 r0, r2
100001728 mul64 r2, r3
100001730 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x1750>
100001738 mov64 r4, r2
100001740 div64 r4, r3
100001748 jne r4, r0, +0x74 <PT_LOAD#0+0x1af0>
100001750 stxdw [r10 - 0x8], r2
100001758 mov64 r2, 0x2710
100001760 stxdw [r10 - 0x10], r2
100001768 ldxdw r2, [r10 - 0x8]
100001770 ldxdw r3, [r10 - 0x10]
100001778 add64 r2, r3
100001780 jlt r2, r3, +0x6d <PT_LOAD#0+0x1af0>
100001788 mov64 r3, 0x1
100001790 jlt r2, r3, +0x6b <PT_LOAD#0+0x1af0>
100001798 sub64 r2, r3
1000017a0 ldxdw r3, [r10 - 0x10]
1000017a8 jeq r3, 0x0, +0x68 <PT_LOAD#0+0x1af0>
1000017b0 div64 r2, r3
1000017b8 stxdw [r10 - 0x18], r2
1000017c0 ldxdw r2, [r1 + 0xb0]
1000017c8 jne r2, 0x0, +0x2 <PT_LOAD#0+0x17e0>
1000017d0 mov64 r2, 0x0
1000017d8 ja +0xc <PT_LOAD#0+0x1840>
1000017e0 ldxdw r2, [r10 - 0x18]
1000017e8 stxdw [r10 - 0x20], r2
1000017f0 ldxdw r2, [r1 + 0xb8]
1000017f8 stxdw [r10 - 0x28], r2
100001800 ldxdw r2, [r1 + 0xb0]
100001808 stxdw [r10 - 0x30], r2
100001810 ldxdw r6, [r10 - 0x20]
100001818 ldxdw r7, [r10 - 0x28]
100001820 ldxdw r8, [r10 - 0x30]
100001828 call 0x94
100001830 jne r5, 0x0, +0x57 <PT_LOAD#0+0x1af0>
100001838 mov64 r2, r0
100001840 stxdw [r10 - 0x38], r2
100001848 ldxdw r2, [r1 + 0x28d8]
100001850 ldxdw r3, [r10 - 0x18]
100001858 jlt r2, r3, +0x52 <PT_LOAD#0+0x1af0>
100001860 sub64 r2, r3
100001868 stxdw [r10 - 0x40], r2
100001870 ldxdw r2, [r1 + 0x88]
100001878 stxdw [r10 - 0x48], r2
100001880 ldxdw r2, [r10 - 0x40]
100001888 stxdw [r10 - 0x50], r2
100001890 ldxdw r2, [r1 + 0x90]
100001898 ldxdw r3, [r10 - 0x40]
1000018a0 add64 r2, r3
1000018a8 jlt r2, r3, +0x48 <PT_LOAD#0+0x1af0>
1000018b0 stxdw [r10 - 0x58], r2
1000018b8 ldxdw r6, [r10 - 0x48]
1000018c0 ldxdw r7, [r10 - 0x50]
1000018c8 ldxdw r8, [r10 - 0x58]
1000018d0 call 0x7f
1000018d8 jne r5, 0x0, +0x42 <PT_LOAD#0+0x1af0>
1000018e0 mov64 r2, r0
1000018e8 stxdw [r10 - 0x60], r2
1000018f0 ldxdw r2, [r1 + 0x90]
1000018f8 ldxdw r3, [r1 + 0x28d8]
100001900 add64 r2, r3
100001908 jlt r2, r3, +0x3c <PT_LOAD#0+0x1af0>
100001910 ldxdw r3, [r10 - 0x38]
100001918 jlt r2, r3, +0x3a <PT_LOAD#0+0x1af0>
100001920 sub64 r2, r3
100001928 lddw r3, 0xffffffff
100001938 jgt r2, r3, +0x6c <PT_LOAD#0+0x1ca0>
100001940 ldxdw r2, [r1 + 0xa8]
100001948 ldxdw r3, [r10 - 0x38]
100001950 add64 r2, r3
100001958 jlt r2, r3, +0x32 <PT_LOAD#0+0x1af0>
100001960 lddw r3, 0xffffffff
100001970 jgt r2, r3, +0x67 <PT_LOAD#0+0x1cb0>
100001978 ldxdw r2, [r10 - 0x60]
100001980 jle r2, 0x0, +0x67 <PT_LOAD#0+0x1cc0>
100001988 ldxdw r2, [r10 - 0x60]
100001990 ldxdw r3, [r1 + 0x28e0]
100001998 jlt r2, r3, +0x64 <PT_LOAD#0+0x1cc0>
1000019a0 ldxdw r2, [r1 + 0x90]
1000019a8 ldxdw r3, [r1 + 0x28d8]
1000019b0 add64 r2, r3
1000019b8 jlt r2, r3, +0x26 <PT_LOAD#0+0x1af0>
1000019c0 ldxdw r3, [r10 - 0x38]
1000019c8 jlt r2, r3, +0x24 <PT_LOAD#0+0x1af0>
1000019d0 sub64 r2, r3
1000019d8 stxdw [r1 + 0x90], r2
1000019e0 ldxdw r2, [r1 + 0x88]
1000019e8 ldxdw r3, [r10 - 0x60]
1000019f0 jlt r2, r3, +0x1f <PT_LOAD#0+0x1af0>
1000019f8 sub64 r2, r3
100001a00 stxdw [r1 + 0x88], r2
100001a08 ldxdw r2, [r1 + 0xa8]
100001a10 ldxdw r3, [r10 - 0x38]
100001a18 add64 r2, r3
100001a20 jlt r2, r3, +0x19 <PT_LOAD#0+0x1af0>
100001a28 stxdw [r1 + 0xa8], r2
100001a30 mov64 r0, 0x0
100001a38 exit
100001a40 mov64 r0, 0x3
100001a48 exit
100001a50 mov64 r0, 0x1
100001a58 exit
100001a60 mov64 r0, 0x1770
100001a68 exit
100001a70 mov64 r0, 0x1771
100001a78 exit
100001a80 mov64 r0, 0x1772
100001a88 exit
100001a90 mov64 r0, 0x1773
100001a98 exit
100001aa0 mov64 r0, 0x1774
100001aa8 exit
100001ab0 mov64 r0, 0x1775
100001ab8 exit
100001ac0 mov64 r0, 0x1776
100001ac8 exit
100001ad0 mov64 r0, 0x1777
100001ad8 exit
100001ae0 mov64 r0, 0x1778
100001ae8 exit
100001af0 mov64 r0, 0x2
100001af8 exit
100001b00 mov64 r0, 0x1779
100001b08 exit
100001b10 mov64 r0, 0x177a
100001b18 exit
100001b20 mov64 r0, 0x177b
100001b28 exit
100001b30 mov64 r0, 0x177c
100001b38 exit
100001b40 mov64 r0, 0x177d
100001b48 exit
100001b50 mov64 r0, 0x177e
100001b58 exit
100001b60 mov64 r0, 0x177f
100001b68 exit
100001b70 mov64 r0, 0x1780
100001b78 exit
100001b80 mov64 r0, 0x1781
100001b88 exit
100001b90 mov64 r0, 0x1782
100001b98 exit
100001ba0 mov64 r0, 0x1783
100001ba8 exit
100001bb0 mov64 r0, 0x1784
100001bb8 exit
100001bc0 mov64 r0, 0x1785
100001bc8 exit
100001bd0 mov64 r0, 0x1786
100001bd8 exit
100001be0 mov64 r0, 0x1787
100001be8 exit
100001bf0 mov64 r0, 0x1788
100001bf8 exit
100001c00 mov64 r0, 0x1789
100001c08 exit
100001c10 mov64 r0, 0x178a
100001c18 exit
100001c20 mov64 r0, 0x178b
100001c28 exit
100001c30 mov64 r0, 0x178c
100001c38 exit
100001c40 mov64 r0, 0x178d
100001c48 exit
100001c50 mov64 r0, 0x178e
100001c58 exit
100001c60 mov64 r0, 0x178f
100001c68 exit
100001c70 mov64 r0, 0x1790
100001c78 exit
100001c80 mov64 r0, 0x1791
100001c88 exit
100001c90 mov64 r0, 0x1792
100001c98 exit
100001ca0 mov64 r0, 0x1793
100001ca8 exit
100001cb0 mov64 r0, 0x1794
100001cb8 exit
100001cc0 mov64 r0, 0x1795
100001cc8 exit
100001cd0 jeq r8, 0x0, +0x89 <PT_LOAD#0+0x2120>
100001cd8 mov64 r4, -0x1
100001ce0 rsh64 r4, 0x20
100001ce8 mov64 r2, r6
100001cf0 and64 r2, r4
100001cf8 mov64 r3, r6
100001d00 rsh64 r3, 0x20
100001d08 mov64 r0, r7
100001d10 and64 r0, r4
100001d18 mov64 r9, r7
100001d20 rsh64 r9, 0x20
100001d28 mov64 r5, r6
100001d30 mul64 r5, r7
100001d38 mov64 r6, r2
100001d40 mul64 r6, r0
100001d48 rsh64 r6, 0x20
100001d50 mul64 r0, r3
100001d58 add64 r0, r6
100001d60 mov64 r6, r0
100001d68 and64 r6, r4
100001d70 rsh64 r0, 0x20
100001d78 mul64 r2, r9
100001d80 add64 r2, r6
100001d88 rsh64 r2, 0x20
100001d90 mul64 r9, r3
100001d98 add64 r9, r0
100001da0 add64 r9, r2
100001da8 mov64 r2, r8
100001db0 jne r9, 0x0, +0x3 <PT_LOAD#0+0x1dd0>
100001db8 div64 r5, r2
100001dc0 mov64 r0, r5
100001dc8 ja +0x68 <PT_LOAD#0+0x2110>
100001dd0 jge r9, r2, +0x69 <PT_LOAD#0+0x2120>
100001dd8 jgt r2, r4, +0xf <PT_LOAD#0+0x1e58>
100001de0 lsh64 r9, 0x20
100001de8 mov64 r0, r5
100001df0 rsh64 r0, 0x20
100001df8 or64 r9, r0
100001e00 mov64 r6, r9
100001e08 div64 r6, r2
100001e10 mod64 r9, r2
100001e18 lsh64 r9, 0x20
100001e20 and64 r5, r4
100001e28 or64 r9, r5
100001e30 div64 r9, r2
100001e38 lsh64 r6, 0x20
100001e40 add64 r6, r9
100001e48 mov64 r0, r6
100001e50 ja +0x57 <PT_LOAD#0+0x2110>
100001e58 jslt r2, 0x0, +0x21 <PT_LOAD#0+0x1f68>
100001e60 mov64 r8, 0x0
100001e68 mov64 r0, r2
100001e70 rsh64 r0, 0x30
100001e78 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1e90>
100001e80 lsh64 r2, 0x10
100001e88 add64 r8, 0x10
100001e90 mov64 r0, r2
100001e98 rsh64 r0, 0x38
100001ea0 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1eb8>
100001ea8 lsh64 r2, 0x8
100001eb0 add64 r8, 0x8
100001eb8 mov64 r0, r2
100001ec0 rsh64 r0, 0x3c
100001ec8 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1ee0>
100001ed0 lsh64 r2, 0x4
100001ed8 add64 r8, 0x4
100001ee0 mov64 r0, r2
100001ee8 rsh64 r0, 0x3e
100001ef0 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1f08>
100001ef8 lsh64 r2, 0x2
100001f00 add64 r8, 0x2
100001f08 mov64 r0, r2
100001f10 rsh64 r0, 0x3f
100001f18 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1f30>
100001f20 lsh64 r2, 0x1
100001f28 add64 r8, 0x1
100001f30 mov64 r0, 0x40
100001f38 sub64 r0, r8
100001f40 mov64 r7, r5
100001f48 rsh64 r7, r0
100001f50 lsh64 r9, r8
100001f58 or64 r9, r7
100001f60 lsh64 r5, r8
100001f68 mov64 r3, r2
100001f70 rsh64 r3, 0x20
100001f78 mov64 r8, r2
100001f80 and64 r8, r4
100001f88 mov64 r6, r5
100001f90 rsh64 r6, 0x20
100001f98 and64 r5, r4
100001fa0 mov64 r7, r9
100001fa8 div64 r7, r3
100001fb0 mov64 r2, r9
100001fb8 mod64 r2, r3
100001fc0 jeq r7, 0x0, +0x26 <PT_LOAD#0+0x20f8>
100001fc8 jgt r7, r4, +0x16 <PT_LOAD#0+0x2080>
100001fd0 mov64 r9, r2
100001fd8 lsh64 r9, 0x20
100001fe0 or64 r9, r6
100001fe8 mov64 r0, r8
100001ff0 mul64 r0, r7
100001ff8 jgt r0, r9, +0x10 <PT_LOAD#0+0x2080>
100002000 sub64 r9, r0
100002008 lsh64 r7, 0x20
100002010 mov64 r6, r9
100002018 div64 r6, r3
100002020 mov64 r2, r9
100002028 mod64 r2, r3
100002030 jgt r6, r4, +0x14 <PT_LOAD#0+0x20d8>
100002038 mov64 r9, r2
100002040 lsh64 r9, 0x20
100002048 or64 r9, r5
100002050 mov64 r0, r8
100002058 mul64 r0, r6
100002060 jgt r0, r9, +0xe <PT_LOAD#0+0x20d8>
100002068 add64 r7, r6
100002070 mov64 r0, r7
100002078 ja +0x12 <PT_LOAD#0+0x2110>
100002080 add64 r7, -0x1
100002088 add64 r2, r3
100002090 jgt r2, r4, +0x1 <PT_LOAD#0+0x20a0>
100002098 ja -0x1b <PT_LOAD#0+0x1fc8>
1000020a0 mov64 r9, r2
1000020a8 lsh64 r9, 0x20
1000020b0 or64 r9, r6
1000020b8 mov64 r0, r8
1000020c0 mul64 r0, r7
1000020c8 sub64 r9, r0
1000020d0 ja -0x1a <PT_LOAD#0+0x2008>
1000020d8 add64 r6, -0x1
1000020e0 add64 r2, r3
1000020e8 jgt r2, r4, -0x11 <PT_LOAD#0+0x2068>
1000020f0 ja -0x19 <PT_LOAD#0+0x2030>
1000020f8 lsh64 r9, 0x20
100002100 or64 r9, r6
100002108 ja -0x21 <PT_LOAD#0+0x2008>
100002110 mov64 r5, 0x0
100002118 exit
100002120 mov64 r5, 0x1
100002128 exit
