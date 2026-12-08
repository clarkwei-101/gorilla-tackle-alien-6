// A minimal D3D12 pipeline creation test: is any graphics pipeline
// accepted on this machine?
using System;
using System.Runtime.InteropServices;

class T
{
    [StructLayout(LayoutKind.Sequential)]
    struct BlendDesc
    {
        public bool AlphaToCoverageEnable, IndependentBlendEnable;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 8)]
        public BlendTarget[] RenderTarget;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct BlendTarget
    {
        public bool BlendEnable, LogicOpEnable;
        public int SrcBlend, DestBlend, BlendOp, SrcBlendAlpha, DestBlendAlpha, BlendOpAlpha, LogicOp;
        public byte RenderTargetWriteMask;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct RasterizerDesc
    {
        public int FillMode, CullMode;
        [MarshalAs(UnmanagedType.Bool)] public bool FrontCounterClockwise;
        public int DepthBias;
        public float DepthBiasClamp, SlopeScaledDepthBias;
        [MarshalAs(UnmanagedType.Bool)] public bool DepthClipEnable;
        [MarshalAs(UnmanagedType.Bool)] public bool MultisampleEnable;
        [MarshalAs(UnmanagedType.Bool)] public bool AntialiasedLineEnable;
        public int ForcedSampleCount, ConservativeRaster;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct DepthStencilDesc
    {
        [MarshalAs(UnmanagedType.Bool)] public bool DepthEnable;
        public byte DepthWriteMask;
        public int DepthFunc;
        [MarshalAs(UnmanagedType.Bool)] public bool StencilEnable;
        public byte StencilReadMask, StencilWriteMask;
        public int FrontFail, FrontDepthFail, FrontPass, FrontFunc;
        public int BackFail, BackDepthFail, BackPass, BackFunc;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct InputLayoutDesc
    {
        public IntPtr pInputElementDescs;
        public uint NumElements;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct SampleDesc { public uint Count, Quality; }
    [StructLayout(LayoutKind.Sequential)]
    struct GraphicsPsoDesc
    {
        public IntPtr pRootSignature;
        public IntPtr VS, PS, GS, HS, DS;
        public BlendState BlendState;
        public uint SampleMask;
        public RasterizerDesc RasterizerState;
        public DepthStencilDesc DepthStencilState;
        public InputLayoutDesc InputLayout;
        public int IBStripCutValue;
        public int PrimitiveTopologyType;
        public uint NumRenderTargets;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 8)] public int[] RTVFormats;
        public int DSVFormat;
        public SampleDesc SampleDesc;
        public int NodeMask;
        public IntPtr pCachedBlob;
        public int Flags;
        public IntPtr pProtected;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct VertexDesc
    {
        public IntPtr pShaderBytecode;
        public uint BytecodeLength;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct ShaderBytecode
    {
        public IntPtr pShaderBytecode;
        public uint BytecodeLength;
    }

    [DllImport("d3d12.dll")]
    static extern int D3D12CreateDevice(IntPtr adapter, int featureLevel, ref Guid riid, out IntPtr device);
    [DllImport("d3d12.dll")]
    static extern int D3D12SerializeRootSignature(IntPtr desc, IntPtr blob, out IntPtr error);
    [DllImport("dxgi.dll")]
    static extern int CreateDXGIFactory1(ref Guid riid, out IntPtr factory);

    static readonly Guid IID_ID3D12Device = new Guid("189819f1-1db6-4b7c-9c18-7b46d430458a");

    static int Main()
    {
        IntPtr device;
        int hr = D3D12CreateDevice(IntPtr.Zero, 0xc100 /* FL_12_0 */, ref IID_ID3D12Device, out device);
        Console.WriteLine($"D3D12CreateDevice: 0x{hr:x8}");
        if (hr != 0) return 1;
        Console.WriteLine("A plain device is made. Now a graphics pipeline with no shaders at all:");
        var desc = new GraphicsPsoDesc();
        desc.RTVFormats = new int[8];
        desc.pRootSignature = IntPtr.Zero;
        // A null root signature is refused; that is a known answer, so the
        // point is what the runtime says about the rest.
        var vtbl = Marshal.ReadIntPtr(device);
        var createG = Marshal.GetDelegateForFunctionPointer<CreateG>(Marshal.ReadIntPtr(vtbl, 60));
        var pso = IntPtr.Zero;
        hr = createG(device, ref desc, out pso);
        Console.WriteLine($"CreateGraphicsPipelineState (no root signature): 0x{hr:x8}");
        return 0;
    }

    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int CreateG(IntPtr device, ref GraphicsPsoDesc desc, out IntPtr pso);
}
