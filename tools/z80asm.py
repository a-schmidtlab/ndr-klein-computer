#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""A small two-pass Z80 assembler (subset of Microsoft M80 syntax), enough for the programs in this repository
and for historical NKC sources.

    python3 tools/z80asm.py program.mac -o program.bin          assemble
    python3 tools/z80asm.py program.mac --compare original.bin  assemble and compare byte by byte with a ROM image
    python3 tools/z80asm.py program.mac --list                  print address, bytes and source line

How it works: a label may be used before it is defined ("jr nz,later"). So the source is read more than once. In the first
passes unknown labels count as 0 and only the addresses are collected; when no address changes any more, the final pass
produces the bytes and complains about everything that is still unknown.
The encoding follows the structure of the Z80 instruction set: most opcodes are a base value plus a register number
times 8 or 16. See the Z80 CPU User Manual (Zilog UM0080), chapter "Z80 Instruction Description".
"""
import argparse
import re
import sys

# The position in each list is the number that goes into the opcode.
REG8 = "b c d e h l (hl) a".split()
REG16 = "bc de hl sp".split()
REG16_STACK = "bc de hl af".split()
CONDITION = "nz z nc c po pe p m".split()
ARITHMETIC = "add adc sub sbc and xor or cp".split()
SHIFT = "rlc rrc rl rr sla sra sll srl".split()
BIT = ["bit", "res", "set"]
INTERRUPT_MODE = {0: 0x46, 1: 0x56, 2: 0x5E}

NO_OPERAND = {
    "nop": [0x00], "rlca": [0x07], "rrca": [0x0F], "rla": [0x17], "rra": [0x1F], "daa": [0x27], "cpl": [0x2F],
    "scf": [0x37], "ccf": [0x3F], "halt": [0x76], "exx": [0xD9], "di": [0xF3], "ei": [0xFB],
    "neg": [0xED, 0x44], "retn": [0xED, 0x45], "reti": [0xED, 0x4D], "rrd": [0xED, 0x67], "rld": [0xED, 0x6F],
    "ldi": [0xED, 0xA0], "cpi": [0xED, 0xA1], "ini": [0xED, 0xA2], "outi": [0xED, 0xA3],
    "ldd": [0xED, 0xA8], "cpd": [0xED, 0xA9], "ind": [0xED, 0xAA], "outd": [0xED, 0xAB],
    "ldir": [0xED, 0xB0], "cpir": [0xED, 0xB1], "inir": [0xED, 0xB2], "otir": [0xED, 0xB3],
    "lddr": [0xED, 0xB8], "cpdr": [0xED, 0xB9], "indr": [0xED, 0xBA], "otdr": [0xED, 0xBB],
}
IGNORED = {".z80", "aseg", "cseg", "title", "page", "subttl", "name", "public", "global", "entry", ".list", ".xlist"}
OPERATOR = {"and": "&", "or": "|", "xor": "^", "not": "~", "mod": "%", "shl": "<<", "shr": ">>"}
LABEL = re.compile(r"([A-Za-z.?$@_][\w.?$@]*)::?\s*(.*)")


class AsmError(Exception):
    pass


# --- Reading the source text ----------------------------------------------------------------------------------------
def scan(text):
    """Yields (index, character, inside a string?). The apostrophe in AF' does not start a string."""
    quote = None
    for i, ch in enumerate(text):
        inside = quote is not None
        if inside:
            if ch == quote:
                quote = None
        elif ch in "'\"" and not re.search(r"(?i)\baf$", text[:i]):
            quote, inside = ch, True
        yield i, ch, inside


def without_comment(line):
    for i, ch, inside in scan(line):
        if ch == ";" and not inside:
            return line[:i]
    return line


def split_operands(text):
    parts, start, depth = [], 0, 0
    for i, ch, inside in scan(text):
        if inside:
            continue
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    if text[start:].strip():
        parts.append(text[start:].strip())
    return parts


def is_address(operand):
    """(label) or (1234h), but not a register in brackets."""
    return operand.startswith("(") and operand.endswith(")") and operand not in ("(hl)", "(bc)", "(de)", "(sp)", "(c)")


