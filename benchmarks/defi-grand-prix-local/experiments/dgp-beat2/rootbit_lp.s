
rootbit_lp.so:	file format elf64-bpf

Disassembly of section PT_LOAD#0:

0000000100000000 <PT_LOAD#0>:
100000000 ldxdw r2, [r1 + 0x0]
100000008 jne r2, 0x3, +0x1bd <PT_LOAD#0+0xdf8>
100000010 add64 r1, 0x8
100000018 mov64 r6, r1
100000020 ldxb r2, [r1 + 0x2]
100000028 jne r2, 0x1, +0x1bb <PT_LOAD#0+0xe08>
100000030 ldxdw r2, [r1 + 0x50]
100000038 jne r2, 0x60, +0x1bb <PT_LOAD#0+0xe18>
100000040 add64 r1, 0x28c0
100000048 ldxb r2, [r1 + 0x0]
100000050 jne r2, 0xff, +0x1ba <PT_LOAD#0+0xe28>
100000058 mov64 r7, r1
100000060 ldxb r2, [r1 + 0x2]
100000068 jne r2, 0x1, +0x1b3 <PT_LOAD#0+0xe08>
100000070 ldxdw r2, [r1 + 0x50]
100000078 jne r2, 0x50, +0x1b3 <PT_LOAD#0+0xe18>
100000080 add64 r1, 0x28b0
100000088 ldxb r2, [r1 + 0x0]
100000090 jne r2, 0xff, +0x1b2 <PT_LOAD#0+0xe28>
100000098 mov64 r8, r1
1000000a0 ldxb r2, [r1 + 0x1]
1000000a8 jne r2, 0x1, +0x1b1 <PT_LOAD#0+0xe38>
1000000b0 ldxdw r2, [r1 + 0x50]
1000000b8 add64 r2, 0x2867
1000000c0 and64 r2, -0x8
1000000c8 add64 r1, r2
1000000d0 ldxdw r2, [r1 + 0x0]
1000000d8 jne r2, 0x19, +0x1ad <PT_LOAD#0+0xe48>
1000000e0 add64 r1, 0x8
1000000e8 stxdw [r10 - 0x8], r1
1000000f0 add64 r1, 0x19
1000000f8 stxdw [r10 - 0x10], r1
100000100 ldxdw r2, [r6 + 0x28]
100000108 ldxdw r3, [r1 + 0x0]
100000110 jne r2, r3, +0x1a8 <PT_LOAD#0+0xe58>
100000118 ldxdw r2, [r6 + 0x30]
100000120 ldxdw r3, [r1 + 0x8]
100000128 jne r2, r3, +0x1a5 <PT_LOAD#0+0xe58>
100000130 ldxdw r2, [r6 + 0x38]
100000138 ldxdw r3, [r1 + 0x10]
100000140 jne r2, r3, +0x1a2 <PT_LOAD#0+0xe58>
100000148 ldxdw r2, [r6 + 0x40]
100000150 ldxdw r3, [r1 + 0x18]
100000158 jne r2, r3, +0x19f <PT_LOAD#0+0xe58>
100000160 ldxdw r2, [r7 + 0x28]
100000168 ldxdw r3, [r1 + 0x0]
100000170 jne r2, r3, +0x19c <PT_LOAD#0+0xe58>
100000178 ldxdw r2, [r7 + 0x30]
100000180 ldxdw r3, [r1 + 0x8]
100000188 jne r2, r3, +0x199 <PT_LOAD#0+0xe58>
100000190 ldxdw r2, [r7 + 0x38]
100000198 ldxdw r3, [r1 + 0x10]
1000001a0 jne r2, r3, +0x196 <PT_LOAD#0+0xe58>
1000001a8 ldxdw r2, [r7 + 0x40]
1000001b0 ldxdw r3, [r1 + 0x18]
1000001b8 jne r2, r3, +0x193 <PT_LOAD#0+0xe58>
1000001c0 ldxdw r0, [r10 - 0x8]
1000001c8 ldxb r2, [r0 + 0x0]
1000001d0 jne r2, 0x0, +0x20 <PT_LOAD#0+0x2d8>
1000001d8 ldxdw r2, [r6 + 0x58]
1000001e0 jne r2, 0x0, +0x190 <PT_LOAD#0+0xe68>
1000001e8 ldxdw r2, [r0 + 0x1]
1000001f0 jgt r2, 0x3e8, +0x190 <PT_LOAD#0+0xe78>
1000001f8 ldxdw r2, [r0 + 0x9]
100000200 ldxdw r3, [r0 + 0x1]
100000208 jgt r2, r3, +0x18f <PT_LOAD#0+0xe88>
100000210 mov64 r2, 0x1
100000218 stxdw [r6 + 0x58], r2
100000220 ldxdw r2, [r8 + 0x8]
100000228 stxdw [r6 + 0x60], r2
100000230 ldxdw r2, [r8 + 0x10]
100000238 stxdw [r6 + 0x68], r2
100000240 ldxdw r2, [r8 + 0x18]
100000248 stxdw [r6 + 0x70], r2
100000250 ldxdw r2, [r8 + 0x20]
100000258 stxdw [r6 + 0x78], r2
100000260 mov64 r2, 0x0
100000268 stxdw [r6 + 0x80], r2
100000270 mov64 r2, 0x0
100000278 stxdw [r6 + 0x88], r2
100000280 mov64 r2, 0x0
100000288 stxdw [r6 + 0x90], r2
100000290 mov64 r2, 0x0
100000298 stxdw [r6 + 0x98], r2
1000002a0 mov64 r2, 0x0
1000002a8 stxdw [r6 + 0xa0], r2
1000002b0 ldxdw r2, [r0 + 0x1]
1000002b8 stxdw [r6 + 0xa8], r2
1000002c0 ldxdw r2, [r0 + 0x9]
1000002c8 stxdw [r6 + 0xb0], r2
1000002d0 ja +0x162 <PT_LOAD#0+0xde8>
1000002d8 ldxb r2, [r0 + 0x0]
1000002e0 jne r2, 0x1, +0x19 <PT_LOAD#0+0x3b0>
1000002e8 ldxdw r2, [r7 + 0x58]
1000002f0 jne r2, 0x0, +0x16e <PT_LOAD#0+0xe68>
1000002f8 ldxdw r2, [r6 + 0x58]
100000300 jne r2, 0x1, +0x172 <PT_LOAD#0+0xe98>
100000308 mov64 r2, 0x1
100000310 stxdw [r7 + 0x58], r2
100000318 ldxdw r2, [r6 + 0x8]
100000320 stxdw [r7 + 0x60], r2
100000328 ldxdw r2, [r6 + 0x10]
100000330 stxdw [r7 + 0x68], r2
100000338 ldxdw r2, [r6 + 0x18]
100000340 stxdw [r7 + 0x70], r2
100000348 ldxdw r2, [r6 + 0x20]
100000350 stxdw [r7 + 0x78], r2
100000358 ldxdw r2, [r8 + 0x8]
100000360 stxdw [r7 + 0x80], r2
100000368 ldxdw r2, [r8 + 0x10]
100000370 stxdw [r7 + 0x88], r2
100000378 ldxdw r2, [r8 + 0x18]
100000380 stxdw [r7 + 0x90], r2
100000388 ldxdw r2, [r8 + 0x20]
100000390 stxdw [r7 + 0x98], r2
100000398 mov64 r2, 0x0
1000003a0 stxdw [r7 + 0xa0], r2
1000003a8 ja +0x147 <PT_LOAD#0+0xde8>
1000003b0 ldxdw r2, [r6 + 0x58]
1000003b8 jne r2, 0x1, +0x15b <PT_LOAD#0+0xe98>
1000003c0 ldxdw r2, [r7 + 0x58]
1000003c8 jne r2, 0x1, +0x159 <PT_LOAD#0+0xe98>
1000003d0 ldxdw r2, [r7 + 0x60]
1000003d8 ldxdw r3, [r6 + 0x8]
1000003e0 jne r2, r3, +0x158 <PT_LOAD#0+0xea8>
1000003e8 ldxdw r2, [r7 + 0x68]
1000003f0 ldxdw r3, [r6 + 0x10]
1000003f8 jne r2, r3, +0x155 <PT_LOAD#0+0xea8>
100000400 ldxdw r2, [r7 + 0x70]
100000408 ldxdw r3, [r6 + 0x18]
100000410 jne r2, r3, +0x152 <PT_LOAD#0+0xea8>
100000418 ldxdw r2, [r7 + 0x78]
100000420 ldxdw r3, [r6 + 0x20]
100000428 jne r2, r3, +0x14f <PT_LOAD#0+0xea8>
100000430 ldxdw r2, [r7 + 0x80]
100000438 ldxdw r3, [r8 + 0x8]
100000440 jne r2, r3, +0x14c <PT_LOAD#0+0xea8>
100000448 ldxdw r2, [r7 + 0x88]
100000450 ldxdw r3, [r8 + 0x10]
100000458 jne r2, r3, +0x149 <PT_LOAD#0+0xea8>
100000460 ldxdw r2, [r7 + 0x90]
100000468 ldxdw r3, [r8 + 0x18]
100000470 jne r2, r3, +0x146 <PT_LOAD#0+0xea8>
100000478 ldxdw r2, [r7 + 0x98]
100000480 ldxdw r3, [r8 + 0x20]
100000488 jne r2, r3, +0x143 <PT_LOAD#0+0xea8>
100000490 ldxb r2, [r0 + 0x0]
100000498 jne r2, 0x2, +0x4b <PT_LOAD#0+0x6f8>
1000004a0 ldxdw r2, [r6 + 0x90]
1000004a8 jne r2, 0x0, +0x141 <PT_LOAD#0+0xeb8>
1000004b0 ldxdw r2, [r6 + 0x80]
1000004b8 jne r2, 0x0, +0x13f <PT_LOAD#0+0xeb8>
1000004c0 ldxdw r2, [r6 + 0x88]
1000004c8 jne r2, 0x0, +0x13d <PT_LOAD#0+0xeb8>
1000004d0 ldxdw r2, [r0 + 0x1]
1000004d8 jle r2, 0x0, +0x13d <PT_LOAD#0+0xec8>
1000004e0 ldxdw r2, [r0 + 0x9]
1000004e8 jle r2, 0x0, +0x13b <PT_LOAD#0+0xec8>
1000004f0 ldxdw r2, [r0 + 0x1]
1000004f8 stxdw [r10 - 0x18], r2
100000500 lddw r2, 0xffffffff
100000510 ldxdw r3, [r10 - 0x18]
100000518 jgt r3, r2, +0x137 <PT_LOAD#0+0xed8>
100000520 ldxdw r2, [r0 + 0x9]
100000528 stxdw [r10 - 0x18], r2
100000530 lddw r2, 0xffffffff
100000540 ldxdw r3, [r10 - 0x18]
100000548 jgt r3, r2, +0x131 <PT_LOAD#0+0xed8>
100000550 ldxdw r2, [r0 + 0x11]
100000558 jle r2, 0x0, +0x131 <PT_LOAD#0+0xee8>
100000560 stxdw [r10 - 0x18], r2
100000568 lddw r2, 0xffffffff
100000578 ldxdw r3, [r10 - 0x18]
100000580 jgt r3, r2, +0x12c <PT_LOAD#0+0xee8>
100000588 ldxdw r2, [r7 + 0xa0]
100000590 jne r2, 0x0, +0x12c <PT_LOAD#0+0xef8>
100000598 ldxdw r2, [r0 + 0x1]
1000005a0 ldxdw r3, [r0 + 0x9]
1000005a8 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x5c8>
1000005b0 mov64 r4, -0x1
1000005b8 div64 r4, r3
1000005c0 jgt r2, r4, +0x128 <PT_LOAD#0+0xf08>
1000005c8 mul64 r2, r3
1000005d0 stxdw [r10 - 0x18], r2
1000005d8 ldxdw r2, [r0 + 0x11]
1000005e0 mov64 r3, r2
1000005e8 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x608>
1000005f0 mov64 r4, -0x1
1000005f8 div64 r4, r3
100000600 jgt r2, r4, +0x120 <PT_LOAD#0+0xf08>
100000608 mul64 r2, r3
100000610 ldxdw r3, [r10 - 0x18]
100000618 jgt r2, r3, +0x11f <PT_LOAD#0+0xf18>
100000620 ldxdw r2, [r0 + 0x11]
100000628 stxdw [r10 - 0x20], r2
100000630 lddw r2, 0xffffffff
100000640 ldxdw r3, [r10 - 0x20]
100000648 jge r3, r2, +0xc <PT_LOAD#0+0x6b0>
100000650 ldxdw r2, [r0 + 0x11]
100000658 mov64 r3, 0x1
100000660 add64 r2, r3
100000668 jlt r2, r3, +0x113 <PT_LOAD#0+0xf08>
100000670 mov64 r3, r2
100000678 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x698>
100000680 mov64 r4, -0x1
100000688 div64 r4, r3
100000690 jgt r2, r4, +0x10e <PT_LOAD#0+0xf08>
100000698 mul64 r2, r3
1000006a0 ldxdw r3, [r10 - 0x18]
1000006a8 jle r2, r3, +0x10f <PT_LOAD#0+0xf28>
1000006b0 ldxdw r2, [r0 + 0x1]
1000006b8 stxdw [r6 + 0x80], r2
1000006c0 ldxdw r2, [r0 + 0x9]
1000006c8 stxdw [r6 + 0x88], r2
1000006d0 ldxdw r2, [r0 + 0x11]
1000006d8 stxdw [r6 + 0x90], r2
1000006e0 ldxdw r2, [r0 + 0x11]
1000006e8 stxdw [r7 + 0xa0], r2
1000006f0 ja +0xde <PT_LOAD#0+0xde8>
1000006f8 ldxb r2, [r0 + 0x0]
100000700 jne r2, 0x3, +0x83 <PT_LOAD#0+0xb20>
100000708 ldxdw r2, [r6 + 0x90]
100000710 jle r2, 0x0, +0xf4 <PT_LOAD#0+0xeb8>
100000718 ldxdw r2, [r6 + 0x80]
100000720 jle r2, 0x0, +0xf2 <PT_LOAD#0+0xeb8>
100000728 ldxdw r2, [r6 + 0x88]
100000730 jle r2, 0x0, +0xf0 <PT_LOAD#0+0xeb8>
100000738 ldxdw r2, [r0 + 0x1]
100000740 jle r2, 0x0, +0xf0 <PT_LOAD#0+0xec8>
100000748 stxdw [r10 - 0x18], r2
100000750 lddw r2, 0xffffffff
100000760 ldxdw r3, [r10 - 0x18]
100000768 jgt r3, r2, +0xeb <PT_LOAD#0+0xec8>
100000770 ldxdw r2, [r0 + 0x9]
100000778 stxdw [r10 - 0x18], r2
100000780 lddw r2, 0xffffffff
100000790 ldxdw r3, [r10 - 0x18]
100000798 jgt r3, r2, +0xe5 <PT_LOAD#0+0xec8>
1000007a0 ldxdw r2, [r0 + 0x1]
1000007a8 ldxdw r3, [r6 + 0x88]
1000007b0 jeq r3, 0x0, +0x3 <PT_LOAD#0+0x7d0>
1000007b8 mov64 r4, -0x1
1000007c0 div64 r4, r3
1000007c8 jgt r2, r4, +0xe7 <PT_LOAD#0+0xf08>
1000007d0 mul64 r2, r3
1000007d8 ldxdw r3, [r6 + 0x80]
1000007e0 add64 r2, r3
1000007e8 jlt r2, r3, +0xe3 <PT_LOAD#0+0xf08>
1000007f0 mov64 r3, 0x1
1000007f8 jlt r2, r3, +0xe1 <PT_LOAD#0+0xf08>
100000800 sub64 r2, r3
100000808 ldxdw r3, [r6 + 0x80]
100000810 jeq r3, 0x0, +0xde <PT_LOAD#0+0xf08>
100000818 div64 r2, r3
100000820 stxdw [r10 - 0x18], r2
100000828 stxdw [r10 - 0x20], r0
100000830 stxdw [r10 - 0x28], r1
100000838 stxdw [r10 - 0x30], r4
100000840 stxdw [r10 - 0x38], r5
100000848 ldxdw r2, [r0 + 0x1]
100000850 stxdw [r10 - 0x40], r2
100000858 ldxdw r2, [r6 + 0x90]
100000860 stxdw [r10 - 0x48], r2
100000868 ldxdw r2, [r6 + 0x80]
100000870 stxdw [r10 - 0x50], r2
100000878 ldxdw r2, [r10 - 0x40]
100000880 ldxdw r3, [r10 - 0x48]
100000888 ldxdw r4, [r10 - 0x50]
100000890 mov64 r5, 0x0
100000898 call 0xd7
1000008a0 jne r5, 0x0, +0xcc <PT_LOAD#0+0xf08>
1000008a8 mov64 r2, r0
1000008b0 ldxdw r0, [r10 - 0x20]
1000008b8 ldxdw r1, [r10 - 0x28]
1000008c0 ldxdw r4, [r10 - 0x30]
1000008c8 ldxdw r5, [r10 - 0x38]
1000008d0 stxdw [r10 - 0x20], r2
1000008d8 ldxdw r2, [r10 - 0x18]
1000008e0 stxdw [r10 - 0x28], r2
1000008e8 lddw r2, 0xffffffff
1000008f8 ldxdw r3, [r10 - 0x28]
100000900 jgt r3, r2, +0xba <PT_LOAD#0+0xed8>
100000908 ldxdw r2, [r6 + 0x80]
100000910 ldxdw r3, [r0 + 0x1]
100000918 add64 r2, r3
100000920 jlt r2, r3, +0xbc <PT_LOAD#0+0xf08>
100000928 stxdw [r10 - 0x28], r2
100000930 lddw r2, 0xffffffff
100000940 ldxdw r3, [r10 - 0x28]
100000948 jgt r3, r2, +0xb3 <PT_LOAD#0+0xee8>
100000950 ldxdw r2, [r6 + 0x88]
100000958 ldxdw r3, [r10 - 0x18]
100000960 add64 r2, r3
100000968 jlt r2, r3, +0xb3 <PT_LOAD#0+0xf08>
100000970 stxdw [r10 - 0x28], r2
100000978 lddw r2, 0xffffffff
100000988 ldxdw r3, [r10 - 0x28]
100000990 jgt r3, r2, +0xaa <PT_LOAD#0+0xee8>
100000998 ldxdw r2, [r6 + 0x90]
1000009a0 ldxdw r3, [r10 - 0x20]
1000009a8 add64 r2, r3
1000009b0 jlt r2, r3, +0xaa <PT_LOAD#0+0xf08>
1000009b8 stxdw [r10 - 0x28], r2
1000009c0 lddw r2, 0xffffffff
1000009d0 ldxdw r3, [r10 - 0x28]
1000009d8 jgt r3, r2, +0xa1 <PT_LOAD#0+0xee8>
1000009e0 ldxdw r2, [r10 - 0x20]
1000009e8 jle r2, 0x0, +0xa1 <PT_LOAD#0+0xef8>
1000009f0 ldxdw r2, [r10 - 0x18]
1000009f8 ldxdw r3, [r0 + 0x9]
100000a00 jgt r2, r3, +0xa2 <PT_LOAD#0+0xf18>
100000a08 ldxdw r2, [r7 + 0xa0]
100000a10 stxdw [r10 - 0x28], r2
100000a18 ldxdw r2, [r6 + 0x90]
100000a20 ldxdw r3, [r10 - 0x28]
100000a28 jgt r3, r2, +0x9f <PT_LOAD#0+0xf28>
100000a30 ldxdw r2, [r7 + 0xa0]
100000a38 ldxdw r3, [r10 - 0x20]
100000a40 add64 r2, r3
100000a48 jlt r2, r3, +0x97 <PT_LOAD#0+0xf08>
100000a50 stxdw [r10 - 0x28], r2
100000a58 lddw r2, 0xffffffff
100000a68 ldxdw r3, [r10 - 0x28]
100000a70 jgt r3, r2, +0x98 <PT_LOAD#0+0xf38>
100000a78 ldxdw r2, [r6 + 0x80]
100000a80 ldxdw r3, [r0 + 0x1]
100000a88 add64 r2, r3
100000a90 jlt r2, r3, +0x8e <PT_LOAD#0+0xf08>
100000a98 stxdw [r6 + 0x80], r2
100000aa0 ldxdw r2, [r6 + 0x88]
100000aa8 ldxdw r3, [r10 - 0x18]
100000ab0 add64 r2, r3
100000ab8 jlt r2, r3, +0x89 <PT_LOAD#0+0xf08>
100000ac0 stxdw [r6 + 0x88], r2
100000ac8 ldxdw r2, [r6 + 0x90]
100000ad0 ldxdw r3, [r10 - 0x20]
100000ad8 add64 r2, r3
100000ae0 jlt r2, r3, +0x84 <PT_LOAD#0+0xf08>
100000ae8 stxdw [r6 + 0x90], r2
100000af0 ldxdw r2, [r7 + 0xa0]
100000af8 ldxdw r3, [r10 - 0x20]
100000b00 add64 r2, r3
100000b08 jlt r2, r3, +0x7f <PT_LOAD#0+0xf08>
100000b10 stxdw [r7 + 0xa0], r2
100000b18 ja +0x59 <PT_LOAD#0+0xde8>
100000b20 ldxb r2, [r0 + 0x0]
100000b28 jne r2, 0x4, +0x83 <PT_LOAD#0+0xf48>
100000b30 ldxdw r2, [r6 + 0x90]
100000b38 jle r2, 0x0, +0x6f <PT_LOAD#0+0xeb8>
100000b40 ldxdw r2, [r6 + 0x80]
100000b48 jle r2, 0x0, +0x6d <PT_LOAD#0+0xeb8>
100000b50 ldxdw r2, [r6 + 0x88]
100000b58 jle r2, 0x0, +0x6b <PT_LOAD#0+0xeb8>
100000b60 ldxdw r2, [r0 + 0x1]
100000b68 jle r2, 0x0, +0x6b <PT_LOAD#0+0xec8>
100000b70 stxdw [r10 - 0x18], r2
100000b78 lddw r2, 0xffffffff
100000b88 ldxdw r3, [r10 - 0x18]
100000b90 jgt r3, r2, +0x66 <PT_LOAD#0+0xec8>
100000b98 ldxdw r2, [r0 + 0x1]
100000ba0 stxdw [r10 - 0x18], r2
100000ba8 ldxdw r2, [r7 + 0xa0]
100000bb0 ldxdw r3, [r10 - 0x18]
100000bb8 jgt r3, r2, +0x63 <PT_LOAD#0+0xed8>
100000bc0 stxdw [r10 - 0x18], r0
100000bc8 stxdw [r10 - 0x20], r1
100000bd0 stxdw [r10 - 0x28], r4
100000bd8 stxdw [r10 - 0x30], r5
100000be0 ldxdw r2, [r0 + 0x1]
100000be8 stxdw [r10 - 0x38], r2
100000bf0 ldxdw r2, [r6 + 0x80]
100000bf8 stxdw [r10 - 0x40], r2
100000c00 ldxdw r2, [r6 + 0x90]
100000c08 stxdw [r10 - 0x48], r2
100000c10 ldxdw r2, [r10 - 0x38]
100000c18 ldxdw r3, [r10 - 0x40]
100000c20 ldxdw r4, [r10 - 0x48]
100000c28 mov64 r5, 0x0
100000c30 call 0x64
100000c38 jne r5, 0x0, +0x59 <PT_LOAD#0+0xf08>
100000c40 mov64 r2, r0
100000c48 ldxdw r0, [r10 - 0x18]
100000c50 ldxdw r1, [r10 - 0x20]
100000c58 ldxdw r4, [r10 - 0x28]
100000c60 ldxdw r5, [r10 - 0x30]
100000c68 stxdw [r10 - 0x18], r2
100000c70 stxdw [r10 - 0x20], r0
100000c78 stxdw [r10 - 0x28], r1
100000c80 stxdw [r10 - 0x30], r4
100000c88 stxdw [r10 - 0x38], r5
100000c90 ldxdw r2, [r0 + 0x1]
100000c98 stxdw [r10 - 0x40], r2
100000ca0 ldxdw r2, [r6 + 0x88]
100000ca8 stxdw [r10 - 0x48], r2
100000cb0 ldxdw r2, [r6 + 0x90]
100000cb8 stxdw [r10 - 0x50], r2
100000cc0 ldxdw r2, [r10 - 0x40]
100000cc8 ldxdw r3, [r10 - 0x48]
100000cd0 ldxdw r4, [r10 - 0x50]
100000cd8 mov64 r5, 0x0
100000ce0 call 0x4e
100000ce8 jne r5, 0x0, +0x43 <PT_LOAD#0+0xf08>
100000cf0 mov64 r2, r0
100000cf8 ldxdw r0, [r10 - 0x20]
100000d00 ldxdw r1, [r10 - 0x28]
100000d08 ldxdw r4, [r10 - 0x30]
100000d10 ldxdw r5, [r10 - 0x38]
100000d18 stxdw [r10 - 0x20], r2
100000d20 ldxdw r2, [r10 - 0x18]
100000d28 ldxdw r3, [r10 - 0x20]
100000d30 add64 r2, r3
100000d38 jlt r2, r3, +0x39 <PT_LOAD#0+0xf08>
100000d40 jle r2, 0x0, +0x34 <PT_LOAD#0+0xee8>
100000d48 ldxdw r2, [r6 + 0x80]
100000d50 ldxdw r3, [r10 - 0x18]
100000d58 jlt r2, r3, +0x35 <PT_LOAD#0+0xf08>
100000d60 sub64 r2, r3
100000d68 stxdw [r6 + 0x80], r2
100000d70 ldxdw r2, [r6 + 0x88]
100000d78 ldxdw r3, [r10 - 0x20]
100000d80 jlt r2, r3, +0x30 <PT_LOAD#0+0xf08>
100000d88 sub64 r2, r3
100000d90 stxdw [r6 + 0x88], r2
100000d98 ldxdw r2, [r6 + 0x90]
100000da0 ldxdw r3, [r0 + 0x1]
100000da8 jlt r2, r3, +0x2b <PT_LOAD#0+0xf08>
100000db0 sub64 r2, r3
100000db8 stxdw [r6 + 0x90], r2
100000dc0 ldxdw r2, [r7 + 0xa0]
100000dc8 ldxdw r3, [r0 + 0x1]
100000dd0 jlt r2, r3, +0x26 <PT_LOAD#0+0xf08>
100000dd8 sub64 r2, r3
100000de0 stxdw [r7 + 0xa0], r2
100000de8 mov64 r0, 0x0
100000df0 exit
100000df8 mov64 r0, 0x1
100000e00 exit
100000e08 mov64 r0, 0x4
100000e10 exit
100000e18 mov64 r0, 0x6
100000e20 exit
100000e28 mov64 r0, 0x2
100000e30 exit
100000e38 mov64 r0, 0x3
100000e40 exit
100000e48 mov64 r0, 0x8
100000e50 exit
100000e58 mov64 r0, 0x9
100000e60 exit
100000e68 mov64 r0, 0x5f
100000e70 exit
100000e78 mov64 r0, 0x38e
100000e80 exit
100000e88 mov64 r0, 0x38f
100000e90 exit
100000e98 mov64 r0, 0x60
100000ea0 exit
100000ea8 mov64 r0, 0x5d
100000eb0 exit
100000eb8 mov64 r0, 0x398
100000ec0 exit
100000ec8 mov64 r0, 0x399
100000ed0 exit
100000ed8 mov64 r0, 0x39a
100000ee0 exit
100000ee8 mov64 r0, 0x39b
100000ef0 exit
100000ef8 mov64 r0, 0x39c
100000f00 exit
100000f08 mov64 r0, 0xb
100000f10 exit
100000f18 mov64 r0, 0x39d
100000f20 exit
100000f28 mov64 r0, 0x39e
100000f30 exit
100000f38 mov64 r0, 0x39f
100000f40 exit
100000f48 mov64 r0, 0x5b
100000f50 exit
100000f58 jeq r4, 0x0, +0x8f <PT_LOAD#0+0x13d8>
100000f60 lddw r9, 0x100000000
100000f70 mov64 r6, r2
100000f78 mod64 r6, r9
100000f80 div64 r2, r9
100000f88 mov64 r7, r3
100000f90 mod64 r7, r9
100000f98 div64 r3, r9
100000fa0 mov64 r0, r6
100000fa8 mul64 r0, r7
100000fb0 mov64 r8, r0
100000fb8 div64 r8, r9
100000fc0 mod64 r0, r9
100000fc8 mul64 r7, r2
100000fd0 add64 r7, r8
100000fd8 mul64 r6, r3
100000fe0 mov64 r8, r7
100000fe8 mod64 r8, r9
100000ff0 add64 r6, r8
100000ff8 mul64 r2, r3
100001000 div64 r7, r9
100001008 add64 r2, r7
100001010 mov64 r8, r6
100001018 div64 r8, r9
100001020 add64 r2, r8
100001028 mul64 r6, r9
100001030 add64 r0, r6
100001038 jeq r5, 0x0, +0xb <PT_LOAD#0+0x1098>
100001040 jeq r5, 0x1, +0x5 <PT_LOAD#0+0x1070>
100001048 jne r0, 0x0, +0x2 <PT_LOAD#0+0x1060>
100001050 jeq r2, 0x0, +0x70 <PT_LOAD#0+0x13d8>
100001058 sub64 r2, 0x1
100001060 sub64 r0, 0x1
100001068 ja +0x5 <PT_LOAD#0+0x1098>
100001070 mov64 r3, r4
100001078 sub64 r3, 0x1
100001080 add64 r0, r3
100001088 jge r0, r3, +0x1 <PT_LOAD#0+0x1098>
100001090 add64 r2, 0x1
100001098 jge r2, r4, +0x67 <PT_LOAD#0+0x13d8>
1000010a0 jne r2, 0x0, +0x2 <PT_LOAD#0+0x10b8>
1000010a8 div64 r0, r4
1000010b0 ja +0x62 <PT_LOAD#0+0x13c8>
1000010b8 jge r4, r9, +0xe <PT_LOAD#0+0x1130>
1000010c0 mov64 r3, r0
1000010c8 div64 r3, r9
1000010d0 mul64 r2, r9
1000010d8 add64 r2, r3
1000010e0 mov64 r3, r2
1000010e8 div64 r3, r4
1000010f0 mod64 r2, r4
1000010f8 mul64 r2, r9
100001100 mod64 r0, r9
100001108 add64 r0, r2
100001110 div64 r0, r4
100001118 mul64 r3, r9
100001120 add64 r0, r3
100001128 ja +0x53 <PT_LOAD#0+0x13c8>
100001130 mov64 r6, 0x1
100001138 lddw r3, 0x1000000000000
100001148 jge r4, r3, +0x2 <PT_LOAD#0+0x1160>
100001150 mul64 r4, 0x10000
100001158 mul64 r6, 0x10000
100001160 lddw r3, 0x100000000000000
100001170 jge r4, r3, +0x2 <PT_LOAD#0+0x1188>
100001178 mul64 r4, 0x100
100001180 mul64 r6, 0x100
100001188 lddw r3, 0x1000000000000000
100001198 jge r4, r3, +0x2 <PT_LOAD#0+0x11b0>
1000011a0 mul64 r4, 0x10
1000011a8 mul64 r6, 0x10
1000011b0 lddw r3, 0x4000000000000000
1000011c0 jge r4, r3, +0x2 <PT_LOAD#0+0x11d8>
1000011c8 mul64 r4, 0x4
1000011d0 mul64 r6, 0x4
1000011d8 lddw r3, -0x8000000000000000
1000011e8 jge r4, r3, +0x2 <PT_LOAD#0+0x1200>
1000011f0 mul64 r4, 0x2
1000011f8 mul64 r6, 0x2
100001200 jeq r6, 0x1, +0x8 <PT_LOAD#0+0x1248>
100001208 mov64 r3, -0x1
100001210 div64 r3, r6
100001218 add64 r3, 0x1
100001220 mov64 r7, r0
100001228 div64 r7, r3
100001230 mul64 r2, r6
100001238 add64 r2, r7
100001240 mul64 r0, r6
100001248 mov64 r3, r4
100001250 div64 r3, r9
100001258 mod64 r4, r9
100001260 mov64 r1, r3
100001268 mul64 r1, r9
100001270 mov64 r6, r0
100001278 div64 r6, r9
100001280 mod64 r0, r9
100001288 mov64 r5, r2
100001290 div64 r5, r3
100001298 mov64 r7, r2
1000012a0 mod64 r7, r3
1000012a8 mul64 r7, r9
1000012b0 add64 r7, r6
1000012b8 mov64 r8, r5
1000012c0 mul64 r8, r4
1000012c8 jge r7, r8, +0x8 <PT_LOAD#0+0x1310>
1000012d0 sub64 r5, 0x1
1000012d8 sub64 r8, r4
1000012e0 add64 r7, r1
1000012e8 jlt r7, r1, +0x4 <PT_LOAD#0+0x1310>
1000012f0 jge r7, r8, +0x3 <PT_LOAD#0+0x1310>
1000012f8 sub64 r5, 0x1
100001300 sub64 r8, r4
100001308 add64 r7, r1
100001310 mov64 r2, r7
100001318 sub64 r2, r8
100001320 mov64 r6, r5
100001328 mul64 r6, r9
100001330 mov64 r5, r2
100001338 div64 r5, r3
100001340 mov64 r7, r2
100001348 mod64 r7, r3
100001350 mul64 r7, r9
100001358 add64 r7, r0
100001360 mov64 r8, r5
100001368 mul64 r8, r4
100001370 jge r7, r8, +0x8 <PT_LOAD#0+0x13b8>
100001378 sub64 r5, 0x1
100001380 sub64 r8, r4
100001388 add64 r7, r1
100001390 jlt r7, r1, +0x4 <PT_LOAD#0+0x13b8>
100001398 jge r7, r8, +0x3 <PT_LOAD#0+0x13b8>
1000013a0 sub64 r5, 0x1
1000013a8 sub64 r8, r4
1000013b0 add64 r7, r1
1000013b8 mov64 r0, r6
1000013c0 add64 r0, r5
1000013c8 mov64 r5, 0x0
1000013d0 exit
1000013d8 mov64 r5, 0x1
1000013e0 exit
