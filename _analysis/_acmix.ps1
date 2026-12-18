Add-Type @"
using System;
using System.Runtime.InteropServices;
public class ACMix {
  [StructLayout(LayoutKind.Sequential, Pack=2)]
  public struct WAVEFORMATEX { public ushort wFormatTag, nChannels; public uint nSamplesPerSec, nAvgBytesPerSec; public ushort nBlockAlign, wBitsPerSample, cbSize; }
  [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] public class Enum { }
  [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IMMDeviceEnumerator {
    [PreserveSig] int EnumAudioEndpoints(int f,int s,out IntPtr d);
    [PreserveSig] int GetDefaultAudioEndpoint(int f,int r,out IMMDevice d);
    [PreserveSig] int GetDevice(string id, out IMMDevice d);
    [PreserveSig] int Reg(IntPtr c); [PreserveSig] int Unreg(IntPtr c);
  }
  [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IMMDevice {
    [PreserveSig] int Activate(ref Guid iid,int ctx,IntPtr p,[MarshalAs(UnmanagedType.IUnknown)] out object o);
    [PreserveSig] int OpenPropertyStore(int a, out IntPtr p);
    [PreserveSig] int GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
    [PreserveSig] int GetState(out int s);
  }
  [ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IAudioClient {
    [PreserveSig] int Initialize(int sm,int fl,long bd,long per,IntPtr fmt,IntPtr sg);
    [PreserveSig] int GetBufferSize(out uint f);
    [PreserveSig] int GetStreamLatency(out long l);
    [PreserveSig] int GetCurrentPadding(out uint f);
    [PreserveSig] int IsFormatSupported(int sm, IntPtr fmt, out IntPtr c);
    [PreserveSig] int GetMixFormat(out IntPtr f);
    [PreserveSig] int GetDevicePeriod(out long a, out long b);
    [PreserveSig] int Start(); [PreserveSig] int Stop(); [PreserveSig] int Reset();
    [PreserveSig] int SetEventHandle(IntPtr h);
    [PreserveSig] int GetService(ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object o);
  }
  public static string Info() {
    var en=(IMMDeviceEnumerator)(new Enum());
    IMMDevice d; int hr=en.GetDefaultAudioEndpoint(0,0,out d);
    string s="endpoint hr=0x"+hr.ToString("X")+"\n";
    Guid g=typeof(IAudioClient).GUID; object o;
    hr=d.Activate(ref g,1,IntPtr.Zero,out o); s+="activate hr=0x"+hr.ToString("X")+"\n";
    var ac=(IAudioClient)o;
    IntPtr pf; hr=ac.GetMixFormat(out pf); s+="mixfmt hr=0x"+hr.ToString("X")+"\n";
    var f=(WAVEFORMATEX)Marshal.PtrToStructure(pf, typeof(WAVEFORMATEX));
    s+=string.Format("fmt tag={0} ch={1} rate={2} bits={3} cbsize={4}\n", f.wFormatTag, f.nChannels, f.nSamplesPerSec, f.wBitsPerSample, f.cbSize);
    long dp, mp; hr=ac.GetDevicePeriod(out dp, out mp); s+="period hr=0x"+hr.ToString("X")+" def="+dp+" min="+mp+"\n";
    int[][] tries = new int[][] { new int[]{0,0x20000}, new int[]{0,0}, new int[]{2,0x20000} };
    long[] durs = new long[]{0, dp, dp*2, 1000000};
    foreach (var t in tries) foreach (var du in durs) {
      int r=ac.Initialize(t[0], t[1], du, 0, pf, IntPtr.Zero);
      s+=string.Format("  try mode={0} flags=0x{1:X} dur={2} -> 0x{3:X}\n", t[0], t[1], du, r);
      if (r==0) return s;
    }
    return s;
  }
}
"@
[ACMix]::Info()
