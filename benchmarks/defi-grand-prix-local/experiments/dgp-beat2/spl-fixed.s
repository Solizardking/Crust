
spl-fixed.so:	file format elf64-bpf

Disassembly of section PT_LOAD#0:

0000000100000000 <PT_LOAD#0>:
100000000 ldxdw r2, [r1 + 0x0]
100000008 jne r2, 0x4, +0x9f <PT_LOAD#0+0x508>
100000010 ldxb r2, [r1 + 0x8]
100000018 jne r2, 0xff, +0x9d <PT_LOAD#0+0x508>
100000020 ldxdw r2, [r1 + 0x58]
100000028 jne r2, 0xa5, +0x9b <PT_LOAD#0+0x508>
100000030 ldxb r2, [r1 + 0x2910]
100000038 jne r2, 0xff, +0x99 <PT_LOAD#0+0x508>
100000040 ldxdw r2, [r1 + 0x2960]
100000048 jne r2, 0xa5, +0x97 <PT_LOAD#0+0x508>
100000050 ldxb r2, [r1 + 0x5218]
100000058 jne r2, 0xff, +0x95 <PT_LOAD#0+0x508>
100000060 ldxdw r2, [r1 + 0x5268]
100000068 jne r2, 0x0, +0x93 <PT_LOAD#0+0x508>
100000070 ldxb r2, [r1 + 0x7a78]
100000078 jne r2, 0xff, +0x91 <PT_LOAD#0+0x508>
100000080 ldxdw r2, [r1 + 0x7ac8]
100000088 jne r2, 0x24, +0x8f <PT_LOAD#0+0x508>
100000090 ldxdw r2, [r1 - 0x5d00]
100000098 jne r2, 0x10, +0x8d <PT_LOAD#0+0x508>
1000000a0 ldxdw r2, [r1 - 0x5cf8]
1000000a8 lddw r3, -0x45bafc731837cb5d
1000000b8 jne r2, r3, +0x89 <PT_LOAD#0+0x508>
1000000c0 ldxb r2, [r1 + 0xa]
1000000c8 jne r2, 0x1, +0x89 <PT_LOAD#0+0x518>
1000000d0 ldxdw r2, [r1 + 0x30]
1000000d8 lddw r6, -0x6c5e9a281e0922fa
1000000e8 jne r2, r6, +0x85 <PT_LOAD#0+0x518>
1000000f0 ldxdw r2, [r1 + 0x38]
1000000f8 lddw r7, -0x53861431b91e3427
100000108 jne r2, r7, +0x81 <PT_LOAD#0+0x518>
100000110 ldxdw r2, [r1 + 0x40]
100000118 lddw r8, -0x6ec8a4a0127a4be4
100000128 jne r2, r8, +0x7d <PT_LOAD#0+0x518>
100000130 ldxdw r2, [r1 + 0x48]
100000138 lddw r9, -0x56ff00817a0a73c6
100000148 jne r2, r9, +0x79 <PT_LOAD#0+0x518>
100000150 ldxw r2, [r1 + 0xcc]
100000158 jne r2, 0x1, +0x77 <PT_LOAD#0+0x518>
100000160 ldxb r2, [r1 + 0x2912]
100000168 jne r2, 0x1, +0x75 <PT_LOAD#0+0x518>
100000170 ldxdw r2, [r1 + 0x2938]
100000178 jne r2, r6, +0x73 <PT_LOAD#0+0x518>
100000180 ldxdw r2, [r1 + 0x2940]
100000188 jne r2, r7, +0x71 <PT_LOAD#0+0x518>
100000190 ldxdw r2, [r1 + 0x2948]
100000198 jne r2, r8, +0x6f <PT_LOAD#0+0x518>
1000001a0 ldxdw r2, [r1 + 0x2950]
1000001a8 jne r2, r9, +0x6d <PT_LOAD#0+0x518>
1000001b0 ldxw r2, [r1 + 0x29d4]
1000001b8 jne r2, 0x1, +0x6b <PT_LOAD#0+0x518>
1000001c0 ldxb r2, [r1 + 0x5219]
1000001c8 jne r2, 0x1, +0x69 <PT_LOAD#0+0x518>
1000001d0 ldxdw r2, [r1 + 0x7a80]
1000001d8 jne r2, r6, +0x67 <PT_LOAD#0+0x518>
1000001e0 ldxdw r2, [r1 + 0x7a88]
1000001e8 jne r2, r7, +0x65 <PT_LOAD#0+0x518>
1000001f0 ldxdw r2, [r1 + 0x7a90]
1000001f8 jne r2, r8, +0x63 <PT_LOAD#0+0x518>
100000200 ldxdw r2, [r1 + 0x7a98]
100000208 jne r2, r9, +0x61 <PT_LOAD#0+0x518>
100000210 ldxdw r2, [r1 + 0x80]
100000218 ldxdw r3, [r1 + 0x5220]
100000220 jne r2, r3, +0x5e <PT_LOAD#0+0x518>
100000228 ldxdw r2, [r1 + 0x88]
100000230 ldxdw r3, [r1 + 0x5228]
100000238 jne r2, r3, +0x5b <PT_LOAD#0+0x518>
100000240 ldxdw r2, [r1 + 0x90]
100000248 ldxdw r3, [r1 + 0x5230]
100000250 jne r2, r3, +0x58 <PT_LOAD#0+0x518>
100000258 ldxdw r2, [r1 + 0x98]
100000260 ldxdw r3, [r1 + 0x5238]
100000268 jne r2, r3, +0x55 <PT_LOAD#0+0x518>
100000270 ldxdw r2, [r1 - 0x5cf0]
100000278 jle r2, 0x0, +0x55 <PT_LOAD#0+0x528>
100000280 ldxdw r0, [r1 + 0x60]
100000288 ldxdw r3, [r1 + 0x2968]
100000290 jne r0, r3, +0x54 <PT_LOAD#0+0x538>
100000298 ldxdw r0, [r1 + 0x68]
1000002a0 ldxdw r3, [r1 + 0x2970]
1000002a8 jne r0, r3, +0x51 <PT_LOAD#0+0x538>
1000002b0 ldxdw r0, [r1 + 0x70]
1000002b8 ldxdw r3, [r1 + 0x2978]
1000002c0 jne r0, r3, +0x4e <PT_LOAD#0+0x538>
1000002c8 ldxdw r0, [r1 + 0x78]
1000002d0 ldxdw r3, [r1 + 0x2980]
1000002d8 jne r0, r3, +0x4b <PT_LOAD#0+0x538>
1000002e0 ldxdw r3, [r1 + 0xa0]
1000002e8 jlt r3, r2, +0x4b <PT_LOAD#0+0x548>
1000002f0 ldxdw r3, [r1 + 0x29a8]
1000002f8 add64 r3, r2
100000300 jlt r3, r2, +0x4a <PT_LOAD#0+0x558>
100000308 stb [r10 - 0x18], 0x3
100000310 stxdw [r10 - 0x17], r2
100000318 mov64 r4, r1
100000320 add64 r4, 0x7a80
100000328 stxdw [r10 - 0x148], r4
100000330 mov64 r3, r10
100000338 add64 r3, -0x120
100000340 stxdw [r10 - 0x140], r3
100000348 stdw [r10 - 0x138], 0x3
100000350 add64 r3, 0x108
100000358 stxdw [r10 - 0x130], r3
100000360 stdw [r10 - 0x128], 0x9
100000368 add64 r4, -0x7a70
100000370 stxdw [r10 - 0x120], r4
100000378 stdw [r10 - 0x118], 0x1
100000380 stxdw [r10 - 0xf0], r4
100000388 add64 r4, 0x40
100000390 stxdw [r10 - 0xe8], r4
100000398 stdw [r10 - 0xe0], 0xa5
1000003a0 add64 r4, 0x10
1000003a8 stxdw [r10 - 0xd8], r4
1000003b0 add64 r4, -0x30
1000003b8 stxdw [r10 - 0xd0], r4
1000003c0 ldxdw r3, [r1 + 0x2908]
1000003c8 stxdw [r10 - 0xc8], r3
1000003d0 stdw [r10 - 0xc0], 0x100
1000003d8 add64 r4, 0x28e8
1000003e0 stxdw [r10 - 0x110], r4
1000003e8 stdw [r10 - 0x108], 0x1
1000003f0 stxdw [r10 - 0xb8], r4
1000003f8 add64 r4, 0x40
100000400 stxdw [r10 - 0xb0], r4
100000408 stdw [r10 - 0xa8], 0xa5
100000410 add64 r4, 0x10
100000418 stxdw [r10 - 0xa0], r4
100000420 add64 r4, -0x30
100000428 stxdw [r10 - 0x98], r4
100000430 ldxdw r3, [r1 + 0x5210]
100000438 stxdw [r10 - 0x90], r3
100000440 stdw [r10 - 0x88], 0x100
100000448 add64 r4, 0x28e8
100000450 stxdw [r10 - 0x100], r4
100000458 stdw [r10 - 0xf8], 0x100
100000460 stxdw [r10 - 0x80], r4
100000468 add64 r4, 0x40
100000470 stxdw [r10 - 0x78], r4
100000478 stdw [r10 - 0x70], 0x0
100000480 add64 r4, 0x10
100000488 stxdw [r10 - 0x68], r4
100000490 add64 r4, -0x30
100000498 stxdw [r10 - 0x60], r4
1000004a0 ldxdw r3, [r1 + 0x7a70]
1000004a8 stxdw [r10 - 0x58], r3
1000004b0 stdw [r10 - 0x50], 0x1
1000004b8 mov64 r1, r10
1000004c0 add64 r1, -0x148
1000004c8 mov64 r2, r10
1000004d0 add64 r2, -0xf0
1000004d8 mov64 r3, 0x3
1000004e0 mov64 r4, 0x0
1000004e8 mov64 r5, 0x0
1000004f0 call -0x5dd4637b
1000004f8 mov64 r0, 0x0
100000500 exit
100000508 mov64 r0, 0x3
100000510 exit
100000518 mov64 r0, 0x1
100000520 exit
100000528 mov64 r0, 0x1770
100000530 exit
100000538 mov64 r0, 0x1771
100000540 exit
100000548 mov64 r0, 0x4
100000550 exit
100000558 mov64 r0, 0x2
100000560 exit
