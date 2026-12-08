"""rec_loopback.py — 用 WASAPI loopback 录下系统正在播放的声音（默认输出设备）。

用法: python _analysis/rec_loopback.py [秒数] [输出文件]
默认录 45 秒到 _dist/loopback.wav
"""
import os
import sys
import wave

import pyaudiowpatch as pyaudio

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 45
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "_dist", "loopback.wav")

pa = pyaudio.PyAudio()
try:
    dev = pa.get_default_wasapi_loopback()
except Exception as e:                      # noqa: BLE001
    print("找不到默认输出设备的 loopback:", e)
    pa.terminate()
    raise SystemExit(1)

rate = int(dev["defaultSampleRate"])
ch = int(dev["maxInputChannels"])
print("录音设备: %s  %d Hz  %d ch  时长 %ds" % (dev["name"], rate, ch, SECONDS), flush=True)

stream = pa.open(format=pyaudio.paInt16, channels=ch, rate=rate,
                 input=True, input_device_index=dev["index"], frames_per_buffer=1024)
frames = []
need = rate * SECONDS
got = 0
while got < need:
    data = stream.read(1024, exception_on_overflow=False)
    frames.append(data)
    got += 1024
stream.stop_stream()
stream.close()
pa.terminate()

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with wave.open(OUT, "wb") as w:
    w.setnchannels(ch)
    w.setsampwidth(2)
    w.setframerate(rate)
    w.writeframes(b"".join(frames))
print("已保存:", OUT, flush=True)
