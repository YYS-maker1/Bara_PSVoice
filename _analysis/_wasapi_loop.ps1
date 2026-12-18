param(
    [int]$seconds = 8,
    [string]$out = "D:\Cyc Rose\Bara_re\_analysis\_loop.raw"
)
# _wasapi_loop.ps1 — 用 WASAPI loopback 抓"默认播放设备"上正在放的声音（含游戏），
# 不装任何驱动。输出 44.1k/48k 原始 PCM（s16le, 交织），格式由设备混音格式决定，
# 会同时写一个 .fmt 文本说明。
# 用法： powershell -NoProfile -ExecutionPolicy Bypass -File _analysis\_wasapi_loop.ps1 -seconds 10
Add-Type @"
using System;
using System.IO;
using System.Runtime.InteropServices;

namespace Loop {
  [StructLayout(LayoutKind.Sequential, Pack=2)]
  public struct WAVEFORMATEX {
    public ushort wFormatTag, nChannels;
    public uint nSamplesPerSec, nAvgBytesPerSec;
    public ushort nBlockAlign, wBitsPerSample, cbSize;
  }
  [StructLayout(LayoutKind.Sequential)]
  public struct PROPERTYKEY { public Guid fmtid; public int pid; }

  [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
  public class MMDeviceEnumeratorComObject { }

  [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),
   InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IMMDeviceEnumerator {
    [PreserveSig] int EnumAudioEndpoints(int dataFlow, int stateMask, out IntPtr devices);
    [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice device);
    [PreserveSig] int GetDevice(string id, out IMMDevice device);
    [PreserveSig] int RegisterEndpointNotificationCallback(IntPtr client);
    [PreserveSig] int UnregisterEndpointNotificationCallback(IntPtr client);
  }

  [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"),
   InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IMMDevice {
    [PreserveSig] int Activate(ref Guid iid, int clsCtx, IntPtr activationParams,
                 [MarshalAs(UnmanagedType.IUnknown)] out object iface);
    [PreserveSig] int OpenPropertyStore(int access, out IntPtr props);
    [PreserveSig] int GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
    [PreserveSig] int GetState(out int state);
  }

  [ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"),
   InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IAudioClient {
    [PreserveSig] int Initialize(int shareMode, int streamFlags, long bufferDuration,
                   long periodicity, IntPtr fmt, IntPtr sessionGuid);
    [PreserveSig] int GetBufferSize(out uint frames);
    [PreserveSig] int GetStreamLatency(out long latency);
    [PreserveSig] int GetCurrentPadding(out uint frames);
    [PreserveSig] int IsFormatSupported(int shareMode, ref WAVEFORMATEX fmt, out IntPtr closest);
    [PreserveSig] int GetMixFormat(out IntPtr fmt);
    [PreserveSig] int GetDevicePeriod(out long defPeriod, out long minPeriod);
    [PreserveSig] int Start();
    [PreserveSig] int Stop();
    [PreserveSig] int Reset();
    [PreserveSig] int SetEventHandle(IntPtr h);
    [PreserveSig] int GetService(ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object svc);
  }

  [ComImport, Guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317"),
   InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IAudioCaptureClient {
    [PreserveSig] int GetBuffer(out IntPtr data, out uint frames, out int flags,
                  out ulong devicePos, out ulong qpcPos);
    [PreserveSig] int ReleaseBuffer(uint frames);
    [PreserveSig] int GetNextPacketSize(out uint frames);
  }

  public static class Cap {
    public static string Run(int seconds, string path) {
      var en = (IMMDeviceEnumerator)(new MMDeviceEnumeratorComObject());
      IMMDevice dev;
      int hr = en.GetDefaultAudioEndpoint(0, 0, out dev);   // eRender, eConsole
      if (hr != 0) return "GetDefaultAudioEndpoint hr=0x" + hr.ToString("X");
      Guid iidClient = typeof(IAudioClient).GUID;
      object o;
      hr = dev.Activate(ref iidClient, 1 /*CLSCTX_INPROC_SERVER*/, IntPtr.Zero, out o);
      if (hr != 0) return "Activate hr=0x" + hr.ToString("X");
      var ac = (IAudioClient)o;
      IntPtr pFmt;
      hr = ac.GetMixFormat(out pFmt);
      if (hr != 0) return "GetMixFormat hr=0x" + hr.ToString("X");
      WAVEFORMATEX fmt = (WAVEFORMATEX)Marshal.PtrToStructure(pFmt, typeof(WAVEFORMATEX));
      // shared mode + loopback
      hr = ac.Initialize(0, 0x00020000 /*AUDCLNT_STREAMFLAGS_LOOPBACK*/,
                         0, 0, pFmt, IntPtr.Zero);
      if (hr != 0) return "Initialize hr=0x" + hr.ToString("X");
      Guid iidCap = typeof(IAudioCaptureClient).GUID;
      object oc;
      hr = ac.GetService(ref iidCap, out oc);
      if (hr != 0) return "GetService hr=0x" + hr.ToString("X");
      var cap = (IAudioCaptureClient)oc;
      hr = ac.Start();
      if (hr != 0) return "Start hr=0x" + hr.ToString("X");
      File.WriteAllText(path + ".fmt",
        string.Format("{0} {1} {2} {3}\n", fmt.wFormatTag, fmt.nChannels,
                      fmt.nSamplesPerSec, fmt.wBitsPerSample));
      long need = (long)fmt.nAvgBytesPerSec * seconds;
      long got = 0;
      using (var fs = new FileStream(path, FileMode.Create, FileAccess.Write)) {
        var t0 = Environment.TickCount;
        while (got < need && Environment.TickCount - t0 < (seconds + 5) * 1000) {
          uint n;
          if (cap.GetNextPacketSize(out n) != 0) break;
          if (n == 0) { System.Threading.Thread.Sleep(5); continue; }
          IntPtr data; uint frames; int flags; ulong dp, qp;
          if (cap.GetBuffer(out data, out frames, out flags, out dp, out qp) != 0) break;
          int bytes = (int)frames * fmt.nBlockAlign;
          var buf = new byte[bytes];
          if ((flags & 2) == 0) Marshal.Copy(data, buf, 0, bytes);  // 2 = SILENT
          fs.Write(buf, 0, bytes);
          got += bytes;
          cap.ReleaseBuffer(frames);
        }
        ac.Stop();
      }
      return string.Format("ok {0} bytes  {1}ch {2}Hz {3}bit",
                           got, fmt.nChannels, fmt.nSamplesPerSec, fmt.wBitsPerSample);
    }
  }
}
"@
$r = [Loop.Cap]::Run($seconds, $out)
Write-Output $r