# --- The assembler --------------------------------------------------------------------------------------------------
class Assembler:
    def __init__(self):
        self.symbols = {}
        self.pc = 0                 # address of the instruction being assembled
        self.final = False          # final pass: unknown labels are errors now
        self.errors = []

    # Expressions ----------------------------------------------------------------------------------------------------
    def value(self, expression):
        def string(match):          # 'A' is 65, 'AB' is 65 * 256 + 66
            number = 0
            for ch in match[0][1:-1]:
                number = number << 8 | ord(ch)
            return f" {number} "

        def token(match):
            t = match[0].lower()
            if t == "$":
                return str(self.pc)
            if t in OPERATOR:
                return OPERATOR[t]
            if t in ("high", "low"):
                return t + "@"
            if t[0].isdigit():
                base = {"h": 16, "b": 2, "d": 10}.get(t[-1])
                return str(int(t[:-1], base) if base else int(t))
            if t in self.symbols:
                return f"({self.symbols[t]})"
            if self.final:
                raise AsmError("unknown symbol " + t)
            return "(0)"

        text = re.sub(r"'[^']*'|\"[^\"]*\"", string, expression)
        text = re.sub(r"\$|[A-Za-z0-9_.?@]+", token, text).replace("/", "//")
        text = re.sub(r"high@\s*(\([^()]*\)|\d+)", r"((\1>>8)&255)", text)
        text = re.sub(r"low@\s*(\([^()]*\)|\d+)", r"(\1&255)", text)
        if not re.fullmatch(r"[\d\s()+\-*/%&|^~<>]+", text):    # only numbers and operators may reach eval
            raise AsmError("cannot read expression " + expression)
        return eval(text)

    def byte(self, expression):
        v = self.value(expression)
        if self.final and not -256 < v < 256:
            raise AsmError("does not fit into a byte: " + expression)
        return v & 255

    def word(self, expression):     # the Z80 is little-endian: low byte first
        v = self.value(expression) & 0xFFFF
        return [v & 255, v >> 8]

    def distance(self, expression):
        d = self.value(expression) - self.pc - 2
        if self.final and not -128 <= d < 128:
            raise AsmError("relative jump too far: " + expression)
        return d & 255

    # Instructions ---------------------------------------------------------------------------------------------------
    def instruction(self, name, raw):
        """Returns the bytes of one instruction. raw: operands as written, for expressions."""
        ops = [re.sub(r"\s+", "", x.lower()) if not re.search("['\"]", x) or x.lower() == "af'" else x for x in raw]
        if name in NO_OPERAND and not ops:
            return NO_OPERAND[name]

        # IX and IY are encoded as HL with a prefix byte; (ix+5) becomes (hl) plus a displacement byte.
        prefix, displacement = [], []
        for i, x in enumerate(ops):
            m = re.fullmatch(r"\((ix|iy)([+-].*)?\)", x)
            if m:
                displacement = [self.byte("0" + (m[2] or "+0"))]
                ops[i] = "(hl)"
            if m or x in ("ix", "iy"):
                prefix = [0xDD if "ix" in x[:3] else 0xFD]
                ops[i] = "(hl)" if m else "hl"
        a = ops[0] if ops else None
        b = ops[1] if len(ops) > 1 else None

        def code(opcode, *rest):
            return prefix + [opcode] + displacement + list(rest)

        if name == "ld":
            return self.load(a, b, raw, prefix, code)
        if name in ("push", "pop"):
            return prefix + [(0xC5 if name == "push" else 0xC1) + 16 * REG16_STACK.index(a)]
        if name in ("inc", "dec"):
            down = name == "dec"
            if a in REG16:
                return prefix + [(0x0B if down else 0x03) + 16 * REG16.index(a)]
            return code((0x05 if down else 0x04) + 8 * REG8.index(a))
        if name in ARITHMETIC:
            if a == "hl" and b in REG16:
                r = 16 * REG16.index(b)
                return prefix + ([0x09 + r] if name == "add" else [0xED, (0x4A if name == "adc" else 0x42) + r])
            operand, text = (b, raw[1]) if len(ops) == 2 else (a, raw[0])
            n = 8 * ARITHMETIC.index(name)
            return code(0x80 + n + REG8.index(operand)) if operand in REG8 else [0xC6 + n, self.byte(text)]
        if name in SHIFT:
            return prefix + [0xCB] + displacement + [8 * SHIFT.index(name) + REG8.index(a)]
        if name in BIT:
            return prefix + [0xCB] + displacement + [0x40 * (1 + BIT.index(name)) + 8 * self.value(raw[0]) + REG8.index(b)]
        if name == "jp":
            if a == "(hl)":
                return prefix + [0xE9]
            return [0xC3] + self.word(raw[0]) if b is None else [0xC2 + 8 * CONDITION.index(a)] + self.word(raw[1])
        if name == "call":
            return [0xCD] + self.word(raw[0]) if b is None else [0xC4 + 8 * CONDITION.index(a)] + self.word(raw[1])
        if name == "jr":
            return [0x18, self.distance(raw[0])] if b is None else [0x20 + 8 * CONDITION.index(a), self.distance(raw[1])]
        if name == "djnz":
            return [0x10, self.distance(raw[0])]
        if name == "ret":
            return [0xC9] if not ops else [0xC0 + 8 * CONDITION.index(a)]
        if name == "rst":
            return [0xC7 + self.value(raw[0])]
        if name == "im":
            return [0xED, INTERRUPT_MODE[self.value(raw[0])]]
        if name == "ex":
            return {"de": [0xEB], "af": [0x08], "(sp)": prefix + [0xE3]}[a]
        if name == "in":
            return [0xED, 0x40 + 8 * REG8.index(a)] if b == "(c)" else [0xDB, self.byte(raw[1])]
        if name == "out":
            return [0xED, 0x41 + 8 * REG8.index(b)] if a == "(c)" else [0xD3, self.byte(raw[0])]
        raise AsmError(f"unknown instruction {name} {', '.join(raw)}")

    def load(self, a, b, raw, prefix, code):
        """LD has by far the most forms."""
        if a == "a" and b in ("i", "r"):
            return [0xED, 0x57 if b == "i" else 0x5F]
        if b == "a" and a in ("i", "r"):
            return [0xED, 0x47 if a == "i" else 0x4F]
        if a in REG8 and b in REG8 and not a == b == "(hl)":
            return code(0x40 + 8 * REG8.index(a) + REG8.index(b))
        if a == "a" and b in ("(bc)", "(de)"):
            return [0x0A if b == "(bc)" else 0x1A]
        if b == "a" and a in ("(bc)", "(de)"):
            return [0x02 if a == "(bc)" else 0x12]
        if a == "sp" and b == "hl":
            return code(0xF9)
        if a == "a" and is_address(b):
            return [0x3A] + self.word(raw[1])
        if b == "a" and is_address(a):
            return [0x32] + self.word(raw[0])
        if a in REG16 and is_address(b):
            return prefix + ([0x2A] if a == "hl" else [0xED, 0x4B + 16 * REG16.index(a)]) + self.word(raw[1])
        if b in REG16 and is_address(a):
            return prefix + ([0x22] if b == "hl" else [0xED, 0x43 + 16 * REG16.index(b)]) + self.word(raw[0])
        if a in REG16:
            return prefix + [0x01 + 16 * REG16.index(a)] + self.word(raw[1])
        if a in REG8:
            return code(0x06 + 8 * REG8.index(a), self.byte(raw[1]))
        raise AsmError(f"unknown form of ld: {', '.join(raw)}")

    def data(self, operands):       # db 'text',13,10
        result = []
        for x in operands:
            if re.fullmatch(r"'[^']*'|\"[^\"]*\"", x) and len(x) > 3:
                result += [ord(ch) & 255 for ch in x[1:-1]]
            else:
                result.append(self.byte(x))
        return result

    # One pass over the source ---------------------------------------------------------------------------------------
    def line(self, text):
        """Returns the bytes of one line, None after END."""
        m = re.match(r"(?i)([\w.?$@]+)\s+(equ|aset|defl)\s+(.*)", text)
        if m:
            self.symbols[m[1].lower()] = self.value(m[3])
            return []
        while m := LABEL.match(text):
            self.symbols[m[1].lower()] = self.pc
            text = m[2]
        if not text:
            return []
        parts = text.split(None, 1)
        name, operands = parts[0].lower(), split_operands(parts[1]) if len(parts) > 1 else []
        if name in IGNORED:
            return []
        if name == "end":
            return None
        if name == "org":
            self.pc = self.value(operands[0])
            return []
        if name in ("defs", "ds"):
            self.pc += self.value(operands[0])
            return []
        if name in ("defb", "db", "defm"):
            return self.data(operands)
        if name in ("defw", "dw"):
            return sum((self.word(x) for x in operands), [])
        return self.instruction(name, operands)

    def one_pass(self, lines, final=False):
        self.final, self.pc = final, 0
        memory, before = {}, dict(self.symbols)
        for number, source in enumerate(lines, 1):
            try:
                code = self.line(without_comment(source).strip())
            except (AsmError, ValueError, KeyError, IndexError, SyntaxError) as e:
                if final:
                    self.errors.append((number, source.strip(), str(e) or type(e).__name__))
                continue
            if code is None:
                break
            for i, v in enumerate(code):
                memory[self.pc + i] = (v, number)
            self.pc += len(code)
        return memory, before == self.symbols

    def assemble(self, lines):
        """Returns {address: (byte, line number)}."""
        for _ in range(8):
            _, stable = self.one_pass(lines)
            if stable:
                break
        return self.one_pass(lines, final=True)[0]


