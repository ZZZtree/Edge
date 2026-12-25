import os, struct, fcntl, glob

print("video", glob.glob("/dev/video*"), "heaps", glob.glob("/dev/dma_heap/*"))
# Linux DRM_IOCTL_MODE_CREATE_DUMB and DRM_IOCTL_PRIME_HANDLE_TO_FD
try:
    fd = os.open("/dev/dri/card0", os.O_RDWR)
    b = bytearray(struct.pack("=6IQ", 300, 400, 32, 0, 0, 0, 0))
    fcntl.ioctl(fd, 0xC02064B2, b)
    h = struct.unpack("=6IQ", b)[4]
    print("dumb buffer created", h)
    a = bytearray(struct.pack("=IIi", h, os.O_CLOEXEC | os.O_RDWR, 0))
    fcntl.ioctl(fd, 0xC00C642D, a)
    print("export", os.readlink("/proc/self/fd/" + str(struct.unpack("=IIi", a)[2])))
    import mmap, socket, array

    pitch, length = struct.unpack("=6IQ", b)[5:]
    buf = struct.unpack("=IIi", a)[2]

    def sync(f, flags):
        fcntl.ioctl(f, 0x40086200, struct.pack("Q", flags))

    def transfer(f, write):
        mm = mmap.mmap(f, length)
        sync(f, 2 if write else 1)
        for i in range(300):
            start = i * pitch
            line = src[i * 1600 : (i + 1) * 1600]
            if write:
                mm[start : start + 1600] = line
            else:
                assert mm[start : start + 1600] == line
        sync(f, 6 if write else 5)
        mm.close()

    src = open("cam0.bin", "rb").read()[360000:]
    transfer(buf, True)
    left, right = socket.socketpair()
    pid = os.fork()
    if pid == 0:
        left.close()
        os.close(buf)
        os.close(fd)
        msg, fds, *_ = socket.recv_fds(right, 1, 1)
        transfer(fds[0], False)
        os._exit(0)
    right.close()
    socket.send_fds(left, [b"x"], [buf])
    assert os.waitpid(pid, 0)[1] == 0
    print("DMA-BUF verified", len(src))
except OSError as e:
    print(e)
    raise
