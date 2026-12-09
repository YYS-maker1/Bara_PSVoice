"""dmpinfo.py — 读 Windows minidump 的异常点与模块表（只服务本项目的排错）。

用法: python dmpinfo.py "C:\\Users\\...\\Bara_re.exe.24524.dmp"
"""
import struct
import sys


def main():
    path = sys.argv[1]
    d = open(path, "rb").read()
    sig, ver, nstreams, dirrva = struct.unpack_from("<IIII", d, 0)
    if sig != 0x504D444D:
        print("不是 minidump")
        return 1
    streams = {}
    for i in range(nstreams):
        t, size, rva = struct.unpack_from("<III", d, dirrva + i * 12)
        streams.setdefault(t, (size, rva))

    # 6 = ExceptionStream
    if 6 in streams:
        size, rva = streams[6]
        tid, _ = struct.unpack_from("<II", d, rva)
        (code, flags, rec_ptr, addr, nparam, _unused) = struct.unpack_from(
            "<IIQQII", d, rva + 8)
        params = struct.unpack_from("<15Q", d, rva + 8 + 32)
        print("线程 ID : %d" % tid)
        print("异常代码: 0x%08X" % code)
        print("异常地址: 0x%016X" % addr)
        print("参数     : %s" % [hex(p) for p in params[:min(nparam, 8)]])
        # ThreadContext: 紧跟在 ExceptionRecord 之后
        ctx_size, ctx_rva = struct.unpack_from("<II", d, rva + 8 + 152)
        # x86 CONTEXT: Eip 在 0xB8, Esp 0xC4, Ebp 0xB4
        eip, ebp, esp = struct.unpack_from("<III", d, ctx_rva + 0xB8 - 4 + 0) if False else (0, 0, 0)
        eip = struct.unpack_from("<I", d, ctx_rva + 0xB8)[0]
        ebp = struct.unpack_from("<I", d, ctx_rva + 0xB4)[0]
        esp = struct.unpack_from("<I", d, ctx_rva + 0xC4)[0]
        eax = struct.unpack_from("<I", d, ctx_rva + 0xB0)[0]
        ebx = struct.unpack_from("<I", d, ctx_rva + 0xA4)[0]
        ecx = struct.unpack_from("<I", d, ctx_rva + 0xAC)[0]
        edx = struct.unpack_from("<I", d, ctx_rva + 0xA8)[0]
        esi = struct.unpack_from("<I", d, ctx_rva + 0xA0)[0]
        edi = struct.unpack_from("<I", d, ctx_rva + 0x9C)[0]
        print("EIP=0x%08X ESP=0x%08X EBP=0x%08X" % (eip, esp, ebp))
        print("EAX=0x%08X EBX=0x%08X ECX=0x%08X EDX=0x%08X ESI=0x%08X EDI=0x%08X"
              % (eax, ebx, ecx, edx, esi, edi))

    # 4 = ModuleList
    mods = []
    if 4 in streams:
        size, rva = streams[4]
        n = struct.unpack_from("<I", d, rva)[0]
        for i in range(n):
            base = rva + 4 + i * 108
            (b, sz, _csum, _ts, name_rva) = struct.unpack_from("<QIIII", d, base)
            ln = struct.unpack_from("<I", d, name_rva)[0]
            name = d[name_rva + 4:name_rva + 4 + ln].decode("utf-16-le", "replace")
            mods.append((b, sz, name))
        print("\n模块（%d 个）：" % len(mods))
        for b, sz, name in sorted(mods):
            mark = ""
            if 6 in streams:
                addr = struct.unpack_from("<Q", d, streams[6][1] + 8 + 16)[0]
                if b <= addr < b + sz:
                    mark = "   ← 异常地址在这里"
            print("  %016X - %016X  %s%s" % (b, b + sz, name, mark))
    return 0


if __name__ == "__main__":
    sys.exit(main())
