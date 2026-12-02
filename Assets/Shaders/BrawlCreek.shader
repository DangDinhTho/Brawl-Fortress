// Forts theme creek (Assets/Scripts/Map/CreekWater.cs: wading through it slows you). Clear shallow water flowing along
// world +X: greenish-brown shallows at the banks, blue-green in the middle (vertex alpha: 1 in the middle, 0 at the
// bank), light streaks of the current drifting downstream, a pebbly bed showing through, small ripple rings, a band of
// wet earth and a little white foam along the banks. Unlit, opaque, cheap for mobile (float maths only: `half` with
// step / comparisons failed to compile for Metal / GLES3 / Vulkan once, see VentWarn).
Shader "BrawlFortress/Creek"
{
    Properties
    {
        _Shallow ("Shallow water", Color) = (0.42, 0.62, 0.52, 1)
        _Deep ("Deep water", Color) = (0.16, 0.48, 0.62, 1)
        _Sky ("Sky reflection / streaks", Color) = (0.82, 0.94, 1.0, 1)
        _Bed ("Pebbles on the bed", Color) = (0.55, 0.62, 0.50, 1)
        _Mud ("Wet bank", Color) = (0.40, 0.34, 0.22, 1)
        _Foam ("Foam", Color) = (0.95, 0.98, 1.0, 1)
        _RimWidth ("Bank width (vertex alpha)", Range(0.02, 0.6)) = 0.16
        _Flow ("Flow speed (m/s)", Float) = 0.6
        _Ripples ("Ripple cells per metre", Float) = 0.9
    }
    SubShader
    {
        Tags { "Queue" = "Geometry" "RenderType" = "Opaque" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "UnityCG.cginc"
            float4 _Shallow, _Deep, _Sky, _Bed, _Mud, _Foam;
            float _RimWidth, _Flow, _Ripples;
            struct appdata { float4 vertex : POSITION; float4 color : COLOR; };
            struct v2f { float4 pos : SV_POSITION; float3 wp : TEXCOORD0; float edge : TEXCOORD1; UNITY_FOG_COORDS(2) };
            v2f vert (appdata v)
            {
                v2f o; o.pos = UnityObjectToClipPos(v.vertex);
                o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
                o.edge = v.color.a;
                UNITY_TRANSFER_FOG(o, o.pos);
                return o;
            }
            float hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
            float vnoise(float2 p)
            {
                float2 i = floor(p); float2 f = frac(p); f = f * f * (3.0 - 2.0 * f);
                float a = hash(i), b = hash(i + float2(1, 0)), c = hash(i + float2(0, 1)), d = hash(i + float2(1, 1));
                return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
            }
            float4 frag (v2f i) : SV_Target
            {
                float t = _Time.y;
                float e = i.edge;
                float2 w = i.wp.xz;
                float3 c = lerp(_Shallow.rgb, _Deep.rgb, smoothstep(0.1, 0.9, e));
                // pebbles on the bed, seen through the shallows (still, not flowing)
                float2 pc = w * 3.0; float2 pcell = floor(pc); float2 pf = frac(pc) - 0.5;
                float2 po = (float2(hash(pcell + 1.3), hash(pcell + 4.1)) - 0.5) * 0.4;
                float peb = 1.0 - smoothstep(0.18, 0.26, length(pf - po));
                c = lerp(c, _Bed.rgb, peb * 0.35 * (1.0 - smoothstep(0.3, 0.9, e)));
                // the current: long light streaks drifting downstream (+X), wobbling a little
                float2 s = float2(w.x * 0.35 - t * _Flow * 0.35, w.y * 2.2 + sin(w.x * 0.7 + t * 0.8) * 0.3);
                float streak = vnoise(s * float2(1.0, 1.0)) * 0.6 + vnoise(s * float2(2.1, 1.7) + 7.3) * 0.4;
                c = lerp(c, _Sky.rgb, smoothstep(0.62, 0.85, streak) * 0.45 * smoothstep(0.1, 0.5, e));
                // ripple rings carried by the flow
                float2 g = (w - float2(t * _Flow, 0.0)) * _Ripples; float2 cell = floor(g); float2 f = frac(g) - 0.5;
                float h = hash(cell);
                float2 off = (float2(hash(cell + 3.1), hash(cell + 7.7)) - 0.5) * 0.5;
                float ph = frac(t * (0.3 + 0.1 * h) + h * 7.0);
                float r = length(f - off);
                float ring = (1.0 - smoothstep(0.0, 0.035, abs(r - ph * 0.4))) * (1.0 - ph) * step(h, 0.6);
                c = lerp(c, _Sky.rgb, saturate(ring * 0.6));
                // foam flecks along the banks, flowing
                float fn = vnoise(float2(w.x * 2.5 - t * _Flow * 2.5, w.y * 6.0));
                float foamBand = smoothstep(_RimWidth, _RimWidth * 1.4, e) * (1.0 - smoothstep(_RimWidth * 1.6, _RimWidth * 2.8, e));
                c = lerp(c, _Foam.rgb, foamBand * smoothstep(0.55, 0.75, fn) * 0.8);
                // the bank: wet earth
                c = lerp(c, _Mud.rgb, 1.0 - smoothstep(0.0, _RimWidth, e));
                float4 col = float4(c, 1.0);
                UNITY_APPLY_FOG(i.fogCoord, col);
                return col;
            }
            ENDCG
        }
    }
    Fallback Off
}
