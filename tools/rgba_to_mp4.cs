using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;

internal static class RgbaToMp4
{
    private const uint MF_VERSION = 0x00020070;
    private const uint MFSTARTUP_FULL = 0;
    private const uint MFVideoInterlace_Progressive = 2;

    private static readonly Guid MFMediaType_Video = new Guid("73646976-0000-0010-8000-00AA00389B71");
    private static readonly Guid MFVideoFormat_H264 = new Guid("34363248-0000-0010-8000-00AA00389B71");
    private static readonly Guid MFVideoFormat_RGB32 = new Guid("00000016-0000-0010-8000-00AA00389B71");

    private static readonly Guid MF_MT_MAJOR_TYPE = new Guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f");
    private static readonly Guid MF_MT_SUBTYPE = new Guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5");
    private static readonly Guid MF_MT_AVG_BITRATE = new Guid("20332624-fb0d-4d9e-bd0d-cbf6786c102e");
    private static readonly Guid MF_MT_INTERLACE_MODE = new Guid("e2724bb8-e676-4806-b4b2-a8d6efb44ccd");
    private static readonly Guid MF_MT_FRAME_SIZE = new Guid("1652c33d-d6b2-4012-b834-72030849a37d");
    private static readonly Guid MF_MT_FRAME_RATE = new Guid("c459a2e8-3d2c-4e44-b132-fee5156c7bb0");
    private static readonly Guid MF_MT_PIXEL_ASPECT_RATIO = new Guid("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6");
    private static readonly Guid MF_MT_DEFAULT_STRIDE = new Guid("644b4e48-1e02-4516-b0eb-c01ca9d49ac6");
    private static readonly Guid MF_READWRITE_ENABLE_HARDWARE_TRANSFORMS = new Guid("a634a91c-822b-41b9-a494-4de4643612b0");
    private static readonly Guid MF_SOURCE_READER_ENABLE_VIDEO_PROCESSING = new Guid("fb394f3d-ccf1-42ee-bbb3-f9b845d56d1d");
    private static readonly Guid MFVideoFormat_NV12 = new Guid("3231564e-0000-0010-8000-00AA00389B71");

    [DllImport("mfplat.dll", ExactSpelling = true)]
    private static extern int MFStartup(uint version, uint dwFlags);

    [DllImport("mfplat.dll", ExactSpelling = true)]
    private static extern int MFShutdown();

    [DllImport("mfplat.dll", ExactSpelling = true)]
    private static extern int MFCreateMediaType(out IMFMediaType ppMFType);

    [DllImport("mfplat.dll", ExactSpelling = true)]
    private static extern int MFCreateAttributes(out IMFAttributes ppMFAttributes, uint cInitialSize);

    [DllImport("mfplat.dll", ExactSpelling = true)]
    private static extern int MFCreateMemoryBuffer(uint cbMaxLength, out IMFMediaBuffer ppBuffer);

    [DllImport("mfplat.dll", ExactSpelling = true)]
    private static extern int MFCreateSample(out IMFSample ppIMFSample);

    [DllImport("mfreadwrite.dll", ExactSpelling = true, CharSet = CharSet.Unicode)]
    private static extern int MFCreateSinkWriterFromURL(
        string pwszOutputURL,
        IntPtr pByteStream,
        IMFAttributes pAttributes,
        out IMFSinkWriter ppSinkWriter);

    [DllImport("mfreadwrite.dll", ExactSpelling = true, CharSet = CharSet.Unicode)]
    private static extern int MFCreateSourceReaderFromURL(
        string pwszURL,
        IMFAttributes pAttributes,
        out IMFSourceReader ppSourceReader);

