// ============================================================================
//  Peeky Blur - accumulation motion blur for ReShade
// ----------------------------------------------------------------------------
//  The game renders faster than your monitor (e.g. 240 FPS on 60 Hz).
//  Every frame is stored in a small ring buffer, and the image you see is
//  the average of the last N frames - like a camera shutter that stays open
//  for one refresh. Smooth, film-like blur without the ghost trail of simple
//  frame blending.
//
//  Setup
//    1. Install ReShade for your game with the "Standard effects" package
//       (it contains ReShade.fxh, which this file needs).
//    2. Copy this file to <game folder>\reshade-shaders\Shaders\
//    3. In game: VSync off, cap FPS to a multiple of your refresh rate
//       (180 or 240 on a 60 Hz monitor).
//    4. Press Home, enable "Peeky Blur" and put it LAST in the list.
//    5. Set "Frames to blend" = game FPS / monitor Hz (240 / 60 = 4).
//
//  Single-player only. SDR only (turn HDR off in the game).
// ============================================================================

#include "ReShade.fxh"

#define PEEKY_MAX 8   // size of the ring buffer (max frames to blend)

uniform int Frames <
    ui_type    = "slider";
    ui_min     = 1; ui_max = PEEKY_MAX;
    ui_label   = "Frames to blend";
    ui_tooltip = "Set to your game FPS divided by your monitor refresh rate.\n"
                 "240 FPS on 60 Hz = 4, 180 FPS on 60 Hz = 3.\n"
                 "1 = blur off.";
> = 4;

uniform float NewestBias <
    ui_type    = "slider";
    ui_min     = 0.0; ui_max = 1.0; ui_step = 0.05;
    ui_label   = "Favor newest frame";
    ui_tooltip = "0 = even blend, like a real camera shutter.\n"
                 "1 = older frames fade out, feels snappier but less smooth.";
> = 0.0;

uniform bool LinearLight <
    ui_label   = "Blend in linear light";
    ui_tooltip = "Physically correct blending. Bright edges look natural\n"
                 "instead of dark and muddy. Leave on.";
> = true;

// ReShade fills this with the number of frames rendered so far
uniform int FrameCount < source = "framecount"; >;

// ---------------------------------------------------------------- history ---
// 16-bit float so linear-light values keep their precision
texture Hist0 { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA16F; };
texture Hist1 { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA16F; };
texture Hist2 { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA16F; };
texture Hist3 { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA16F; };
texture Hist4 { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA16F; };
texture Hist5 { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA16F; };
texture Hist6 { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA16F; };
texture Hist7 { Width = BUFFER_WIDTH; Height = BUFFER_HEIGHT; Format = RGBA16F; };

sampler sHist0 { Texture = Hist0; MagFilter = POINT; MinFilter = POINT; };
sampler sHist1 { Texture = Hist1; MagFilter = POINT; MinFilter = POINT; };
sampler sHist2 { Texture = Hist2; MagFilter = POINT; MinFilter = POINT; };
sampler sHist3 { Texture = Hist3; MagFilter = POINT; MinFilter = POINT; };
sampler sHist4 { Texture = Hist4; MagFilter = POINT; MinFilter = POINT; };
sampler sHist5 { Texture = Hist5; MagFilter = POINT; MinFilter = POINT; };
sampler sHist6 { Texture = Hist6; MagFilter = POINT; MinFilter = POINT; };
sampler sHist7 { Texture = Hist7; MagFilter = POINT; MinFilter = POINT; };

// ---------------------------------------------------------------- helpers ---
float3 ToLinear(float3 c) { return LinearLight ? pow(saturate(c), 2.2) : c; }
float3 ToGamma (float3 c) { return LinearLight ? pow(saturate(c), 1.0 / 2.2) : c; }

// Ring slot the current frame goes into
int CurrentSlot() { return FrameCount % PEEKY_MAX; }

// Shader model limits: samplers can't be indexed dynamically, so branch
float3 FetchSlot(int slot, float2 uv)
{
    if (slot == 0) return tex2D(sHist0, uv).rgb;
    if (slot == 1) return tex2D(sHist1, uv).rgb;
    if (slot == 2) return tex2D(sHist2, uv).rgb;
    if (slot == 3) return tex2D(sHist3, uv).rgb;
    if (slot == 4) return tex2D(sHist4, uv).rgb;
    if (slot == 5) return tex2D(sHist5, uv).rgb;
    if (slot == 6) return tex2D(sHist6, uv).rgb;
    return tex2D(sHist7, uv).rgb;
}

// Write the current frame into slot k; every other slot keeps its old frame
float4 WriteSlot(int k, float2 uv)
{
    if (CurrentSlot() != k) discard;
    return float4(ToLinear(tex2D(ReShade::BackBuffer, uv).rgb), 1.0);
}

float4 PS_Write0(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target { return WriteSlot(0, uv); }
float4 PS_Write1(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target { return WriteSlot(1, uv); }
float4 PS_Write2(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target { return WriteSlot(2, uv); }
float4 PS_Write3(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target { return WriteSlot(3, uv); }
float4 PS_Write4(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target { return WriteSlot(4, uv); }
float4 PS_Write5(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target { return WriteSlot(5, uv); }
float4 PS_Write6(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target { return WriteSlot(6, uv); }
float4 PS_Write7(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target { return WriteSlot(7, uv); }

// ------------------------------------------------------------------ blend ---
float4 PS_Blend(float4 p : SV_Position, float2 uv : TEXCOORD) : SV_Target
{
    int   n   = clamp(Frames, 1, PEEKY_MAX);
    int   cur = CurrentSlot();
    float3 sum  = 0.0;
    float  wsum = 0.0;

    [loop]
    for (int age = 0; age < PEEKY_MAX; age++)
    {
        if (age >= n) break;
        // 0 = newest frame. Bias turns the even box into a fading ramp.
        float w = lerp(1.0, 1.0 - (float)age / (float)n, NewestBias);
        int slot = (cur - age + PEEKY_MAX) % PEEKY_MAX;
        sum  += FetchSlot(slot, uv) * w;
        wsum += w;
    }

    return float4(ToGamma(sum / wsum), 1.0);
}

// -------------------------------------------------------------- technique ---
technique PeekyBlur <
    ui_label   = "Peeky Blur";
    ui_tooltip = "Accumulation motion blur: averages the last few rendered frames.\n"
                 "Needs FPS well above your refresh rate. Put it last in the list.";
>
{
    pass Write0 { VertexShader = PostProcessVS; PixelShader = PS_Write0; RenderTarget = Hist0; }
    pass Write1 { VertexShader = PostProcessVS; PixelShader = PS_Write1; RenderTarget = Hist1; }
    pass Write2 { VertexShader = PostProcessVS; PixelShader = PS_Write2; RenderTarget = Hist2; }
    pass Write3 { VertexShader = PostProcessVS; PixelShader = PS_Write3; RenderTarget = Hist3; }
    pass Write4 { VertexShader = PostProcessVS; PixelShader = PS_Write4; RenderTarget = Hist4; }
    pass Write5 { VertexShader = PostProcessVS; PixelShader = PS_Write5; RenderTarget = Hist5; }
    pass Write6 { VertexShader = PostProcessVS; PixelShader = PS_Write6; RenderTarget = Hist6; }
    pass Write7 { VertexShader = PostProcessVS; PixelShader = PS_Write7; RenderTarget = Hist7; }
    pass Blend  { VertexShader = PostProcessVS; PixelShader = PS_Blend; }
}
