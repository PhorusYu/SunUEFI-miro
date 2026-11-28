#!/usr/bin/env python3
"""Forward capture frames into the encoder, copying almost nothing.

The host sends frames only when the screen changes and needs two access units
before it emits anything, so a static desktop must keep producing frames; but it
also consumes at its own pace, so frames must never queue. Both matter, and an
18 MB frame copied thirty times a second costs more CPU than the encoder itself.

The fast path is splice(2): bytes move from the host's pipe into the encoder's
stdin inside the kernel. Only every REFRESH_EVERY-th frame is read into memory,
where it serves as the picture to repeat while the caller is silent — at most a
few hundred milliseconds stale, which on a static desktop is indistinguishable.

The input is non-blocking, so "nothing to read right now" (EAGAIN) is distinct
from end of input (0/EOF); the idle repeat only runs on the former.

Usage: frame_relay.py WIDTH HEIGHT FPS
"""
import os
import select
import sys
import time

REFRESH_EVERY = 15          # frames kept in memory for idle repeats: ~2 per second


def write_all(fd, view):
    """Write the whole view; return False when the reader closed the pipe."""
    while view:
        try:
            view = view[os.write(fd, view):]
        except BrokenPipeError:
            return False
    return True


class Relay:
    def __init__(self, width, height, fps):
        self.frame_size = width * height * 4
        self.period = 1.0 / (fps if fps > 0 else 30)
        self.src = sys.stdin.fileno()
        self.dst = sys.stdout.fileno()
        os.set_blocking(self.src, False)
        self.splice_ok = hasattr(os, 'splice')

        self.cached = None
        self.index = 0
        self.in_frame = 0
        self.capture = None
        self.last_data_at = time.monotonic()
        self.next_at = time.monotonic()
        # keep the very first frame: a static desktop may deliver only a handful,
        # and the idle repeat needs a picture as early as possible
        self.begin_frame()

    def begin_frame(self):
        if self.capture is not None:
            self.cached = bytes(self.capture)
        self.capture = bytearray() if self.index % REFRESH_EVERY == 0 else None

    def transfer(self, want):
        """Move up to want bytes to the encoder.

        Returns (moved, eof). Data is only returned through self.capture when
        that frame is the one being kept in memory.
        """
        limit = min(want, 1 << 22)

        if self.capture is not None or not self.splice_ok:
            try:
                data = os.read(self.src, limit)
            except BlockingIOError:
                return 0, False
            if not data:
                return 0, True
            if self.capture is not None:
                self.capture += data
            if not write_all(self.dst, memoryview(data)):
                return 0, True
            return len(data), False

        try:
            moved = os.splice(self.src, self.dst, limit)
        except BlockingIOError:
            return 0, False
        except BrokenPipeError:
            # The encoder is gone; treat it as end of input instead of a traceback.
            return 0, True
        if moved == 0:
            return 0, True
        return moved, False

    def run(self):
        while True:
            want = self.frame_size - self.in_frame
            moved, eof = self.transfer(want)
            if eof:
                return
            if not moved:
                if not select.select([self.src], [], [], 0.004)[0]:
                    self.repeat_if_idle()
                continue

            self.in_frame += moved
            self.last_data_at = time.monotonic()
            if self.in_frame >= self.frame_size:
                self.index += 1
                self.in_frame = 0
                self.begin_frame()

    def repeat_if_idle(self):
        now = time.monotonic()
        if (self.cached is not None and now - self.last_data_at >= 2 * self.period
                and now >= self.next_at):
            try:
                write_all(self.dst, memoryview(self.cached))
            except (BlockingIOError, BrokenPipeError):
                return
            self.next_at = now + self.period


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('usage: frame_relay.py WIDTH HEIGHT FPS')
    Relay(*[int(x) for x in sys.argv[1:4]]).run()
