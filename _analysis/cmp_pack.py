"""cmp_pack.py — 对比 DLL 解出的 WAV 与 Python 解码（应逐样本一致），并给出对 48k 原音的 SNR。"""
import sys, os, struct, wave
import numpy as np

sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
import mkvoicepack as M

TMP = os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp")


def read_wav_mono(path):
    w = wave.open(path, "rb")
    n = w.getnframes()
    d = w.readframes(n)
    w.close()
    return np.frombuffer(d, dtype="<i2").astype(np.int32)


def main():
    entries = [int(x) for x in sys.argv[1:]]
    d, hdr, ents, offs, nbs = M.read_pack(os.path.join(r"D:\Cyc Rose\Bara_re\_dist", "voices.pak"))
    pos = {e: i for i, e in enumerate(ents)}
    print("pack: rate=%d order=%d entries=%d" % (hdr["rate"], hdr["order"], hdr["n"]))
    for e in entries:
        i = pos.get(e)
        if i is None:
            print("  entry %d 不在包里" % e)
            continue
        py = M.ima_decode(d[offs[i]:offs[i] + nbs[i]], None, hdr["order"])
        c = read_wav_mono(os.path.join(TMP, "pak_%05d.wav" % e))
        n = min(len(py), len(c))
        same = int((py[:n] == c[:n]).sum())
        ref48 = M.read_wav(os.path.join(M.VOICES, "%05d.ogg" % e))
        ref = M.lowpass_decimate(ref48, 48000, hdr["rate"])
        m = min(len(c), len(ref))
        b = ref[:m].astype(np.float64)
        err = c[:m].astype(np.float64) - b
        snr = 10 * np.log10((b ** 2).sum() / max((err ** 2).sum(), 1e-9))
        print("  entry %5d  py=%d c=%d  逐样本一致 %d/%d  %.2f%%   SNR(vs 48k 原音)=%.1f dB"
              % (e, len(py), len(c), same, n, 100.0 * same / max(n, 1), snr))


main()