def compare(memory, original, lines):
    """Prints the differences and returns how many there are."""
    different = [a for a in sorted(memory) if a < len(original) and original[a] != memory[a][0]]
    unused = [a for a in range(len(original)) if a not in memory and original[a] not in (0, 255)]
    print(f"compared with {len(original)} bytes: {len(different)} different, {len(unused)} bytes not covered by the source")
    for a in different[:20]:
        v, number = memory[a]
        print(f"  {a:04X}h: original {original[a]:02X}, assembled {v:02X}, line {number}: {lines[number - 1].strip()[:60]}")
    return len(different)


def main():
    p = argparse.ArgumentParser(description="Small Z80 assembler (subset of M80 syntax)")
    p.add_argument("source")
    p.add_argument("-o", "--output", help="binary file, starts at address 0, gaps filled with FFh")
    p.add_argument("-c", "--compare", metavar="ROM", help="compare with this binary file")
    p.add_argument("-l", "--list", action="store_true", help="print address, bytes and source")
    o = p.parse_args()
    with open(o.source, encoding="latin-1") as f:
        lines = f.read().split("\x1a")[0].splitlines()          # 1Ah marks the end of a text file under CP/M
    assembler = Assembler()
    memory = {a: v for a, v in assembler.assemble(lines).items() if a < 0x8000}     # code for the ROM; the RAM starts above
    if o.list:
        by_line = {}
        for a in sorted(memory):
            by_line.setdefault(memory[a][1], []).append(a)
        for number, source in enumerate(lines, 1):
            at = by_line.get(number, [])
            print(f"{f'{at[0]:04X}' if at else '    '}  {' '.join(f'{memory[a][0]:02X}' for a in at[:4]):12}{'+' if len(at) > 4 else ' '} {source}")
    for number, source, message in assembler.errors[:15]:
        print(f"{o.source}:{number}: {message}\n    {source}", file=sys.stderr)
    print(f"{len(memory)} bytes, {len(assembler.errors)} errors")
    if o.output and not assembler.errors:
        with open(o.output, "wb") as f:
            f.write(bytes(memory.get(i, (255,))[0] for i in range(max(memory) + 1)))
    differences = 0
    if o.compare:
        with open(o.compare, "rb") as f:
            differences = compare(memory, f.read(), lines)
    return 1 if assembler.errors or differences else 0


if __name__ == "__main__":
    sys.exit(main())
