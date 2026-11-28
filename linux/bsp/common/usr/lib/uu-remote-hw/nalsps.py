#!/usr/bin/env python3
"""Insert access-unit delimiters and repeat SPS/PPS before every IDR.

The hardware encoder emits one SPS/PPS for the whole stream, while libx264 was
invoked with aud=1:repeat-headers=1.  A client that joins later, or that misses
the first packets, never sees the parameter sets and keeps asking for a
keyframe, so the desktop stays on the "transferring" placeholder.

Every NAL keeps its original start code; the filter only inserts. Rewriting the
bytes (normalising 00 00 00 01 to 00 00 01, trimming trailing zeros) corrupted
large slices, which is how the first attempt produced a garbage picture.
"""
import os
import select
import sys

AUD, SPS, PPS, IDR, SLICE = 9, 7, 8, 5, 1
SC3 = b'\x00\x00\x01'
SC4 = b'\x00\x00\x00\x01'


def take_nal(buf):
    """Split the first NAL off buf, preserving its start code.

    Returns (start_code, payload, rest) or (None, None, buf) when the buffer
    does not yet hold a complete NAL.
    """
    if buf.startswith(SC4):
        sc = SC4
    elif buf.startswith(SC3):
        sc = SC3
    else:
        i = buf.find(SC3)
        if i < 0:
            return None, None, buf
        buf = buf[i:]
        sc = SC4 if buf.startswith(SC4) else SC3

    body = buf[len(sc):]
    j = body.find(SC3)
    if j < 0:
        return None, None, buf
    # 00 00 00 01 opens the next NAL; the extra zero belongs to it
    end = j - 1 if (j > 0 and body[j - 1] == 0) else j
    payload = body[:end]
    rest = body[end:]
    return sc, payload, rest


class Filter:
    def __init__(self):
        self.sps = None
        self.pps = None
        self.au = []          # list of (start_code, payload)
        self.buf = b''
        self.out = sys.stdout.buffer
        self.count = 0
        self.bytes_out = 0

    @staticmethod
    def nal_type(payload):
        return (payload[0] & 0x1f) if payload else -1

    def emit(self, sc, payload):
        self.out.write(sc)
        self.out.write(payload)

    def flush_au(self):
        if not self.au:
            return
        types = [self.nal_type(p) for _, p in self.au]
        if types[0] != AUD:
            self.emit(SC3, b'\x09\xf0')
        if IDR in types and SPS not in types and self.sps is not None:
            self.emit(SC3, self.sps)
            self.emit(SC3, self.pps)
        for sc, payload in self.au:
            self.emit(sc, payload)
        self.out.flush()
        self.count += 1
        self.bytes_out += sum(len(p) for _, p in self.au)
        try:
            with open('/tmp/nalsps-stats.log', 'a') as fh:
                fh.write(f'au#{self.count} bytes={self.bytes_out} nals={len(self.au)}\n')
        except OSError:
            pass
        self.au = []

    def feed(self, chunk):
        self.buf += chunk
        while True:
            sc, payload, rest = take_nal(self.buf)
            if sc is None:
                if len(self.buf) > (8 << 20):
                    self.buf = self.buf[-(1 << 20):]
                return
            self.buf = rest
            if not payload:
                continue
            t = self.nal_type(payload)
            if t == SPS:
                self.sps = payload
            elif t == PPS:
                self.pps = payload
            if t == AUD:
                self.flush_au()
                self.au = [(sc, payload)]
            elif t in (SLICE, IDR):
                self.au.append((sc, payload))
                self.flush_au()
            else:
                self.au.append((sc, payload))

    def flush_partial(self):
        """Emit whatever is buffered as a final NAL (the caller may go quiet)."""
        if not self.buf:
            return
        sc = SC4 if self.buf.startswith(SC4) else SC3
        body = self.buf[len(sc):] if self.buf.startswith(sc) else self.buf
        self.buf = b''
        if not body:
            return
        t = self.nal_type(body)
        if t == SPS:
            self.sps = body
        elif t == PPS:
            self.pps = body
        self.au.append((sc, body))
        self.flush_au()

    def finish(self):
        self.flush_partial()


def main():
    f = Filter()
    fd = sys.stdin.fileno()
    try:
        while True:
            ready, _, _ = select.select([fd], [], [], 0.08)
            if not ready:
                # IDLE_FLUSH_DISABLED: flushing a half-received NAL corrupts the
                # slice on the wire, so simply wait for more data instead.
                continue
            data = os.read(fd, 65536)
            if not data:
                break
            f.feed(data)
        f.finish()
    except BrokenPipeError:
        pass


if __name__ == '__main__':
    main()
