// Brawl Fortress toy characters (Dec 2026, Tho: "mịn, mượt, bóng nhẹ như Brawl Stars").
// Soft toon: a wide smooth light ramp (no hard cel step), shadows tinted by _ColorDim instead of greyed, a soft plastic
// sheen, a bright rim on the upper edges, the dark outline of the FlatKit shader it replaces.
// The key light is FIXED relative to the camera (from above, front-left), so a character looks the same in Home, in the
// select popup and on every map whatever the map's sun does (FlatKit ran with _LightContribution 0 for the same reason).
// _UseSceneLight 1 = the scene's main light direction instead.
// Kept from the FlatKit material, scripts depend on them:
//  - stencil bit 64 (BrawlFortress/FootRing skips those pixels: the team ring never paints over the legs)
//  - _Color / _ColorDim (CharacterFx hit flash multiplies both through a MaterialPropertyBlock)
//  - _MainTex (SpyCloakFx copies it into the cloak material), _OutlineColor / _OutlineWidth
Shader "BrawlFortress/ToyCharacter"
{
    Properties
    {
        _MainTex ("Texture", 2D) = "white" {}
        _Color ("Lit tint", Color) = (1, 1, 1, 1)
        _ColorDim ("Shadow tint", Color) = (0.62, 0.6, 0.78, 1)

        [Header(Light)]
        _LightDirView ("Key light (view space)", Vector) = (-0.45, 0.75, 0.5, 0)
        [Toggle] _UseSceneLight ("Use scene main light", Float) = 0
        _Wrap ("Wrap (soft terminator)", Range(0, 1)) = 0.45
        _RampCenter ("Shadow line", Range(-0.5, 0.8)) = 0.34
        _RampSoftness ("Shadow line softness", Range(0, 1)) = 0.5
        _Brightness ("Lit brightness", Range(0.6, 1.6)) = 1.04
        _Saturation ("Saturation", Range(0.5, 1.6)) = 1.08
        _ShadeStrength ("Shading amount (0 = flat colour)", Range(0, 1)) = 1

        [Header(Sheen)]
        _SpecColor2 ("Sheen colour", Color) = (1, 1, 1, 1)
        _SpecStrength ("Sheen strength", Range(0, 1)) = 0.13
        _SpecPower ("Sheen tightness", Range(2, 128)) = 10
        _SpecSoftness ("Sheen edge softness", Range(0.01, 1)) = 0.8

        [Header(Rim)]
        _RimColor ("Rim colour", Color) = (1, 1, 1, 1)
        _RimStrength ("Rim strength", Range(0, 1)) = 0.28
        _RimPower ("Rim width", Range(0.5, 8)) = 3
        _RimTop ("Rim only on top edges", Range(0, 1)) = 0.6

        [Header(Outline)]
        _OutlineColor ("Outline colour", Color) = (0.08, 0.05, 0.07, 1)
        _OutlineWidth ("Outline width (px)", Range(0, 6)) = 1.4
        _OutlineDepthOffset ("Outline depth offset", Range(0, 1)) = 0
    }

    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" }
        LOD 200
        // FootRing: see the header
        Stencil { Ref 64 WriteMask 64 Comp Always Pass Replace }

        Pass
        {
            Name "FORWARD"
            Tags { "LightMode" = "ForwardBase" }

            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fwdbase
            #pragma target 3.0
            #include "UnityCG.cginc"
            #include "AutoLight.cginc"

            sampler2D _MainTex; float4 _MainTex_ST;
            fixed4 _Color, _ColorDim, _SpecColor2, _RimColor;
            float4 _LightDirView;
            float _UseSceneLight, _Wrap, _RampCenter, _RampSoftness, _Brightness, _Saturation, _ShadeStrength;
            float _SpecStrength, _SpecPower, _SpecSoftness, _RimStrength, _RimPower, _RimTop;

            struct appdata { float4 vertex : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; };
            struct v2f
            {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                float3 nrm : TEXCOORD1;
                float3 wpos : TEXCOORD2;
                SHADOW_COORDS(3)
            };

            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.nrm = UnityObjectToWorldNormal(v.normal);
                o.wpos = mul(unity_ObjectToWorld, v.vertex).xyz;
                TRANSFER_SHADOW(o);
                return o;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                float3 n = normalize(i.nrm);
                float3 v = normalize(_WorldSpaceCameraPos - i.wpos);
                // key light: fixed in view space (x right, y up, z towards the viewer) or the scene's sun
                float3 lv = normalize(_LightDirView.xyz);
                // view space: the camera looks down -z, so +z points from the character back to the viewer
                float3 lCam = normalize(mul((float3x3)UNITY_MATRIX_I_V, lv));
                float3 l = _UseSceneLight > 0.5 ? normalize(_WorldSpaceLightPos0.xyz) : lCam;

                float ndl = dot(n, l);
                float wrapped = (ndl + _Wrap) / (1.0 + _Wrap);
                // softness 0 = a flat, hard light / shadow edge (Tho, 2 Dec 2026: "vùng chuyển tiếp sáng tối đang bị blur
                // quá, tôi muốn chỗ đó flat"), only anti-aliased over about one pixel (fwidth) so it does not stair-step
                float halfW = max(_RampSoftness * 0.5, fwidth(wrapped) * 0.75);
                float ramp = smoothstep(_RampCenter - halfW, _RampCenter + halfW, wrapped);
                float shadowAtt = SHADOW_ATTENUATION(i);
                ramp *= lerp(0.55, 1.0, shadowAtt);

                fixed4 tex = tex2D(_MainTex, i.uv);
                float3 albedo = tex.rgb;
                // a little more colour, as the toy style reads from far
                float lum = dot(albedo, float3(0.299, 0.587, 0.114));
                albedo = saturate(lerp(lum.xxx, albedo, _Saturation));

                float3 lit = albedo * _Color.rgb * _Brightness;
                float3 dark = albedo * _ColorDim.rgb;
                // flat look (Tho: "kiểu flat để che các vết móp méo"): the light only shifts the colour a little, so small
                // dents in the mesh barely read
                float3 col = lerp(lit, lerp(dark, lit, ramp), _ShadeStrength);

                // soft plastic sheen (Blinn-Phong with a smoothed edge), only where the light falls
                float3 h = normalize(l + v);
                float spec = pow(saturate(dot(n, h)), _SpecPower);
                spec = smoothstep(0.5 - _SpecSoftness * 0.5, 0.5 + _SpecSoftness * 0.5, spec) * ramp;
                col += _SpecColor2.rgb * spec * _SpecStrength;

                // rim: brighter thin band on the silhouette, mostly on the upper edges
                float fres = pow(1.0 - saturate(dot(n, v)), _RimPower);
                float3 upV = mul((float3x3)UNITY_MATRIX_I_V, float3(0, 1, 0));
                float top = lerp(1.0, saturate(dot(n, upV) * 0.5 + 0.5), _RimTop);
                col += _RimColor.rgb * fres * top * _RimStrength * lerp(0.4, 1.0, ramp);

                return fixed4(col, _Color.a);
            }
            ENDCG
        }

        // outline: the FlatKit inverted hull, screen-space width, SILHOUETTE ONLY (Dec 2026): it skips every pixel a
        // character part already covers (stencil bit 64, written by the FORWARD pass, which runs before this pass), so
        // the creases of the face get no line. Depth tested like the body: a wall or a bush in front hides the line too
        // (Tho: no outline through walls / grass; Easy Performant Outline drew it through everything). It writes bit 64
        // itself, so the FootRing does not paint over the line either.
        // Width: the material's _OutlineWidth, or when that is 0 the global _ToyOutlinePx (ToyOutline.Width, set at run
        // time; the toy bodies, workshop items and weapons have _OutlineWidth 0), in pixels of a 720 px short side:
        // scaled with the screen / render texture, so every resolution shows the same share.
        Pass
        {
            Name "OUTLINE"
            Cull Front
            Stencil { Ref 64 ReadMask 64 WriteMask 64 Comp NotEqual Pass Replace }
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            fixed4 _OutlineColor; float _OutlineWidth, _OutlineDepthOffset;
            float _ToyOutlinePx;            // global, ToyOutline.Width
            float4 _ToyOutlineColor;        // global, ToyOutline.Colour (black)
            struct v2f { float4 pos : SV_POSITION; fixed4 color : COLOR; };
            v2f vert(float4 position : POSITION, float3 normal : NORMAL)
            {
                v2f o;
                bool own = _OutlineWidth > 0.001;
                float width = own ? _OutlineWidth : _ToyOutlinePx;
                o.color = own ? _OutlineColor : _ToyOutlineColor;
                // width 0 = no hull: out of the view
                if (width <= 0.001) { o.pos = float4(2, 2, 2, 1); return o; }
                float4 clipPosition = UnityObjectToClipPos(position);
                float3 clipNormal = mul((float3x3)UNITY_MATRIX_VP, mul((float3x3)UNITY_MATRIX_M, normal));
                // width is in pixels AT 720 px of the screen's short side and grows with the resolution (Tho, 2 Dec 2026:
                // "không làm outline theo pixel, như vậy mỗi màn hình 1 khác"): the line is the same share of the screen
                // on every phone / render texture
                float px = width * min(_ScreenParams.x, _ScreenParams.y) / 720.0;
                float2 offset = normalize(clipNormal.xy + 1e-5) / _ScreenParams.xy * px * clipPosition.w * 2.0;
                clipPosition.xy += offset;
                clipPosition.z -= _OutlineDepthOffset;
                o.pos = clipPosition;
                return o;
            }
            fixed4 frag(v2f i) : SV_Target { return i.color; }
            ENDCG
        }

        // shadow caster (quality High casts character shadows)
        UsePass "Legacy Shaders/VertexLit/SHADOWCASTER"
    }
    FallBack "Diffuse"
}