    [ComImport, Guid("2cd2d921-c447-44a7-a13c-4adabfc247e3"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMFAttributes
    {
        int GetItem(ref Guid guidKey, IntPtr pValue);
        int GetItemType(ref Guid guidKey, out int pType);
        int CompareItem(ref Guid guidKey, IntPtr Value, out bool pbResult);
        int Compare(IMFAttributes pTheirs, int MatchType, out bool pbResult);
        int GetUINT32(ref Guid guidKey, out uint punValue);
        int GetUINT64(ref Guid guidKey, out ulong punValue);
        int GetDouble(ref Guid guidKey, out double pfValue);
        int GetGUID(ref Guid guidKey, out Guid pguidValue);
        int GetStringLength(ref Guid guidKey, out uint pcchLength);
        int GetString(ref Guid guidKey, IntPtr pwszValue, uint cchBufSize, out uint pcchLength);
        int GetAllocatedString(ref Guid guidKey, out IntPtr ppwszValue, out uint pcchLength);
        int GetBlobSize(ref Guid guidKey, out uint pcbBlobSize);
        int GetBlob(ref Guid guidKey, IntPtr pBuf, uint cbBufSize, out uint pcbBlobSize);
        int GetAllocatedBlob(ref Guid guidKey, out IntPtr ppBuf, out uint pcbSize);
        int GetUnknown(ref Guid guidKey, ref Guid riid, out IntPtr ppv);
        int SetItem(ref Guid guidKey, IntPtr Value);
        int DeleteItem(ref Guid guidKey);
        int DeleteAllItems();
        int SetUINT32(ref Guid guidKey, uint unValue);
        int SetUINT64(ref Guid guidKey, ulong unValue);
        int SetDouble(ref Guid guidKey, double fValue);
        int SetGUID(ref Guid guidKey, ref Guid guidValue);
        int SetString(ref Guid guidKey, [MarshalAs(UnmanagedType.LPWStr)] string wszValue);
        int SetBlob(ref Guid guidKey, IntPtr pBuf, uint cbBufSize);
        int SetUnknown(ref Guid guidKey, [MarshalAs(UnmanagedType.IUnknown)] object pUnknown);
        int LockStore();
        int UnlockStore();
        int GetCount(out uint pcItems);
        int GetItemByIndex(uint unIndex, out Guid pguidKey, IntPtr pValue);
        int CopyAllItems(IMFAttributes pDest);
    }

    [ComImport, Guid("44ae0fa8-ea31-4109-8d2e-4cae4997c555"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMFMediaType : IMFAttributes
    {
        new int GetItem(ref Guid guidKey, IntPtr pValue);
        new int GetItemType(ref Guid guidKey, out int pType);
        new int CompareItem(ref Guid guidKey, IntPtr Value, out bool pbResult);
        new int Compare(IMFAttributes pTheirs, int MatchType, out bool pbResult);
        new int GetUINT32(ref Guid guidKey, out uint punValue);
        new int GetUINT64(ref Guid guidKey, out ulong punValue);
        new int GetDouble(ref Guid guidKey, out double pfValue);
        new int GetGUID(ref Guid guidKey, out Guid pguidValue);
        new int GetStringLength(ref Guid guidKey, out uint pcchLength);
        new int GetString(ref Guid guidKey, IntPtr pwszValue, uint cchBufSize, out uint pcchLength);
        new int GetAllocatedString(ref Guid guidKey, out IntPtr ppwszValue, out uint pcchLength);
        new int GetBlobSize(ref Guid guidKey, out uint pcbBlobSize);
        new int GetBlob(ref Guid guidKey, IntPtr pBuf, uint cbBufSize, out uint pcbBlobSize);
        new int GetAllocatedBlob(ref Guid guidKey, out IntPtr ppBuf, out uint pcbSize);
        new int GetUnknown(ref Guid guidKey, ref Guid riid, out IntPtr ppv);
        new int SetItem(ref Guid guidKey, IntPtr Value);
        new int DeleteItem(ref Guid guidKey);
        new int DeleteAllItems();
        new int SetUINT32(ref Guid guidKey, uint unValue);
        new int SetUINT64(ref Guid guidKey, ulong unValue);
        new int SetDouble(ref Guid guidKey, double fValue);
        new int SetGUID(ref Guid guidKey, ref Guid guidValue);
        new int SetString(ref Guid guidKey, [MarshalAs(UnmanagedType.LPWStr)] string wszValue);
        new int SetBlob(ref Guid guidKey, IntPtr pBuf, uint cbBufSize);
        new int SetUnknown(ref Guid guidKey, [MarshalAs(UnmanagedType.IUnknown)] object pUnknown);
        new int LockStore();
        new int UnlockStore();
        new int GetCount(out uint pcItems);
        new int GetItemByIndex(uint unIndex, out Guid pguidKey, IntPtr pValue);
        new int CopyAllItems(IMFAttributes pDest);
        int GetMajorType(out Guid pguidMajorType);
        int IsCompressedFormat(out bool pfCompressed);
        int IsEqual(IMFMediaType pIMediaType, out uint pdwFlags);
        int GetRepresentation(Guid guidRepresentation, out IntPtr ppvRepresentation);
        int FreeRepresentation(Guid guidRepresentation, IntPtr pvRepresentation);
    }

    [ComImport, Guid("045fa593-8799-42b8-bc8d-8968c6453507"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMFMediaBuffer
    {
        int Lock(out IntPtr ppbBuffer, out uint pcbMaxLength, out uint pcbCurrentLength);
        int Unlock();
        int GetCurrentLength(out uint pcbCurrentLength);
        int SetCurrentLength(uint cbCurrentLength);
        int GetMaxLength(out uint pcbMaxLength);
    }

    [ComImport, Guid("c40a00f2-b93a-4d80-ae8c-5a1c634f58e4"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMFSample : IMFAttributes
    {
        new int GetItem(ref Guid guidKey, IntPtr pValue);
        new int GetItemType(ref Guid guidKey, out int pType);
        new int CompareItem(ref Guid guidKey, IntPtr Value, out bool pbResult);
        new int Compare(IMFAttributes pTheirs, int MatchType, out bool pbResult);
        new int GetUINT32(ref Guid guidKey, out uint punValue);
        new int GetUINT64(ref Guid guidKey, out ulong punValue);
        new int GetDouble(ref Guid guidKey, out double pfValue);
        new int GetGUID(ref Guid guidKey, out Guid pguidValue);
        new int GetStringLength(ref Guid guidKey, out uint pcchLength);
        new int GetString(ref Guid guidKey, IntPtr pwszValue, uint cchBufSize, out uint pcchLength);
        new int GetAllocatedString(ref Guid guidKey, out IntPtr ppwszValue, out uint pcchLength);
        new int GetBlobSize(ref Guid guidKey, out uint pcbBlobSize);
        new int GetBlob(ref Guid guidKey, IntPtr pBuf, uint cbBufSize, out uint pcbBlobSize);
        new int GetAllocatedBlob(ref Guid guidKey, out IntPtr ppBuf, out uint pcbSize);
        new int GetUnknown(ref Guid guidKey, ref Guid riid, out IntPtr ppv);
        new int SetItem(ref Guid guidKey, IntPtr Value);
        new int DeleteItem(ref Guid guidKey);
        new int DeleteAllItems();
        new int SetUINT32(ref Guid guidKey, uint unValue);
        new int SetUINT64(ref Guid guidKey, ulong unValue);
        new int SetDouble(ref Guid guidKey, double fValue);
        new int SetGUID(ref Guid guidKey, ref Guid guidValue);
        new int SetString(ref Guid guidKey, [MarshalAs(UnmanagedType.LPWStr)] string wszValue);
        new int SetBlob(ref Guid guidKey, IntPtr pBuf, uint cbBufSize);
        new int SetUnknown(ref Guid guidKey, [MarshalAs(UnmanagedType.IUnknown)] object pUnknown);
        new int LockStore();
        new int UnlockStore();
        new int GetCount(out uint pcItems);
        new int GetItemByIndex(uint unIndex, out Guid pguidKey, IntPtr pValue);
        new int CopyAllItems(IMFAttributes pDest);
        int GetSampleFlags(out uint pdwSampleFlags);
        int SetSampleFlags(uint dwSampleFlags);
        int GetSampleTime(out long phnsSampleTime);
        int SetSampleTime(long hnsSampleTime);
        int GetSampleDuration(out long phnsSampleDuration);
        int SetSampleDuration(long hnsSampleDuration);
        int GetBufferCount(out uint pdwBufferCount);
        int GetBufferByIndex(uint dwIndex, out IMFMediaBuffer ppBuffer);
        int ConvertToContiguousBuffer(out IMFMediaBuffer ppBuffer);
        int AddBuffer(IMFMediaBuffer pBuffer);
    }

    [ComImport, Guid("3137f1cd-fe5e-4805-a5d8-fb477448cb3d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMFSinkWriter
    {
        int AddStream(IMFMediaType pTargetMediaType, out uint pdwStreamIndex);
        int SetInputMediaType(uint dwStreamIndex, IMFMediaType pInputMediaType, IntPtr pEncodingParameters);
        int BeginWriting();
        int WriteSample(uint dwStreamIndex, IMFSample pSample);
        int SendStreamTick(uint dwStreamIndex, long llTimestamp);
        int PlaceMarker(uint dwStreamIndex, IntPtr pvContext);
        int NotifyEndOfSegment(uint dwStreamIndex);
        int Flush(uint dwStreamIndex);
        int Finalize();
        int GetServiceForStream(uint dwStreamIndex, ref Guid guidService, ref Guid riid, out IntPtr ppvObject);
        int GetStatistics(uint dwStreamIndex, IntPtr pStats);
    }

    [ComImport, Guid("70ae66f2-c809-4e4f-8915-bdcb406b7993"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMFSourceReader
    {
        int GetStreamSelection(uint dwStreamIndex, out bool pfSelected);
        int SetStreamSelection(uint dwStreamIndex, bool fSelected);
        int GetNativeMediaType(uint dwStreamIndex, uint dwMediaTypeIndex, out IMFMediaType ppMediaType);
        int GetCurrentMediaType(uint dwStreamIndex, out IMFMediaType ppMediaType);
        int SetCurrentMediaType(uint dwStreamIndex, IntPtr pdwReserved, IMFMediaType pMediaType);
        int SetCurrentPosition(ref Guid guidTimeFormat, IntPtr varPosition);
        int ReadSample(uint dwStreamIndex, uint dwControlFlags, out uint pdwActualStreamIndex, out uint pdwStreamFlags, out long pllTimestamp, out IMFSample ppSample);
    }

    private static void CheckHr(int hr, string label)
    {
        if (hr < 0)
        {
            throw new ExternalException(label + " failed: 0x" + hr.ToString("X8"), hr);
        }
    }

    private static ulong Pack2(uint hi, uint lo)
    {
        return ((ulong)hi << 32) | lo;
    }

    private static int Encode(string rawPath, string outPath, int srcW, int srcH, int scale, int fps, int bitrateMbps)
    {
        int dstW = srcW * scale;
        int dstH = srcH * scale;
        int srcFrameBytes = srcW * srcH * 4;
        int dstStride = dstW * 4;
        uint dstFrameBytes = (uint)(dstStride * dstH);

        byte[] raw = File.ReadAllBytes(rawPath);
        int nFrames = raw.Length / srcFrameBytes;
        if (nFrames <= 0)
        {
            throw new InvalidOperationException("No frames in " + rawPath);
        }

        CheckHr(MFStartup(MF_VERSION, MFSTARTUP_FULL), "MFStartup");
        try
        {
            IMFAttributes attrs;
            CheckHr(MFCreateAttributes(out attrs, 1), "MFCreateAttributes");
            Guid hwKey = MF_READWRITE_ENABLE_HARDWARE_TRANSFORMS;
            CheckHr(attrs.SetUINT32(ref hwKey, 1), "SetUINT32 HW");

            IMFSinkWriter writer;
            CheckHr(MFCreateSinkWriterFromURL(outPath, IntPtr.Zero, attrs, out writer), "MFCreateSinkWriterFromURL");

            IMFMediaType outType;
            CheckHr(MFCreateMediaType(out outType), "MFCreateMediaType out");
            Guid kMajor = MF_MT_MAJOR_TYPE;
            Guid vMajor = MFMediaType_Video;
            Guid kSub = MF_MT_SUBTYPE;
            Guid vH264 = MFVideoFormat_H264;
            Guid kBitrate = MF_MT_AVG_BITRATE;
            Guid kInterlace = MF_MT_INTERLACE_MODE;
            Guid kSize = MF_MT_FRAME_SIZE;
            Guid kRate = MF_MT_FRAME_RATE;
            Guid kPar = MF_MT_PIXEL_ASPECT_RATIO;
            CheckHr(outType.SetGUID(ref kMajor, ref vMajor), "out major");
            CheckHr(outType.SetGUID(ref kSub, ref vH264), "out sub");
            CheckHr(outType.SetUINT32(ref kBitrate, (uint)(bitrateMbps * 1000000)), "out bitrate");
            CheckHr(outType.SetUINT32(ref kInterlace, MFVideoInterlace_Progressive), "out interlace");
            CheckHr(outType.SetUINT64(ref kSize, Pack2((uint)dstW, (uint)dstH)), "out size");
            CheckHr(outType.SetUINT64(ref kRate, Pack2((uint)fps, 1)), "out rate");
            CheckHr(outType.SetUINT64(ref kPar, Pack2(1, 1)), "out par");

            uint streamIdx;
            CheckHr(writer.AddStream(outType, out streamIdx), "AddStream");

            IMFMediaType inType;
            CheckHr(MFCreateMediaType(out inType), "MFCreateMediaType in");
            Guid vRgb32 = MFVideoFormat_RGB32;
            Guid kStride = MF_MT_DEFAULT_STRIDE;
            CheckHr(inType.SetGUID(ref kMajor, ref vMajor), "in major");
            CheckHr(inType.SetGUID(ref kSub, ref vRgb32), "in sub");
            CheckHr(inType.SetUINT32(ref kInterlace, MFVideoInterlace_Progressive), "in interlace");
            CheckHr(inType.SetUINT64(ref kSize, Pack2((uint)dstW, (uint)dstH)), "in size");
            CheckHr(inType.SetUINT64(ref kRate, Pack2((uint)fps, 1)), "in rate");
            CheckHr(inType.SetUINT64(ref kPar, Pack2(1, 1)), "in par");
            CheckHr(inType.SetUINT32(ref kStride, (uint)dstStride), "in stride");

            CheckHr(writer.SetInputMediaType(streamIdx, inType, IntPtr.Zero), "SetInputMediaType");
            CheckHr(writer.BeginWriting(), "BeginWriting");

            byte[] dstBuf = new byte[dstFrameBytes];
            for (int f = 0; f < nFrames; f++)
            {
                int srcBase = f * srcFrameBytes;
                for (int sy = 0; sy < srcH; sy++)
                {
                    int srcRow = srcBase + sy * srcW * 4;
                    int dstRow0 = (sy * scale) * dstStride;
                    for (int sx = 0; sx < srcW; sx++)
                    {
                        int sp = srcRow + sx * 4;
                        byte r = raw[sp];
                        byte g = raw[sp + 1];
                        byte b = raw[sp + 2];
                        int dp0 = dstRow0 + (sx * scale) * 4;
                        for (int ox = 0; ox < scale; ox++)
                        {
                            int dp = dp0 + ox * 4;
                            dstBuf[dp] = b;
                            dstBuf[dp + 1] = g;
                            dstBuf[dp + 2] = r;
                            dstBuf[dp + 3] = 255;
                        }
                    }
                    for (int oy = 1; oy < scale; oy++)
                    {
                        Buffer.BlockCopy(dstBuf, dstRow0, dstBuf, dstRow0 + oy * dstStride, dstStride);
                    }
                }

                IMFMediaBuffer mbuf;
                CheckHr(MFCreateMemoryBuffer(dstFrameBytes, out mbuf), "MFCreateMemoryBuffer");
                IntPtr ptr;
                uint maxLen, curLen;
                CheckHr(mbuf.Lock(out ptr, out maxLen, out curLen), "Lock");
                Marshal.Copy(dstBuf, 0, ptr, (int)dstFrameBytes);
                CheckHr(mbuf.Unlock(), "Unlock");
                CheckHr(mbuf.SetCurrentLength(dstFrameBytes), "SetCurrentLength");

                IMFSample sample;
                CheckHr(MFCreateSample(out sample), "MFCreateSample");
                CheckHr(sample.AddBuffer(mbuf), "AddBuffer");
                long t0 = ((long)f * 10000000L) / fps;
                long t1 = ((long)(f + 1) * 10000000L) / fps;
                CheckHr(sample.SetSampleTime(t0), "SetSampleTime");
                CheckHr(sample.SetSampleDuration(t1 - t0), "SetSampleDuration");
                CheckHr(writer.WriteSample(streamIdx, sample), "WriteSample");

                Marshal.ReleaseComObject(sample);
                Marshal.ReleaseComObject(mbuf);
            }

            CheckHr(writer.Finalize(), "Finalize");
            Marshal.ReleaseComObject(writer);
            Marshal.ReleaseComObject(inType);
            Marshal.ReleaseComObject(outType);
            Marshal.ReleaseComObject(attrs);
            return nFrames;
        }
        finally
        {
            MFShutdown();
        }
    }

    private static void VerifyFrame(string mp4Path, int targetFrame, string outPng)
    {
        CheckHr(MFStartup(MF_VERSION, MFSTARTUP_FULL), "MFStartup");
        try
        {
            IMFAttributes attrs;
            CheckHr(MFCreateAttributes(out attrs, 1), "MFCreateAttributes");
            Guid kProc = MF_SOURCE_READER_ENABLE_VIDEO_PROCESSING;
            CheckHr(attrs.SetUINT32(ref kProc, 1), "SetUINT32 proc");

            IMFSourceReader reader;
            CheckHr(MFCreateSourceReaderFromURL(mp4Path, attrs, out reader), "MFCreateSourceReaderFromURL");

            IMFMediaType natType;
            CheckHr(reader.GetNativeMediaType(0u, 0u, out natType), "GetNativeMediaType");
            Guid kSize = MF_MT_FRAME_SIZE;
            ulong natSize;
            CheckHr(natType.GetUINT64(ref kSize, out natSize), "GetNativeSize");
            Console.WriteLine("Native stream: " + (natSize >> 32) + "x" + (natSize & 0xFFFFFFFFu));

            IMFMediaType reqType;
            CheckHr(MFCreateMediaType(out reqType), "MFCreateMediaType");
            Guid kMajor = MF_MT_MAJOR_TYPE;
            Guid vMajor = MFMediaType_Video;
            Guid kSub = MF_MT_SUBTYPE;
            Guid vNv12 = MFVideoFormat_NV12;
            CheckHr(reqType.SetGUID(ref kMajor, ref vMajor), "major");
            CheckHr(reqType.SetGUID(ref kSub, ref vNv12), "sub");
            CheckHr(reader.SetCurrentMediaType(0u, IntPtr.Zero, reqType), "SetCurrentMediaType NV12");

            IMFMediaType curType;
            CheckHr(reader.GetCurrentMediaType(0u, out curType), "GetCurrentMediaType");
            ulong packed;
            CheckHr(curType.GetUINT64(ref kSize, out packed), "GetSize");
            int w = (int)(packed >> 32);
            int h = (int)(packed & 0xFFFFFFFFu);

            int totalCount = 0;
            IMFSample sample = null;
            while (true)
            {
                uint actualIdx, flags;
                long ts;
                IMFSample s;
                CheckHr(reader.ReadSample(0u, 0, out actualIdx, out flags, out ts, out s), "ReadSample");
                if ((flags & 2) != 0) break;
                if (s != null)
                {
                    if (totalCount == targetFrame)
                    {
                        sample = s;
                    }
                    else
                    {
                        Marshal.ReleaseComObject(s);
                    }
                    totalCount++;
                }
            }
            if (sample == null)
            {
                throw new InvalidOperationException("Target frame not found: " + targetFrame + " (total=" + totalCount + ")");
            }

            IMFMediaBuffer mbuf;
            CheckHr(sample.ConvertToContiguousBuffer(out mbuf), "ConvertToContiguousBuffer");
            IntPtr ptr;
            uint maxLen, curLen;
            CheckHr(mbuf.Lock(out ptr, out maxLen, out curLen), "Lock");
            byte[] nv12 = new byte[curLen];
            Marshal.Copy(ptr, nv12, 0, (int)curLen);
            CheckHr(mbuf.Unlock(), "Unlock");
            Marshal.ReleaseComObject(mbuf);
            Marshal.ReleaseComObject(sample);

            byte[] bgra = new byte[w * h * 4];
            int uvOffset = w * h;
            for (int y = 0; y < h; y++)
            {
                for (int x = 0; x < w; x++)
                {
                    int Y = nv12[y * w + x];
                    int uvIdx = uvOffset + (y / 2) * w + (x & ~1);
                    int U = nv12[uvIdx] - 128;
                    int V = nv12[uvIdx + 1] - 128;
                    int c = Y - 16;
                    int r = (298 * c + 409 * V + 128) >> 8;
                    int g = (298 * c - 100 * U - 208 * V + 128) >> 8;
                    int b = (298 * c + 516 * U + 128) >> 8;
                    int dp = (y * w + x) * 4;
                    bgra[dp] = (byte)(b < 0 ? 0 : (b > 255 ? 255 : b));
                    bgra[dp + 1] = (byte)(g < 0 ? 0 : (g > 255 ? 255 : g));
                    bgra[dp + 2] = (byte)(r < 0 ? 0 : (r > 255 ? 255 : r));
                    bgra[dp + 3] = 255;
                }
            }

            using (var bmp = new Bitmap(w, h, PixelFormat.Format32bppRgb))
            {
                var rect = new Rectangle(0, 0, w, h);
                var data = bmp.LockBits(rect, ImageLockMode.WriteOnly, PixelFormat.Format32bppRgb);
                Marshal.Copy(bgra, 0, data.Scan0, bgra.Length);
                bmp.UnlockBits(data);
                bmp.Save(outPng, ImageFormat.Png);
            }
            Console.WriteLine("Verified " + w + "x" + h + ", decoded " + totalCount + " frames, saved frame " + targetFrame + " -> " + outPng);
        }
        finally
        {
            MFShutdown();
        }
    }

    public static int Main(string[] args)
    {
        if (args.Length >= 4 && args[0] == "--verify")
        {
            VerifyFrame(args[1], int.Parse(args[2]), args[3]);
            return 0;
        }
        if (args.Length < 7)
        {
            Console.Error.WriteLine("Usage: rgba_to_mp4.exe <raw.rgba> <out.mp4> <w> <h> <scale> <fps> <mbps>");
            return 2;
        }
        int n = Encode(args[0], args[1], int.Parse(args[2]), int.Parse(args[3]), int.Parse(args[4]), int.Parse(args[5]), int.Parse(args[6]));
        Console.WriteLine("Encoded " + n + " frames -> " + args[1]);
        return 0;
    }
}
