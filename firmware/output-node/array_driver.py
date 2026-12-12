"""Feather control loop. Keep this module compatible with CircuitPython."""

# A write is [sequence, ASCII opcode]. Reply [sequence, status, edge times...].
# Edge times are little-endian uint16 milliseconds relative to the command.
PATTERNS = {
    ord("1"): (1,),
    ord("2"): (2,),
    ord("3"): (3,),
    ord("F"): (1, 2, 3),
    ord("R"): (3, 2, 1),
}
ARM = ord("A")
STOP = ord("X")
OK, LOCKED, BUSY, INVALID, ABORT = range(5)


class Array:
    def __init__(self, pins):
        self.pins = pins
        self.reset()

    def off(self):
        for pin in self.pins:
            pin.value = False

    def reset(self):
        self.off()
        self.sequence = None
        self.sites = ()
        self.armed = False
        self.arm_request = None
        self.released = False
        self.cooldown = 0
        self.edges = bytearray()

    def cancel(self):
        seq = self.sequence if self.sites else self.arm_request
        self.reset()
        if seq is not None:
            return bytes((seq, ABORT))

    def command(self, now, packet):
        if len(packet) != 2:
            return bytes((0, INVALID))
        seq, op = packet
        if op == STOP:
            self.reset()
            return bytes((seq, OK))
        if self.sites or self.arm_request is not None or now < self.cooldown:
            return bytes((seq, BUSY))
        if op == ARM:
            self.reset()
            self.arm_request = seq
            self.deadline = now + 20000
            return None
        if op not in PATTERNS:
            return bytes((seq, INVALID))
        if not self.armed or now >= self.deadline:
            return bytes((seq, LOCKED))
        if seq == self.sequence:
            return bytes((seq, INVALID))
        self.sequence = seq
        self.deadline = now + 60000
        self.sites = PATTERNS[op]
        self.start = now
        self.edges = bytearray()
        return self.tick(now, False)

    def tick(self, now, pressed):
        if self.arm_request is not None:
            if now >= self.deadline:
                return self.cancel()
            if not pressed:
                self.released = True
            elif self.released:
                self.release_after = now + 50
                self.released = False
                self.armed = True
            if self.armed and not pressed and now >= self.release_after:
                self.deadline = now + 60000
                seq = self.arm_request
                self.arm_request = None
                return bytes((seq, OK))
            return None
        if self.armed and (pressed or now >= self.deadline):
            return self.cancel()
        if not self.sites:
            return None
        edge = len(self.edges) // 2
        elapsed = now - self.start
        due = 100 * (edge // 2) + 80 * (edge % 2)
        if elapsed < due:
            return None
        # Never try to catch up by firing several overdue pulses at once.
        if elapsed > due + 10:
            return self.cancel()
        if edge % 2:
            self.off()
        else:
            self.pins[self.sites[edge // 2] - 1].value = True
        self.edges.append(elapsed & 255)
        self.edges.append(elapsed >> 8)
        if edge + 1 == 2 * len(self.sites):
            self.sites = ()
            self.cooldown = now + 500
            return bytes((self.sequence, OK)) + bytes(self.edges)
        return None
