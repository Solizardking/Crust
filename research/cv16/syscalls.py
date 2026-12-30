"""The syscalls that the CV-16 interpreter runs. The rules come from Agave 4.5.2, and this file copies no code from it.

A program names a syscall by the hash of its name. ``RUN`` holds the ones that work here, and ``invoke.py`` adds program
addresses and calls between programs to it. Every other one is refused before the program starts. A syscall that fails raises Fault, and the program stops with the error that Agave
gives. Log messages are checked and paid for, but nobody keeps them.
"""
import hashlib
import struct

from research.cv14.m1.bank import Unsupported

U32, U64 = (1 << 32) - 1, (1 << 64) - 1
BASE, MEMORY, PER_UNIT, HASH = 100, 10, 250, 85     # units: most syscalls, the least for memory, its bytes for one unit, SHA-256
PIECES, LONGEST = 20_000, (1 << 63) - 1             # the most pieces for SHA-256, and the most bytes of one range
FAILED, EXCEEDED = "ProgramFailedToComplete", "ComputationalBudgetExceeded"
# Every name that Agave 4.5.2 can register, whichever features are on.
NAMES = """abort sol_panic_ sol_log_ sol_log_64_ sol_log_pubkey sol_log_compute_units_ sol_log_data
sol_create_program_address sol_try_find_program_address sol_sha256 sol_keccak256 sol_blake3 sol_sha512 sol_poseidon
sol_secp256k1_recover sol_curve_validate_point sol_curve_group_op sol_curve_multiscalar_mul sol_curve_decompress
sol_curve_pairing_map sol_alt_bn128_group_op sol_alt_bn128_compression sol_big_mod_exp sol_get_clock_sysvar
sol_get_epoch_schedule_sysvar sol_get_fees_sysvar sol_get_rent_sysvar sol_get_last_restart_slot
sol_get_epoch_rewards_sysvar sol_get_sysvar sol_get_epoch_stake sol_memcpy_ sol_memmove_ sol_memset_ sol_memcmp_
sol_get_processed_sibling_instruction sol_get_stack_height sol_set_return_data sol_get_return_data
sol_invoke_signed_c sol_invoke_signed_rust sol_invoke_signed_v2 sol_alloc_free_ sol_remaining_compute_units""".split()


def identifier(name):
    """The 32-bit MurmurHash3 of a name, with seed 0."""
    data, total = name.encode(), 0

    def mix(word):
        word = word * 0xCC9E2D51 & U32
        return (word << 15 | word >> 17) * 0x1B873593 & U32
    whole = len(data) & ~3
    for at in range(0, whole, 4):
        total ^= mix(int.from_bytes(data[at:at + 4], "little"))
        total = ((total << 13 | total >> 19) & U32) * 5 + 0xE6546B64 & U32
    total ^= mix(int.from_bytes(data[whole:], "little")) ^ len(data)
    for shift, factor in ((16, 0x85EBCA6B), (13, 0xC2B2AE35)):
        total = (total ^ total >> shift) * factor & U32
    return total ^ total >> 16


class Fault(Unsupported):
    """The program stopped with an error that Agave also gives.

    ``units`` is what the instruction used, if a syscall failed. Without it, the fault costs every unit that the
    transaction had left.
    """

    def __init__(self, error, why):
        super().__init__(why)
        self.error, self.units = error, None


class Machine:
    """What a syscall can use: its arguments, the memory of the program, the units that are left, and who runs it."""

    def __init__(self, get, find, left, frame=None):
        self.get, self.find, self.left, self.frame = get, find, left, frame

    @staticmethod
    def failed(why):
        return Fault(FAILED, why)

    def pay(self, units):
        if units > self.left:
            self.left = 0
            raise Fault(EXCEEDED, "a syscall that costs more units than are left")
        self.left -= units

    def place(self, at, size, store=False, aligned=1):
        """Where these bytes are. An empty range is always fine, wherever it points."""
        if not size:
            return bytearray(), 0
        if size > LONGEST:
            raise Fault(FAILED, "a range that is too long")
        found = self.find(at, size, store)
        if at % aligned:
            raise Fault(FAILED, f"an address that is not a multiple of {aligned}")
        return found

    def read(self, at, size, aligned=1):
        memory, start = self.place(at, size, aligned=aligned)
        return bytes(memory[start:start + size])

    def write(self, at, value, aligned=1):
        memory, start = self.place(at, len(value), store=True, aligned=aligned)
        memory[start:start + len(value)] = value

    def ranges(self, at, count):
        """A list of (address, length) in memory."""
        return list(struct.iter_unpack("<QQ", self.read(at, 16 * count, aligned=8)))


def copy(m, overlap):
    to, start, size = m.get(1), m.get(2), m.get(3)
    m.pay(max(MEMORY, size // PER_UNIT))
    if not overlap and abs(to - start) < size:
        raise Fault(FAILED, "sol_memcpy_ between ranges that overlap")
    m.place(to, size, store=True)           # first: it decides the error if both ranges are wrong
    m.write(to, m.read(start, size))


def fill(m):
    to, value, size = m.get(1), m.get(2), m.get(3)
    m.pay(max(MEMORY, size // PER_UNIT))
    m.place(to, size, store=True)           # before the bytes are made: size can be any number
    m.write(to, bytes([value & 255]) * size)


def compare(m):
    left, right, size, result = m.get(1), m.get(2), m.get(3), m.get(4)
    m.pay(max(MEMORY, size // PER_UNIT))
    a, b = m.read(left, size), m.read(right, size)
    m.write(result, struct.pack("<i", next((x - y for x, y in zip(a, b) if x != y), 0)), aligned=4)


def log(m):
    size = m.get(2)
    m.pay(max(BASE, size))
    try:
        m.read(m.get(1), size).decode()
    except UnicodeDecodeError:
        raise Fault(FAILED, "a message that is not UTF-8") from None


def log_numbers(m):
    m.pay(BASE)
    for n in range(1, 6):
        m.get(n)


def log_address(m):
    m.pay(BASE)
    m.read(m.get(1), 32)


def log_data(m):
    m.pay(BASE)
    parts = m.ranges(m.get(1), m.get(2))
    m.pay(BASE * len(parts))
    m.pay(sum(size for _, size in parts))
    for at, size in parts:
        m.read(at, size)


def sha256(m):
    count, result, total = m.get(2), m.get(3), hashlib.sha256()
    if count > PIECES:
        raise Fault(FAILED, "too many pieces")
    m.pay(HASH)
    m.place(result, 32, store=True)
    for at, size in m.ranges(m.get(1), count):
        data = m.read(at, size)
        m.pay(max(MEMORY, size // 2))
        total.update(data)
    m.write(result, total.digest())


def height(m):
    m.pay(BASE)
    return m.frame.height if m.frame else 1


def remaining(m):
    m.pay(BASE)
    return m.left


RUN = {identifier(name): run for name, run in {
    "sol_memcpy_": lambda m: copy(m, False), "sol_memmove_": lambda m: copy(m, True), "sol_memset_": fill, "sol_memcmp_": compare,
    "sol_log_": log, "sol_log_64_": log_numbers, "sol_log_pubkey": log_address, "sol_log_compute_units_": lambda m: m.pay(BASE),
    "sol_log_data": log_data, "sol_sha256": sha256, "sol_get_stack_height": height, "sol_remaining_compute_units": remaining}.items()}
